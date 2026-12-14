#!/usr/bin/env python3
"""Parse, clean, deduplicate, and time-align Video Skill transcripts.

Supports:
- WebVTT (.vtt), including YouTube rolling/karaoke auto-captions
- SubRip (.srt)
- YouTube JSON3 (.json3)
- HyperFrames narration.json ([{id, start, end, audience, text}, ...])
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

_VTT_TS_RE = re.compile(
    r"^(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s+-->\s+(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _to_seconds(h: str | None, m: str, s: str, ms: str) -> float:
    hours = int(h) if h else 0
    return hours * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def format_timestamp(sec: float) -> str:
    total = max(0, int(round(sec)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _normalize_text(raw: str) -> str:
    text = html.unescape(_TAG_RE.sub("", raw))
    return _WS_RE.sub(" ", text).strip()


def _collapse_rolling_cues(raw_cues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse YouTube rolling/karaoke duplicates while preserving timing."""
    collapsed: list[dict[str, Any]] = []
    for cue in raw_cues:
        text = cue["text"].strip()
        if not text:
            continue

        if collapsed:
            prev = collapsed[-1]
            prev_text = prev["text"]
            # Exact duplicate (common across adjacent VTT frames)
            if text == prev_text:
                prev["end_sec"] = max(prev["end_sec"], cue["end_sec"])
                continue
            # Rolling expansion: current line starts with the previous line
            if text.startswith(prev_text) and (cue["start_sec"] - prev["end_sec"]) <= 2.5:
                prev["text"] = text
                prev["end_sec"] = max(prev["end_sec"], cue["end_sec"])
                continue
            # Rolling shrink / trailing repeat already contained in previous cue
            if prev_text.endswith(text) and (cue["start_sec"] - prev["start_sec"]) <= 3.0:
                prev["end_sec"] = max(prev["end_sec"], cue["end_sec"])
                continue

        collapsed.append(
            {
                "start_sec": round(float(cue["start_sec"]), 2),
                "end_sec": round(float(cue["end_sec"]), 2),
                "text": text,
                **({"audience": cue["audience"]} if cue.get("audience") else {}),
            }
        )
    return collapsed


def parse_vtt_or_srt(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8-sig", errors="ignore")
    blocks = re.split(r"\r?\n\r?\n+", raw)
    cues: list[dict[str, Any]] = []

    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue

        ts_idx = -1
        ts_match = None
        for idx, line in enumerate(lines):
            m = _VTT_TS_RE.match(line)
            if m:
                ts_idx = idx
                ts_match = m
                break
        if ts_match is None:
            continue

        start_sec = _to_seconds(*ts_match.groups()[:4])
        end_sec = _to_seconds(*ts_match.groups()[4:8])
        body_lines = [
            _normalize_text(line)
            for line in lines[ts_idx + 1 :]
            if not line.startswith(("Kind:", "Language:"))
        ]
        body_lines = [line for line in body_lines if line]
        if not body_lines:
            continue

        # YouTube VTT often repeats the previous cue on line 1 and adds new text on line 2
        if cues and len(body_lines) >= 2 and body_lines[0] == cues[-1]["text"]:
            body_lines = body_lines[1:]

        text = _WS_RE.sub(" ", " ".join(body_lines)).strip()
        if text:
            cues.append({"start_sec": start_sec, "end_sec": end_sec, "text": text})

    return _collapse_rolling_cues(cues)


def parse_json3(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig", errors="ignore"))
    cues: list[dict[str, Any]] = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = _normalize_text("".join(seg.get("utf8", "") for seg in segs))
        if not text:
            continue
        start_sec = float(ev.get("tStartMs", 0)) / 1000.0
        dur_sec = float(ev.get("dDurationMs", 0)) / 1000.0
        cues.append(
            {
                "start_sec": start_sec,
                "end_sec": start_sec + max(dur_sec, 0.5),
                "text": text,
            }
        )
    return _collapse_rolling_cues(cues)


def parse_narration_json(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig", errors="ignore"))
    if isinstance(data, dict) and "events" in data:
        return parse_json3(path)
    if not isinstance(data, list):
        return []
    cues: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        text = _normalize_text(str(item.get("text", "")))
        if not text:
            continue
        start_sec = float(item.get("start", item.get("start_sec", 0.0)))
        end_sec = float(item.get("end", item.get("end_sec", start_sec + 2.0)))
        cue: dict[str, Any] = {
            "start_sec": round(start_sec, 2),
            "end_sec": round(end_sec, 2),
            "text": text,
        }
        if item.get("audience"):
            cue["audience"] = str(item["audience"])
        cues.append(cue)
    cues.sort(key=lambda c: c["start_sec"])
    return cues


def load_transcript(path: Path | None) -> list[dict[str, Any]]:
    if not path or not path.exists():
        return []
    suffix = path.suffix.lower()
    if suffix in (".vtt", ".srt"):
        return parse_vtt_or_srt(path)
    if suffix == ".json3":
        return parse_json3(path)
    if suffix == ".json":
        return parse_narration_json(path)
    return parse_vtt_or_srt(path)


def render_transcript_text(cues: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for cue in cues:
        ts = format_timestamp(cue["start_sec"])
        aud = f" [{cue['audience']}]" if cue.get("audience") else ""
        lines.append(f"[{ts}]{aud} {cue['text']}")
    return "\n".join(lines)


def slice_transcript(
    cues: list[dict[str, Any]],
    start_sec: float,
    end_sec: float,
    pad_sec: float = 2.0,
) -> list[str]:
    """Return formatted transcript lines overlapping [start_sec - pad, end_sec + pad].

    When pad_sec <= 1.0 (chapter alignment), match by cue midpoint so YouTube rolling
    captions from the end of the previous chapter do not bleed into the next title.
    """
    lo = max(0.0, float(start_sec) - pad_sec)
    hi = float(end_sec) + pad_sec
    use_midpoint = pad_sec <= 1.0
    matched: list[str] = []
    for cue in cues:
        c_start = float(cue["start_sec"])
        c_end = float(cue["end_sec"])
        if use_midpoint:
            mid = (c_start + c_end) / 2.0
            in_window = lo <= mid <= hi
        else:
            in_window = c_end >= lo and c_start <= hi
        if in_window:
            matched.append(f"[{format_timestamp(c_start)}] {cue['text']}")
    return matched


def pick_best_subtitle(candidates: list[Path], preferred_langs: list[str]) -> Path | None:
    if not candidates:
        return None

    def rank(p: Path) -> tuple[int, int, int, str]:
        name = p.name.lower()
        # Prefer explicit preferred languages in declared order
        lang_score = len(preferred_langs)
        for idx, lang in enumerate(preferred_langs):
            token = lang.lower().strip()
            if not token:
                continue
            if f".{token}." in name or f".{token}-" in name or name.endswith(f".{token}.vtt"):
                lang_score = idx
                break
        # Prefer clean manual tracks (e.g., video.en.vtt) over rolling auto-captions (video.en-orig.vtt)
        auto_rank = 1 if ("-orig." in name or "-auto." in name or name.endswith("-orig.vtt")) else 0
        # Prefer .vtt over .srt over .json3 (manual/clean formatting)
        ext_rank = {".vtt": 0, ".srt": 1, ".json3": 2, ".json": 3}.get(p.suffix.lower(), 4)
        return (lang_score, auto_rank, ext_rank, name)

    return sorted(candidates, key=rank)[0]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Clean VTT/SRT/JSON3/narration.json transcripts.")
    parser.add_argument("input", type=Path, help="Path to subtitle or narration file")
    parser.add_argument("-o", "--output", type=Path, help="Optional output transcript.txt path")
    args = parser.parse_args()

    cues = load_transcript(args.input)
    rendered = render_transcript_text(cues)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Wrote {len(cues)} cleaned cues to {args.output}")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
