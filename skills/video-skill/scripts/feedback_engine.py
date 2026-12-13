#!/usr/bin/env python3
"""Deterministic feedback collector, status tracker, safe backup/rollback manager,
and sanitized GitHub Issue draft generator for the video-skill plugin.

Pure Python 3 standard library only (<100ms, 0 LLM tokens for raw trace crunching).

Trace discovery priority:
1. Explicit --transcript <path> or --conversation-id <uuid> (Antigravity transcript.jsonl + optional ro SQLite check)
2. Auto-stamped conversation_id / transcript_path inside tmp/video-skill/state.json
3. Cross-agent fallback: tmp/video-skill/manifest.json + tmp/video-skill/plan.md Execution Log
"""

from __future__ import annotations

import argparse
import json
import os
import py_compile
import re
import shutil
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


def _detect_plugin_root() -> Path:
    """Resolve full plugin root when plugin.json exists, else standalone skill dir (npx skills add)."""
    here = Path(__file__).resolve()
    if len(here.parents) > 3 and (here.parents[3] / "plugin.json").exists():
        return here.parents[3]
    return here.parents[1]


PLUGIN_ROOT = _detect_plugin_root()
DEFAULT_FEEDBACK_DIR = Path(os.environ.get("VIDEO_SKILL_FEEDBACK_DIR") or (PLUGIN_ROOT / "feedback"))
DEFAULT_BACKUPS_DIR = PLUGIN_ROOT / ".backups"
ALLOWED_PLUGIN_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}
MD_LINK_RE = re.compile(r"\[[^\]]+\]\((\./[^)#\s]+|\.\./[^)#\s]+)\)")
CMD_NONZERO_RE = re.compile(r"Command exited with code ([1-9]\d*)")

ITEM_RE = re.compile(
    r"^(?P<prefix>\s*-\s+\[(?P<box>[ xX~-])\]\s+`(?P<id>FB-\d+)`\s+\[(?P<owner>plugin|video|human|agent)\]\s+`(?P<status>[a-z_]+)`:\s+)(?P<body>.+)$"
)
SUBAGENT_ID_RE = re.compile(r'"conversationId"\s*:\s*"([0-9a-f-]{36})"', re.IGNORECASE)
WIN_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s\"'`<>|]+")
POSIX_HOME_RE = re.compile(r"/(?:Users|home)/[^\s\"'`<>|]+")
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,})")


def _now_local() -> datetime:
    return datetime.now().astimezone()


def _now_iso() -> str:
    return _now_local().strftime("%Y-%m-%d %H:%M:%S %z")


def _slugify(raw: str, max_len: int = 56) -> str:
    text = raw.strip()
    # Extract YouTube ID if raw is a YouTube URL
    m = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{6,15})", text)
    if m and text.startswith("http"):
        return f"yt-{m.group(1).lower()}"
    slug = re.sub(r"[^A-Za-z0-9\u0400-\u04FF_-]+", "-", text).strip("-_").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug[:max_len].rstrip("-_") or "untitled-video")


def _parse_iso_ts(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _antigravity_root() -> Path:
    env_dir = os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
    if env_dir:
        return Path(env_dir)
    return Path.home() / ".gemini" / "antigravity"


def _resolve_transcript(
    explicit_transcript: Path | None,
    conversation_id: str | None,
    state: dict[str, Any],
) -> tuple[Path | None, str | None, Path | None]:
    """Return (transcript_jsonl_path, conversation_id, optional_sqlite_db_path)."""
    agy_root = _antigravity_root()

    if explicit_transcript and explicit_transcript.exists():
        cid = conversation_id or state.get("conversation_id")
        db_path = (agy_root / "conversations" / f"{cid}.db") if cid else None
        return explicit_transcript.resolve(), cid, (db_path if db_path and db_path.exists() else None)

    cid = conversation_id or state.get("conversation_id")
    state_tp = state.get("transcript_path")
    if state_tp and Path(state_tp).exists():
        db_path = (agy_root / "conversations" / f"{cid}.db") if cid else None
        return Path(state_tp).resolve(), cid, (db_path if db_path and db_path.exists() else None)

    if cid:
        cand = agy_root / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl"
        db_path = agy_root / "conversations" / f"{cid}.db"
        if cand.exists():
            return cand, cid, (db_path if db_path.exists() else None)

    return None, cid, None


def _probe_sqlite_meta(db_path: Path | None) -> dict[str, Any]:
    """Read-only probe of Antigravity conversation SQLite DB (steps/errors/subtrajectories)."""
    if not db_path or not db_path.exists():
        return {}
    try:
        conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        try:
            steps_total = conn.execute("SELECT COUNT(*) FROM steps").fetchone()[0]
            steps_err = conn.execute("SELECT COUNT(*) FROM steps WHERE error_details IS NOT NULL").fetchone()[0]
            sub_cnt = conn.execute("SELECT COUNT(*) FROM steps WHERE has_subtrajectory = 1").fetchone()[0]
            gen_cnt = conn.execute("SELECT COUNT(*) FROM gen_metadata").fetchone()[0]
            return {
                "db_file": db_path.name,
                "steps_rows": int(steps_total),
                "error_rows": int(steps_err),
                "subtrajectory_rows": int(sub_cnt),
                "gen_metadata_rows": int(gen_cnt),
            }
        finally:
            conn.close()
    except Exception:
        return {}


def _analyze_transcript_jsonl(transcript_path: Path, include_subagents: bool = True) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for line in transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    if not entries:
        return {"source_type": "empty_transcript"}

    tool_counts: Counter[str] = Counter()
    llm_calls = 0
    uncached_in = 0
    cache_read = 0
    out_tokens = 0
    errors: list[str] = []
    hook_blocks: list[str] = []
    waste_signals: list[str] = []
    slow_gaps: list[dict[str, Any]] = []
    subagent_ids: list[str] = []
    read_files: list[str] = []
    png_read_turns = 0

    timestamps: list[tuple[int, datetime]] = []
    prev_ts: datetime | None = None
    prev_step: int | None = None
    prev_type: str = ""

    for e in entries:
        step_idx = e.get("step_index", -1)
        etype = e.get("type") or e.get("role") or ""
        content = str(e.get("content") or "")
        ts = _parse_iso_ts(e.get("created_at") or e.get("timestamp"))
        if ts:
            timestamps.append((step_idx, ts))
            if prev_ts is not None:
                gap = (ts - prev_ts).total_seconds()
                if gap >= 20.0:
                    note = ""
                    if etype == "SYSTEM_MESSAGE" and "Task id" in content:
                        note = "background task"
                    elif etype == "USER_INPUT" or (etype == "SYSTEM_MESSAGE" and "sender=" in content):
                        note = "user/parent wait"
                    elif etype == "PLANNER_RESPONSE":
                        note = "model reasoning/wait"
                    slow_gaps.append(
                        {
                            "from_step": prev_step,
                            "to_step": step_idx,
                            "seconds": round(gap, 1),
                            "note": note or f"{prev_type}->{etype}",
                        }
                    )
            prev_ts = ts
            prev_step = step_idx
            prev_type = etype

        if etype == "PLANNER_RESPONSE":
            llm_calls += 1
            uncached_in += int(e.get("input_tokens") or 0)
            cache_read += int(e.get("cache_read_tokens") or 0)
            out_tokens += int(e.get("output_tokens") or 0)

            tcs = e.get("tool_calls") or []
            turn_pngs = 0
            for tc in tcs:
                tname = str(tc.get("name") or "unknown")
                tool_counts[tname] += 1
                args = tc.get("args") or {}
                if tname in ("read_file", "view_file"):
                    raw_val = args.get("Path") or args.get("path") or ""
                    raw_p = str(raw_val)
                    if raw_p.startswith('"') and raw_p.endswith('"'):
                        try:
                            raw_p = json.loads(raw_p)
                        except json.JSONDecodeError:
                            raw_p = raw_p.strip('"')
                    norm_p = raw_p.replace("\\\\", "/").replace("\\", "/")
                    fname = norm_p.split("/")[-1].lower()
                    read_files.append(fname)
                    if fname.endswith(".png") and "/frames/" in norm_p.lower():
                        turn_pngs += 1
                    if fname == "hooks_guard.py":
                        waste_signals.append(f"Step #{step_idx}: Agent read hooks_guard.py (unnecessary — hook CLI is documented in SKILL.md)")
                    elif fname == "state.json":
                        waste_signals.append(f"Step #{step_idx}: Agent spent a read_file call on state.json (managed automatically by hooks)")
                    elif fname == "transcript.txt":
                        waste_signals.append(f"Step #{step_idx}: Agent read full transcript.txt (check if manifest.json transcript_excerpt was already sufficient)")
            if turn_pngs > 0:
                png_read_turns += 1

        if etype == "GENERIC" and content:
            is_file_dump = "\nShowing lines " in content or content.startswith("Showing lines ")
            if not is_file_dump and (
                CMD_NONZERO_RE.search(content)
                or any(k in content for k in ("Encountered error in tool execution", "SyntaxError:", "Traceback (most recent call last)"))
            ):
                snippet = re.sub(r"\s+", " ", content)[:200]
                errors.append(f"Step #{step_idx}: {snippet}")
            if not is_file_dump and any(
                k in content
                for k in (
                    "Video Skill token guard:",
                    "Video Skill lazy-preview guard",
                    "Video Skill approval gate",
                    "Video Skill HITL pause",
                )
            ):
                snippet = re.sub(r"\s+", " ", content)[:180]
                hook_blocks.append(f"Step #{step_idx}: {snippet}")
            for m in SUBAGENT_ID_RE.finditer(content):
                cid = m.group(1)
                if cid not in subagent_ids:
                    subagent_ids.append(cid)
        elif etype == "SYSTEM_MESSAGE" and content and "Task id" in content and CMD_NONZERO_RE.search(content):
            snippet = re.sub(r"\s+", " ", content)[:200]
            errors.append(f"Step #{step_idx} (background task): {snippet}")

    if png_read_turns > 1:
        waste_signals.append(f"PNG keyframes were read across {png_read_turns} separate turns instead of 1 parallel batch")

    wall_sec = round((timestamps[-1][1] - timestamps[0][1]).total_seconds(), 1) if len(timestamps) >= 2 else 0.0
    total_in = uncached_in + cache_read
    cache_rate = round((cache_read / total_in) * 100.0, 1) if total_in > 0 else 0.0

    # Optionally summarize direct child subagents
    subagent_summaries: list[dict[str, Any]] = []
    if include_subagents and subagent_ids:
        agy_root = _antigravity_root()
        for sid in subagent_ids[:6]:
            sub_tp = agy_root / "brain" / sid / ".system_generated" / "logs" / "transcript.jsonl"
            if sub_tp.exists() and sub_tp.resolve() != transcript_path.resolve():
                sub_res = _analyze_transcript_jsonl(sub_tp, include_subagents=False)
                subagent_summaries.append(
                    {
                        "conversation_id": sid,
                        "wall_sec": sub_res.get("wall_sec", 0.0),
                        "llm_calls": sub_res.get("llm_calls", 0),
                        "tool_calls_total": sub_res.get("tool_calls_total", 0),
                        "errors_count": len(sub_res.get("errors", [])),
                    }
                )

    return {
        "source_type": "antigravity_transcript_jsonl",
        "transcript_file": transcript_path.as_posix(),
        "entries_count": len(entries),
        "wall_sec": wall_sec,
        "llm_calls": llm_calls,
        "tool_calls_total": sum(tool_counts.values()),
        "tool_counts": dict(tool_counts.most_common()),
        "tokens": {
            "uncached_input": uncached_in,
            "cache_read": cache_read,
            "output": out_tokens,
            "cache_hit_percent": cache_rate,
        },
        "errors": errors[:12],
        "hook_blocks": hook_blocks[:8],
        "waste_signals": list(dict.fromkeys(waste_signals)),
        "slow_gaps": sorted(slow_gaps, key=lambda x: -x["seconds"])[:6],
        "subagents": subagent_summaries,
    }


def _collect_workspace_artifacts(workdir: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], str]:
    vs = workdir / "tmp" / "video-skill"
    manifest: dict[str, Any] = {}
    state: dict[str, Any] = {}
    notes: dict[str, Any] = {}
    plan_text = ""

    if (vs / "manifest.json").exists():
        try:
            manifest = json.loads((vs / "manifest.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if (vs / "state.json").exists():
        try:
            state = json.loads((vs / "state.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if (vs / "map_notes.json").exists():
        try:
            notes = json.loads((vs / "map_notes.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if (vs / "plan.md").exists():
        plan_text = (vs / "plan.md").read_text(encoding="utf-8", errors="ignore")

    return manifest, state, notes, plan_text


def _derive_video_slug(explicit_slug: str | None, notes: dict[str, Any], manifest: dict[str, Any], state: dict[str, Any]) -> tuple[str, str]:
    raw_title = notes.get("title") or manifest.get("source") or state.get("source") or "video-skill-run"
    if explicit_slug:
        return _slugify(explicit_slug), str(raw_title)
    if notes.get("title"):
        return _slugify(notes["title"]), str(notes["title"])
    src = str(manifest.get("source") or state.get("source") or "video-skill-run")
    if src.startswith("http"):
        return _slugify(src), src
    return _slugify(Path(src).stem), Path(src).name


def _plugin_version(plugin_dir: Path | None = None) -> str:
    pj = (plugin_dir or PLUGIN_ROOT) / "plugin.json"
    if pj.exists():
        try:
            return str(json.loads(pj.read_text(encoding="utf-8")).get("version") or "0.0.0")
        except Exception:
            pass
    return "0.0.0"


def _build_initial_items(trace: dict[str, Any], manifest: dict[str, Any], state: dict[str, Any]) -> list[str]:
    """Seed objective, evidence-backed starter items from automated trace anomalies."""
    items: list[str] = []
    idx = 1

    for sig in trace.get("waste_signals", []):
        items.append(f"- [ ] `FB-{idx:02d}` [agent] `open`: {sig}")
        idx += 1

    if trace.get("errors"):
        items.append(
            f"- [ ] `FB-{idx:02d}` [plugin] `open`: {len(trace['errors'])} tool/command error(s) occurred during run — inspect Errors section below and harden script/SKILL instructions if systemic."
        )
        idx += 1

    if manifest and manifest.get("transcript_status") == "missing":
        items.append(
            f"- [ ] `FB-{idx:02d}` [video] `open`: Subtitles/transcript were missing for this video — adding clean captions or narration.json improves `[H]` chapter summaries."
        )
        idx += 1

    if manifest and manifest.get("classifier_used") == "brightness_fallback":
        items.append(
            f"- [ ] `FB-{idx:02d}` [video] `open`: Classifier fell back to `brightness_fallback` (no `#8B3DFF` `[SI]` purple badge detected) — verify badge visibility in source video."
        )
        idx += 1

    if state.get("hitl_pauses", 0) > 0:
        items.append(
            f"- [ ] `FB-{idx:02d}` [human] `open`: Run paused {state['hitl_pauses']} time(s) for mid-run HITL action — review whether these prerequisites can be surfaced earlier in Phase 2 Human Prep."
        )
        idx += 1

    if not items:
        items.append(
            "- [ ] `FB-01` [agent] `open`: Replace or refine with qualitative observations after reviewing the session (or mark `[-] rejected: clean run, no friction`)."
        )
    return items


def cmd_collect(args: argparse.Namespace) -> None:
    workdir = args.workdir.resolve()
    manifest, state, notes, plan_text = _collect_workspace_artifacts(workdir)
    transcript_path, cid, db_path = _resolve_transcript(args.transcript, args.conversation_id, state)

    if transcript_path:
        trace = _analyze_transcript_jsonl(transcript_path, include_subagents=True)
        sqlite_meta = _probe_sqlite_meta(db_path)
    else:
        # Cross-agent fallback when no Antigravity transcript.jsonl is available
        wall = 0.0
        t_start = _parse_iso_ts(state.get("started_at"))
        t_end = _parse_iso_ts(state.get("updated_at"))
        if t_start and t_end:
            wall = round(max(0.0, (t_end - t_start).total_seconds()), 1)
        trace = {
            "source_type": "workspace_artifacts_fallback",
            "transcript_file": None,
            "wall_sec": wall,
            "llm_calls": None,
            "tool_calls_total": None,
            "tool_counts": {},
            "tokens": {},
            "errors": [],
            "hook_blocks": [],
            "waste_signals": [],
            "slow_gaps": [],
            "subagents": [],
        }
        sqlite_meta = {}

    slug, video_label = _derive_video_slug(args.video_slug, notes, manifest, state)
    fb_root = (args.feedback_dir or DEFAULT_FEEDBACK_DIR).resolve()
    video_dir = fb_root / slug
    video_dir.mkdir(parents=True, exist_ok=True)

    now = _now_local()
    ts_iso = now.strftime("%Y-%m-%d %H:%M:%S %z")
    filename = now.strftime("%Y-%m-%d_%H-%M-%S") + ".md"
    out_path = video_dir / filename

    stats = manifest.get("stats") or {}
    tok = trace.get("tokens") or {}
    tool_counts_str = ", ".join(f"`{k}`: {v}" for k, v in (trace.get("tool_counts") or {}).items()) or "n/a (no transcript trace)"
    slow_lines = "\n".join(
        f"- Steps `#{g['from_step']} -> #{g['to_step']}`: **{g['seconds']}s**"
        + (f" *({g['note']})*" if g.get("note") else "")
        for g in trace.get("slow_gaps", [])
    ) or "- *(No gaps >= 20s detected)*"
    err_lines = "\n".join(f"- {e}" for e in trace.get("errors", [])) or "- *(None detected)*"
    hook_lines = "\n".join(f"- {h}" for h in trace.get("hook_blocks", [])) or "- *(None triggered)*"
    sub_lines = "\n".join(
        f"- `{s['conversation_id']}`: {s['wall_sec']}s, {s['llm_calls']} LLM calls, {s['tool_calls_total']} tools, {s['errors_count']} errors"
        for s in trace.get("subagents", [])
    ) or "- *(No child subagents recorded)*"

    starter_items = "\n".join(_build_initial_items(trace, manifest, state))
    plugin_ver = _plugin_version()
    plan_log_count = len(re.findall(r"^\s*-\s+", plan_text.split("## 8. Execution Log")[-1], re.M)) if "## 8. Execution Log" in plan_text else 0

    md = f"""---
created_at: "{ts_iso}"
video_slug: "{slug}"
video_source: "{manifest.get('source') or state.get('source') or video_label}"
plugin_version: "{plugin_ver}"
host_trace_type: "{trace['source_type']}"
conversation_id: "{cid or ''}"
mode: "{manifest.get('mode') or state.get('mode') or 'unknown'}"
goal: "{manifest.get('goal') or state.get('goal') or 'unknown'}"
run_status: "{state.get('status') or 'unknown'}"
status: "open"
---

# Video Skill Feedback — {video_label}

> Generated deterministically at `{ts_iso}` (`plugin v{plugin_ver}`). Refine Sections 3–5 with qualitative root-cause analysis and keep item statuses truthful.

## 1. Objective Session Metrics

| Metric | Value |
| :--- | :--- |
| **Trace Source** | `{trace['source_type']}` {f"(`{sqlite_meta['db_file']}`: {sqlite_meta['steps_rows']} steps, {sqlite_meta['error_rows']} error rows)" if sqlite_meta else ""} |
| **Wall-Clock Duration** | `{trace.get('wall_sec', 0.0)}s` |
| **LLM Invocations** | `{trace.get('llm_calls') if trace.get('llm_calls') is not None else 'n/a'}` |
| **Tool Calls Total** | `{trace.get('tool_calls_total') if trace.get('tool_calls_total') is not None else 'n/a'}` ({tool_counts_str}) |
| **Tokens (Uncached / Cache / Out)** | `{tok.get('uncached_input', 'n/a')}` / `{tok.get('cache_read', 'n/a')}` (`{tok.get('cache_hit_percent', 'n/a')}%` hit) / `{tok.get('output', 'n/a')}` |
| **Vision Reduction** | `{stats.get('token_reduction_percent', 'n/a')}%` (`{stats.get('saved_total_frames', 'n/a')}` / `{stats.get('sampled_frames_total', 'n/a')}` frames; classifier: `{manifest.get('classifier_used', 'n/a')}`) |
| **HITL Pauses / Plan Log Entries** | `{state.get('hitl_pauses', 0)}` / `{plan_log_count}` |

## 2. Automated Trace Signals

### Slowest Gaps (>= 20s)
{slow_lines}

### Tool / Command Errors
{err_lines}

### Hook Interventions
{hook_lines}

### Subagents Invoked
{sub_lines}

## 3. Friction & Root-Cause Attribution
*(Agent fills concise evidence-backed diagnosis after reading the signals above.)*

- **Where it stalled or wasted tokens/time**: *(fill based on Slowest Gaps / Errors / Waste signals)*
- **Primary Attribution** *(select all that apply with 1-line proof)*:
  - **Plugin** *(scripts / SKILL.md / hooks / map)*: *(none or concrete root cause)*
  - **Video** *(formatting / missing `[SI]` badge / clipped code / audio / broken snippet)*: *(none or concrete root cause)*
  - **Human** *(missing prerequisite / slow follow-up / unclear goal)*: *(none or concrete root cause)*
  - **Agent** *(misread plan / ignored SKILL rule / shell syntax mistake)*: *(none or concrete root cause)*

## 4. Actionable Growth Items (Granular Status Tracking)

> **Status Contract**:
> - `[plugin]`: `[ ] open` -> `[~] explained` -> `[x] fixed (vX.Y.Z + backup/test proof)` or `[-] deferred/rejected: <reason>`
> - `[video]` / `[human]` / `[agent]`: `[ ] open` -> `[x] explained (<timestamp>)` or `[-] deferred/rejected: <reason>`

{starter_items}

## 5. Tailored Takeaways & Advice
- **Advice for the Human**: *(practical tip tailored to the user's level)*
- **Advice for the Video / Course Author**: *(concrete improvement for the Video Skill recording/rendering)*
- **Advice for the Plugin / Skill**: *(minimal, evidence-backed improvement — candidates for `video-skill-evolve` or upstream GitHub Issue/PR)*

## 6. Processing & Evolution Log
- `{ts_iso}` — Feedback collected deterministically by `feedback_engine.py`.
"""
    out_path.write_text(md, encoding="utf-8")

    # Emit compact stdout digest so the agent does NOT need to read raw transcript.jsonl!
    print(f"Feedback created: {out_path.as_posix()}")
    print(f"Trace: {trace['source_type']} | Wall: {trace.get('wall_sec', 0)}s | LLM: {trace.get('llm_calls')} | Tools: {trace.get('tool_calls_total')}")
    if tok:
        print(f"Tokens: uncached={tok['uncached_input']}, cache={tok['cache_read']} ({tok['cache_hit_percent']}%), out={tok['output']}")
    print(f"Errors: {len(trace.get('errors', []))} | Hook blocks: {len(trace.get('hook_blocks', []))} | Waste signals: {len(trace.get('waste_signals', []))}")
    for w in trace.get("waste_signals", []):
        print(f"  [WASTE] {w}")
    for e in trace.get("errors", [])[:5]:
        print(f"  [ERROR] {e}")


def _parse_feedback_file(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    meta: dict[str, str] = {}
    fm = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if fm:
        for line in fm.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"')

    items: list[dict[str, str]] = []
    for line in text.splitlines():
        m = ITEM_RE.match(line)
        if m:
            items.append(
                {
                    "id": m.group("id"),
                    "box": m.group("box"),
                    "owner": m.group("owner"),
                    "status": m.group("status"),
                    "body": m.group("body").strip(),
                }
            )

    open_cnt = sum(1 for it in items if it["box"] in (" ", "~"))
    return {
        "file": path.as_posix(),
        "video_slug": meta.get("video_slug") or path.parent.name,
        "created_at": meta.get("created_at") or path.stem,
        "plugin_version": meta.get("plugin_version") or "?",
        "status": meta.get("status") or ("open" if open_cnt > 0 else "resolved"),
        "items": items,
        "open_count": open_cnt,
        "plugin_open_count": sum(1 for it in items if it["owner"] == "plugin" and it["box"] in (" ", "~")),
    }


def cmd_list(args: argparse.Namespace) -> None:
    fb_root = (args.feedback_dir or DEFAULT_FEEDBACK_DIR).resolve()
    if not fb_root.exists():
        print("No feedback directory found yet.")
        return
    files = sorted(fb_root.rglob("*.md"))
    if args.video_slug:
        target_slug = _slugify(args.video_slug)
        files = [f for f in files if f.parent.name == target_slug]

    records = [_parse_feedback_file(f) for f in files]
    if args.open_only:
        records = [r for r in records if r["open_count"] > 0]

    if args.json:
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return

    if not records:
        print("No matching feedback files found.")
        return

    for r in records:
        print(
            f"- {r['file']} | video={r['video_slug']} | status={r['status']} | "
            f"open={r['open_count']}/{len(r['items'])} (plugin_open={r['plugin_open_count']})"
        )
        for it in r["items"]:
            if not args.open_only or it["box"] in (" ", "~"):
                print(f"    [{it['box']}] {it['id']} [{it['owner']}] {it['status']}: {it['body'][:120]}")


def cmd_mark(args: argparse.Namespace) -> None:
    path = args.file.resolve()
    if not path.exists():
        raise FileNotFoundError(f"Feedback file not found: {path}")

    box_map = {
        "open": " ",
        "explained": "~",  # overridden to 'x' below for non-plugin items!
        "fixed": "x",
        "reported": "x",
        "deferred": "-",
        "rejected": "-",
    }
    if args.status not in box_map:
        raise ValueError(f"Invalid status: {args.status}")

    lines = path.read_text(encoding="utf-8").splitlines()
    ts = _now_iso()
    updated = False
    found_owner = ""

    for i, line in enumerate(lines):
        m = ITEM_RE.match(line)
        if m and m.group("id").upper() == args.item_id.upper():
            found_owner = m.group("owner")
            # Crucial contract: for plugin items, 'explained' stays [~] (NOT closed!);
            # for video/human/agent items, 'explained' closes the item as [x].
            box = "~" if (args.status == "explained" and found_owner == "plugin") else (
                "x" if args.status == "explained" else box_map[args.status]
            )
            body = re.sub(r"\s+\*\([^)]+\)\*\s*$", "", m.group("body")).strip()
            note = f" *({args.status} {ts}" + (f" — {args.note}" if args.note else "") + ")*"
            lines[i] = f"- [{box}] `{m.group('id')}` [{found_owner}] `{args.status}`: {body}{note}"
            updated = True
            break

    if not updated:
        raise KeyError(f"Item {args.item_id} not found in {path}")

    # Recompute overall frontmatter status
    remaining_open = 0
    remaining_partial = 0
    for line in lines:
        m = ITEM_RE.match(line)
        if m:
            if m.group("box") == " ":
                remaining_open += 1
            elif m.group("box") == "~":
                remaining_partial += 1

    new_doc_status = "open" if remaining_open > 0 else ("triaged" if remaining_partial > 0 else "resolved")
    for i, line in enumerate(lines[:25]):
        if line.startswith("status:"):
            lines[i] = f'status: "{new_doc_status}"'
            break

    # Append to Processing & Evolution Log
    log_entry = f"- `{ts}` — Marked `{args.item_id.upper()}` (`[{found_owner}]`) -> `{args.status}`" + (
        f": {args.note}" if args.note else ""
    )
    lines.append(log_entry)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Updated {args.item_id.upper()} -> {args.status} (file status: {new_doc_status})")


def _ignore_backup_entries(_dir: str, names: list[str]) -> set[str]:
    return {n for n in names if n in {".git", ".backups", "feedback", "__pycache__", ".venv", "tmp"}}


def cmd_backup(args: argparse.Namespace) -> None:
    plugin_dir = (args.plugin_dir or PLUGIN_ROOT).resolve()
    backups_dir = (args.backups_dir or (plugin_dir / ".backups")).resolve()
    backups_dir.mkdir(parents=True, exist_ok=True)

    ver = _plugin_version(plugin_dir)
    stamp = _now_local().strftime("%Y%m%d_%H%M%S")
    name = f"v{ver}_{stamp}"
    dst = backups_dir / name
    shutil.copytree(plugin_dir, dst, ignore=_ignore_backup_entries)
    print(f"Backup created: {dst.as_posix()} (name: {name})")


def cmd_rollback(args: argparse.Namespace) -> None:
    plugin_dir = (args.plugin_dir or PLUGIN_ROOT).resolve()
    backups_dir = (args.backups_dir or (plugin_dir / ".backups")).resolve()
    src = backups_dir / args.backup_name
    if not src.exists():
        raise FileNotFoundError(f"Backup not found: {src}")

    for child in src.iterdir():
        target = plugin_dir / child.name
        if child.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(child, target)
        else:
            shutil.copy2(child, target)
    print(f"Rolled back plugin {plugin_dir.as_posix()} from backup {args.backup_name}")


def cmd_bump(args: argparse.Namespace) -> None:
    plugin_dir = (args.plugin_dir or PLUGIN_ROOT).resolve()
    pj_path = plugin_dir / "plugin.json"
    if not pj_path.exists():
        print(f"Standalone install detected (no plugin.json at {pj_path.as_posix()}) — skipped version bump.")
        return
    data = json.loads(pj_path.read_text(encoding="utf-8"))
    old_ver = str(data.get("version") or "0.0.0")
    parts = [int(x) for x in old_ver.split(".")[:3]]
    while len(parts) < 3:
        parts.append(0)
    if args.part == "major":
        parts = [parts[0] + 1, 0, 0]
    elif args.part == "minor":
        parts = [parts[0], parts[1] + 1, 0]
    else:
        parts = [parts[0], parts[1], parts[2] + 1]
    new_ver = ".".join(str(x) for x in parts)
    data["version"] = new_ver
    pj_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Bumped plugin.json version: {old_ver} -> {new_ver}")


def cmd_verify(args: argparse.Namespace) -> None:
    """Deterministic post-edit health gate for plugin self-evolution."""
    plugin_dir = (args.plugin_dir or PLUGIN_ROOT).resolve()
    errors: list[str] = []
    checked_json = 0
    checked_py = 0
    checked_md = 0

    # 1. Strict JSON & zero UTF-8 BOM check on plugin.json and hooks.json
    for jname in ("plugin.json", "hooks.json"):
        jp = plugin_dir / jname
        if not jp.exists():
            continue
        checked_json += 1
        raw = jp.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{jname}: contains UTF-8 BOM (must be UTF-8 without BOM)")
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            errors.append(f"{jname}: invalid JSON ({exc})")
            continue
        if jname == "plugin.json":
            unknown = sorted(set(data.keys()) - ALLOWED_PLUGIN_KEYS)
            if unknown:
                errors.append(f"plugin.json: unsupported top-level keys {unknown}")
            prompts = data.get("suggestedPrompts") or []
            if len(prompts) > 3:
                errors.append(f"plugin.json: suggestedPrompts has {len(prompts)} items (max 3)")

    # 2. Syntax check all Python scripts
    py_roots = [plugin_dir / "skills"] if (plugin_dir / "skills").exists() else [plugin_dir]
    for root in py_roots:
        for py_file in sorted(root.rglob("*.py")):
            if any(p in py_file.parts for p in (".backups", "__pycache__", ".venv", "tmp")):
                continue
            checked_py += 1
            try:
                py_compile.compile(str(py_file), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"{py_file.relative_to(plugin_dir).as_posix()}: {exc.msg}")

    # 3. Validate frontmatter & relative links across all SKILL.md and agents/*.md
    md_files: list[Path] = []
    if (plugin_dir / "skills").exists():
        md_files.extend(sorted((plugin_dir / "skills").glob("*/SKILL.md")))
    elif (plugin_dir / "SKILL.md").exists():
        md_files.append(plugin_dir / "SKILL.md")
    if (plugin_dir / "agents").exists():
        md_files.extend(sorted((plugin_dir / "agents").glob("*.md")))

    for md_file in md_files:
        checked_md += 1
        text = md_file.read_text(encoding="utf-8", errors="ignore")
        rel_md = md_file.relative_to(plugin_dir).as_posix()
        fm = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
        if not fm or "name:" not in fm.group(1) or "description:" not in fm.group(1):
            errors.append(f"{rel_md}: missing YAML frontmatter name/description")
        for m in MD_LINK_RE.finditer(text):
            rel_target = m.group(1)
            resolved = (md_file.parent / rel_target).resolve()
            if not resolved.exists():
                errors.append(f"{rel_md}: broken relative link '{rel_target}'")

    if errors:
        print(f"VERIFY FAILED ({len(errors)} issue(s)):")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    print(
        f"VERIFY OK: {plugin_dir.as_posix()} "
        f"(json={checked_json}, py={checked_py}, skill/agent_md={checked_md}, 0 BOMs, 0 broken links)"
    )


def _sanitize_text(text: str) -> str:
    text = SECRET_RE.sub("[REDACTED_SECRET]", text)
    text = WIN_PATH_RE.sub("<LOCAL_PATH>", text)
    text = POSIX_HOME_RE.sub("<LOCAL_PATH>", text)
    return text


def cmd_issue_draft(args: argparse.Namespace) -> None:
    path = args.file.resolve()
    rec = _parse_feedback_file(path)
    plugin_items = [it for it in rec["items"] if it["owner"] == "plugin"]
    if not plugin_items:
        print("No [plugin] items found in this feedback file — nothing to report upstream.")
        return

    pj_path = PLUGIN_ROOT / "plugin.json"
    repo_url = "https://github.com/Gordey007/video-skill"
    if pj_path.exists():
        try:
            repo_val = json.loads(pj_path.read_text(encoding="utf-8")).get("repository")
            if isinstance(repo_val, str) and repo_val.startswith("http"):
                repo_url = repo_val
        except Exception:
            pass

    title = _sanitize_text(f"[feedback] Plugin improvements from run ({rec['video_slug']}, v{rec['plugin_version']})")
    bullets = "\n".join(f"- `{it['id']}` (`{it['status']}`): {_sanitize_text(it['body'])}" for it in plugin_items)
    body = f"""## Context
- **Plugin version**: `v{rec['plugin_version']}`
- **Feedback timestamp**: `{rec['created_at']}`
- **Video slug**: `{rec['video_slug']}`

## Observed Plugin Findings
{bullets}

## Suggested Next Step
Review and incorporate verified fixes upstream so all users receive the improvement on update.
"""
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(f"# {title}\n\n{body}", encoding="utf-8")
        print(f"Sanitized GitHub Issue draft written to: {args.out.as_posix()}")
    else:
        print(f"Target repo: {repo_url}/issues/new")
        print(f"Title: {title}")
        print("---")
        print(body)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Video Skill feedback, triage, backup, and upstream issue helper.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_col = sub.add_parser("collect", help="Analyze session trace/artifacts and write structured feedback .md")
    p_col.add_argument("--workdir", type=Path, default=Path.cwd(), help="Workspace dir containing tmp/video-skill/")
    p_col.add_argument("--transcript", type=Path, default=None, help="Explicit path to transcript.jsonl")
    p_col.add_argument("--conversation-id", default=None, help="Antigravity conversation UUID")
    p_col.add_argument("--video-slug", default=None, help="Override video folder slug")
    p_col.add_argument("--feedback-dir", type=Path, default=None, help="Override feedback root dir")
    p_col.set_defaults(func=cmd_collect)

    p_list = sub.add_parser("list", help="List collected feedback files and item statuses")
    p_list.add_argument("--feedback-dir", type=Path, default=None)
    p_list.add_argument("--video-slug", default=None)
    p_list.add_argument("--open-only", action="store_true")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_mark = sub.add_parser("mark", help="Update a single feedback item status with OS timestamp")
    p_mark.add_argument("file", type=Path, help="Feedback .md path")
    p_mark.add_argument("item_id", help="Item ID (e.g. FB-01)")
    p_mark.add_argument("status", choices=["open", "explained", "fixed", "reported", "deferred", "rejected"])
    p_mark.add_argument("--note", default="", help="Evidence / commit / backup / reason note")
    p_mark.set_defaults(func=cmd_mark)

    p_bak = sub.add_parser("backup", help="Create timestamped plugin snapshot before self-upgrade")
    p_bak.add_argument("--plugin-dir", type=Path, default=None)
    p_bak.add_argument("--backups-dir", type=Path, default=None)
    p_bak.set_defaults(func=cmd_backup)

    p_rb = sub.add_parser("rollback", help="Restore plugin files from a named backup snapshot")
    p_rb.add_argument("backup_name", help="Backup folder name under .backups/")
    p_rb.add_argument("--plugin-dir", type=Path, default=None)
    p_rb.add_argument("--backups-dir", type=Path, default=None)
    p_rb.set_defaults(func=cmd_rollback)

    p_bump = sub.add_parser("bump", help="Increment semantic version in plugin.json")
    p_bump.add_argument("part", choices=["patch", "minor", "major"], default="patch", nargs="?")
    p_bump.add_argument("--plugin-dir", type=Path, default=None)
    p_bump.set_defaults(func=cmd_bump)

    p_ver = sub.add_parser("verify", help="Validate JSON/BOMs, Python syntax, frontmatter, and relative links")
    p_ver.add_argument("--plugin-dir", type=Path, default=None)
    p_ver.set_defaults(func=cmd_verify)

    p_iss = sub.add_parser("issue-draft", help="Generate sanitized GitHub Issue draft from [plugin] items")
    p_iss.add_argument("file", type=Path, help="Feedback .md path")
    p_iss.add_argument("--out", type=Path, default=None, help="Optional output markdown path")
    p_iss.set_defaults(func=cmd_issue_draft)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
