#!/usr/bin/env python3
"""Stdlib-only Antigravity lifecycle hooks for the video-skill plugin.

Designed to stay ultra-fast (<30ms) and completely silent outside active Video Skill
workflows while deterministically enforcing:
1. Never reading raw video files via read_file (prevents accidental token burn)
2. Pausing for human approval after writing tmp/video-skill/plan.md
3. Not stopping prematurely after frame extraction before plan.md is drafted
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATE_REL = Path("tmp/video-skill/state.json")
VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

VIDEO_URL_RE = re.compile(
    r"(https?://(?:(?:www|m)\.)?(?:youtube\.com/(?:watch|shorts|live)|youtu\.be/|bilibili\.com/video/)\S+|\S+\.(?:mp4|mkv|webm|mov)\b)",
    re.IGNORECASE,
)
VIDEO_SKILL_HINT_RE = re.compile(
    r"(\bvideo[-_\s]?skill\b|видео[\s-]?скилл|\b-si\+h\b|\b-si\b|\[si\]|\[h\])",
    re.IGNORECASE,
)

APPROVAL_RE = re.compile(
    r"^\s*(?:yes|y|ok|okay|approve|approved|proceed|go|go ahead|lgtm|build it|do it|start|run it|ready|"
    r"да|ок|окей|одобряю|подтверждаю|согласен|давай|делай|запускай|выполняй|поехали|реализуй|готово|сделал|сделала)\b",
    re.IGNORECASE,
)
RESUME_RE = re.compile(
    r"\b(?:done|ready|fixed|added|installed|configured|logged in|continue|resume|go ahead|proceed|ok|okay|yes|"
    r"готово|сделал|сделала|добавил|добавила|установил|установила|настроил|настроила|вошел|вошла|запустил|запустила|"
    r"продолжай|давай дальше|дальше|ок|окей|да)\b",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(
    r"\b(no|not|don't|stop|wait|change|revise|edit|modify|cancel|abort|нет|не надо|подожди|измени|поправь|отмена|стоп)\b",
    re.IGNORECASE,
)
CANCEL_RE = re.compile(r"^\s*(?:cancel|abort|stop|отмена|стоп|хватит)\b", re.IGNORECASE)


def _read_stdin_json() -> dict[str, Any]:
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _resolve_cwd(inp: dict[str, Any]) -> Path:
    cwd = inp.get("cwd")
    if cwd:
        return Path(cwd)
    workspaces = inp.get("workspacePaths") or []
    if workspaces:
        return Path(workspaces[0])
    return Path.cwd()


def _state_path(cwd: Path) -> Path:
    return cwd / STATE_REL


def _load_state(cwd: Path) -> dict[str, Any] | None:
    path = _state_path(cwd)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _save_state(cwd: Path, state: dict[str, Any]) -> None:
    path = _state_path(cwd)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    state.setdefault("started_at", now)
    state["updated_at"] = now
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _stamp_trace_meta(state: dict[str, Any], inp: dict[str, Any]) -> bool:
    """Record Antigravity conversationId & transcriptPath from hook stdin into state.json."""
    changed = False
    cid = inp.get("conversationId")
    tp = inp.get("transcriptPath")
    if isinstance(cid, str) and cid.strip() and state.get("conversation_id") != cid:
        state["conversation_id"] = cid
        changed = True
    if isinstance(tp, str) and tp.strip() and state.get("transcript_path") != tp:
        state["transcript_path"] = tp
        changed = True
    return changed


def _extract_target_path(tool_args: dict[str, Any]) -> Path | None:
    for key in ("Path", "path", "TargetFile", "targetFile", "AbsolutePath", "file_path"):
        val = tool_args.get(key)
        if isinstance(val, str) and val.strip():
            return Path(val)
    return None


def _is_inside(path: Path, directory: Path) -> bool:
    try:
        path.resolve().relative_to(directory.resolve())
        return True
    except ValueError:
        return False


def _is_in_video_skill_tmp(path: Path) -> bool:
    parts = [p.lower() for p in path.resolve().parts]
    for i in range(len(parts) - 1):
        if parts[i] == "tmp" and parts[i + 1] == "video-skill":
            return True
    return False


def _is_in_video_skill_previews(path: Path) -> bool:
    parts = [p.lower() for p in path.resolve().parts]
    for i in range(len(parts) - 2):
        if parts[i] == "tmp" and parts[i + 1] == "video-skill" and parts[i + 2] == "previews":
            return True
    return False


def _refresh_map_if_available(vs_dir: Path) -> None:
    """Silently re-render tmp/video-skill/map.html (stdlib-only, ~35ms) when plan/notes/state change."""
    manifest_path = vs_dir / "manifest.json"
    if not manifest_path.exists():
        return
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    try:
        from render_map import render_video_skill_map  # noqa: E402

        inline_path = vs_dir / "embed_inline.html"
        render_video_skill_map(
            manifest_path=manifest_path,
            out_path=vs_dir / "map.html",
            plan_path=vs_dir / "plan.md",
            notes_path=vs_dir / "map_notes.json",
            state_path=vs_dir / "state.json",
            lang="",
            theme="standalone",
            inline_out_path=inline_path if inline_path.exists() else None,
        )
    except Exception:
        pass


def _find_state_for_target(cwd: Path, target: Path | None) -> tuple[Path, dict[str, Any]] | tuple[None, None]:
    """Find the nearest active tmp/video-skill/state.json for target (or cwd)."""
    candidates: list[Path] = []
    if target is not None:
        resolved = target if target.is_absolute() else (cwd / target)
        cur = resolved.parent
        cwd_res = cwd.resolve()
        for _ in range(8):
            candidates.append(cur)
            if cur == cwd_res or cur.parent == cur:
                break
            cur = cur.parent
    if cwd not in candidates:
        candidates.append(cwd)

    for base in candidates:
        state = _load_state(base)
        if state is not None:
            return base, state
    return None, None


def cmd_pre_invocation(inp: dict[str, Any]) -> None:
    cwd = _resolve_cwd(inp)
    user_text = str(inp.get("lastUserInput") or "").strip()
    state = _load_state(cwd)
    guard_path = Path(__file__).resolve().as_posix()

    # 1a. If awaiting approval on tmp/video-skill/plan.md, detect explicit user approval
    if state and state.get("status") == "awaiting_approval" and user_text:
        if APPROVAL_RE.search(user_text) and not NEGATION_RE.search(user_text):
            state["status"] = "executing"
            state["approved_at"] = datetime.now(timezone.utc).isoformat()
            state["blocker"] = None
            _stamp_trace_meta(state, inp)
            _save_state(cwd, state)
            _emit(
                {
                    "injectSteps": [
                        {
                            "systemMessage": {
                                "systemMessage": (
                                    "Video Skill approval received: tmp/video-skill/state.json is now 'executing'. "
                                    "Verify any completed human prerequisites, execute tmp/video-skill/plan.md step by step "
                                    "while updating its checkboxes and Execution Log. If a mid-run human blocker occurs, "
                                    f"pause via `python \"{guard_path}\" pause \"<workdir>\" \"<reason>\"`; when verified, "
                                    f"close via `python \"{guard_path}\" complete \"<workdir>\"`."
                                )
                            }
                        }
                    ]
                }
            )
            return

    # 1b. If paused on a mid-run HITL blocker, resume when the user responds
    if state and state.get("status") == "blocked_hitl" and user_text:
        if not CANCEL_RE.search(user_text) and (RESUME_RE.search(user_text) or len(user_text) >= 4):
            prev_blocker = state.get("blocker") or "human action requested"
            state["status"] = "executing"
            state["blocker"] = None
            state["resumed_at"] = datetime.now(timezone.utc).isoformat()
            _stamp_trace_meta(state, inp)
            _save_state(cwd, state)
            _emit(
                {
                    "injectSteps": [
                        {
                            "systemMessage": {
                                "systemMessage": (
                                    f"HITL follow-up received (previous blocker: {prev_blocker}). "
                                    "Verify the human action/input, record the outcome in tmp/video-skill/plan.md "
                                    "Execution Log (amending the plan if scope or steps changed), and continue execution."
                                )
                            }
                        }
                    ]
                }
            )
            return

    # 2. On the first model invocation of a turn, remind the agent when a Video Skill URL/MP4 is given
    invocation_num = int(inp.get("invocationNum") or 1)
    if (
        invocation_num == 1
        and not state
        and user_text
        and VIDEO_URL_RE.search(user_text)
        and VIDEO_SKILL_HINT_RE.search(user_text)
    ):
        script_path = (Path(__file__).resolve().parent / "process_video_skill.py").as_posix()
        _emit(
            {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": (
                                "Video Skill request detected. Activate the `video-skill` skill and run the bundled "
                                f"extractor (`uv run --script \"{script_path}\" <source> --mode <si|si+h>`). "
                                "Inspect only the PNG keyframes in tmp/video-skill/frames/, separate human prerequisites "
                                "from agent work, draft the living tmp/video-skill/plan.md, and pause for human prep/approval."
                            )
                        }
                    }
                ]
            }
        )
        return

    _emit({})


def cmd_pre_tool(inp: dict[str, Any]) -> None:
    tool_call = inp.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "").lower()
    tool_args = tool_call.get("args") or {}
    target = _extract_target_path(tool_args)
    cwd = _resolve_cwd(inp)

    # Guard 1: NEVER allow read_file / view_file on raw video files inside any tmp/video-skill/
    # Guard 1b: Block accidental reading of lazy [H] previews/ during Phase 2 extraction in -si mode
    if tool_name in ("read_file", "view_file") and target is not None:
        resolved_read = target if target.is_absolute() else (cwd / target)
        if target.suffix.lower() in VIDEO_EXTS and _is_in_video_skill_tmp(resolved_read):
            _emit(
                {
                    "decision": "deny",
                    "reason": (
                        "Video Skill token guard: never pass the raw downloaded video to read_file. "
                        "Read tmp/video-skill/manifest.json and inspect only the deduplicated PNG keyframes "
                        "inside tmp/video-skill/frames/."
                    ),
                }
            )
            return
        if target.suffix.lower() in IMAGE_EXTS and _is_in_video_skill_previews(resolved_read):
            _, read_state = _find_state_for_target(cwd, resolved_read)
            if read_state and read_state.get("mode") == "si" and read_state.get("status") == "extracted":
                _emit(
                    {
                        "decision": "deny",
                        "reason": (
                            "Video Skill lazy-preview guard (-si mode): tmp/video-skill/previews/ holds lazy [H]/[H+SI] "
                            "previews (0 vision tokens by default). Do not inspect previews during initial extraction; "
                            "only open a specific preview if the user explicitly asks to inspect that [H] frame."
                        ),
                    }
                )
                return
        _emit({"decision": "allow"})
        return

    # Guard 2: Approval & HITL gate for project writes while waiting on human approval or HITL action
    state_root, state = _find_state_for_target(cwd, target)
    if (
        state
        and state_root
        and state.get("status") in ("extracted", "awaiting_approval", "blocked_hitl")
        and target is not None
    ):
        resolved_target = target if target.is_absolute() else (cwd / target)
        vs_dir = state_root / "tmp" / "video-skill"
        # Allow writing/editing inside tmp/video-skill/ (plan.md, Execution Log, visual.html, etc.)
        if _is_inside(resolved_target, vs_dir):
            _emit({"decision": "allow"})
            return
        # Allow writing inside artifact directory if provided
        art_dir = inp.get("artifactDirectoryPath")
        if art_dir and _is_inside(resolved_target, Path(art_dir)):
            _emit({"decision": "allow"})
            return

        status = state.get("status")
        if status == "blocked_hitl":
            blocker = state.get("blocker") or "unresolved human prerequisite"
            reason = (
                f"Video Skill HITL pause (blocked_hitl: {blocker}): "
                f"attempting to modify '{target.name}' while waiting for human follow-up."
            )
        else:
            reason = (
                f"Video Skill approval gate (status: {status}): "
                f"attempting to modify '{target.name}' before tmp/video-skill/plan.md is approved. "
                "Approve this write or confirm tmp/video-skill/plan.md first."
            )
        _emit({"decision": "ask", "reason": reason})
        return

    _emit({"decision": "allow"})


def cmd_post_tool(inp: dict[str, Any]) -> None:
    tool_call = inp.get("toolCall") or {}
    tool_args = tool_call.get("args") or {}
    target = _extract_target_path(tool_args)
    cwd = _resolve_cwd(inp)

    if target is not None and not inp.get("error"):
        resolved_target = (target if target.is_absolute() else (cwd / target)).resolve()
        if _is_in_video_skill_tmp(resolved_target):
            fname = resolved_target.name.lower()
            vs_dir = resolved_target.parent
            if vs_dir.name.lower() == "video-skill" and vs_dir.parent.name.lower() == "tmp":
                if fname == "plan.md":
                    # Sibling tmp/video-skill/ -> base workdir is two levels above plan.md
                    base_dir = vs_dir.parent.parent
                    state = _load_state(base_dir)
                    if state:
                        changed = _stamp_trace_meta(state, inp)
                        if state.get("status") == "extracted":
                            state["status"] = "awaiting_approval"
                            state["plan_written_at"] = datetime.now(timezone.utc).isoformat()
                            changed = True
                        if changed:
                            _save_state(base_dir, state)
                    _refresh_map_if_available(vs_dir)
                elif fname == "map_notes.json":
                    base_dir = vs_dir.parent.parent
                    state = _load_state(base_dir)
                    if state and _stamp_trace_meta(state, inp):
                        _save_state(base_dir, state)
                    _refresh_map_if_available(vs_dir)

    # Per Antigravity PostToolUse contract, always output {}
    _emit({})


def cmd_stop(inp: dict[str, Any]) -> None:
    if inp.get("continuationActive"):
        _emit({})
        return
    if inp.get("terminationReason") != "NO_TOOL_CALL":
        _emit({})
        return

    cwd = _resolve_cwd(inp)
    state = _load_state(cwd)
    if not state:
        _emit({})
        return

    # Only intervene if extraction finished but plan.md has NOT been drafted yet
    if state.get("status") == "extracted":
        plan_path = cwd / "tmp" / "video-skill" / "plan.md"
        if not plan_path.exists():
            _emit(
                {
                    "decision": "continue",
                    "reason": (
                        "Video Skill workflow incomplete: keyframes were extracted into tmp/video-skill/frames/ "
                        "but tmp/video-skill/plan.md has not been drafted yet. Inspect the keyframes listed in "
                        "tmp/video-skill/manifest.json, write tmp/video-skill/plan.md, and then pause for user approval."
                    ),
                }
            )
            return
        # If plan.md already exists on disk, normalize state to awaiting_approval and allow stop
        state["status"] = "awaiting_approval"
        _save_state(cwd, state)

    _emit({})


def cmd_cli_status(cwd: Path) -> None:
    state = _load_state(cwd)
    print(json.dumps(state or {"status": "idle"}, indent=2, ensure_ascii=False))


def cmd_cli_set_status(cwd: Path, new_status: str, blocker: str | None = None) -> None:
    state = _load_state(cwd) or {}
    state["status"] = new_status
    if new_status == "blocked_hitl":
        state["blocker"] = blocker or "Waiting for human action"
        state["paused_at"] = datetime.now(timezone.utc).isoformat()
        state["hitl_pauses"] = int(state.get("hitl_pauses") or 0) + 1
    elif new_status in ("executing", "approved", "completed"):
        state["blocker"] = None
        if new_status == "completed":
            state["completed_at"] = datetime.now(timezone.utc).isoformat()
    _save_state(cwd, state)
    _refresh_map_if_available(cwd / "tmp" / "video-skill")
    extra = f" ({state['blocker']})" if state.get("blocker") else ""
    print(f"Video Skill state updated: {new_status}{extra}")
    if new_status == "completed":
        print("Optional next step: run `video-skill-feedback` to capture run metrics & growth points.")


def cmd_cli_reset(cwd: Path) -> None:
    path = _state_path(cwd)
    if path.exists():
        path.unlink()
        print(f"Removed {path}")
    else:
        print("No active Video Skill state found.")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if len(sys.argv) < 2:
        _emit({})
        return

    sub = sys.argv[1]
    if sub == "pre-invocation":
        cmd_pre_invocation(_read_stdin_json())
    elif sub == "pre-tool":
        cmd_pre_tool(_read_stdin_json())
    elif sub == "post-tool":
        cmd_post_tool(_read_stdin_json())
    elif sub == "stop":
        cmd_stop(_read_stdin_json())
    elif sub == "status":
        cmd_cli_status(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd())
    elif sub == "approve":
        cmd_cli_set_status(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd(), "executing")
    elif sub == "pause":
        workdir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()
        reason = " ".join(sys.argv[3:]).strip() if len(sys.argv) > 3 else "Waiting for human action"
        cmd_cli_set_status(workdir, "blocked_hitl", blocker=reason)
    elif sub == "resume":
        cmd_cli_set_status(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd(), "executing")
    elif sub == "complete":
        cmd_cli_set_status(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd(), "completed")
    elif sub == "reset":
        cmd_cli_reset(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd())
    else:
        _emit({})


if __name__ == "__main__":
    main()
