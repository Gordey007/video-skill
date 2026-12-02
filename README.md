# Video Skill

An open **Agent Skill** for processing dual-layer **`[SI]` / `[H]` Video Skill** tutorials (YouTube/Bilibili URLs or local MP4/MKV/WebM renders) with up to **98% vision-token reduction**, transcript alignment, and a human-in-the-loop approval gate.

Works with **Claude Code**, **Kimi Code**, **Cursor**, **Codex**, **Gemini CLI**, **Windsurf**, **Antigravity**, and any other coding agent supporting the [Agent Skills](https://skills.sh) format.

## Installation

Choose either the **universal skill** (works in any agent) or the **full plugin bundle** (adds deterministic lifecycle hooks & an isolated extractor subagent in Antigravity):

| Feature | Universal Skill (`npx skills add`) | Full Plugin (`git clone` in Antigravity) |
| :--- | :---: | :---: |
| Works in Claude Code, Kimi Code, Cursor, Codex, Antigravity, etc. | Yes | Antigravity only |
| OpenCV `[SI]` / `[H]` / `[H+SI]` extractor + `yt-dlp` + transcript aligner | Yes | Yes |
| `SKILL.md` workflow, `plan.md` approval pause, references & examples | Yes | Yes |
| Hard lifecycle hooks (`hooks.json`: raw-video read block, write gate, stop guard) | Prompt-enforced | **Hook-enforced** |
| Always-on rules (`rules/AGENTS.md`) & isolated subagent (`video-skill-extractor`) | — | **Included** |

### Option 1 — Universal Skill (Recommended for Any Agent)

```bash
npx skills add Gordey007/video-skill
```

Installs the self-contained `skills/video-skill/` bundle (`SKILL.md`, `scripts/`, `references/`, `examples/`). Everything needed to download, extract frames, align transcripts, plan, and build projects works out of the box.

### Option 2 — Full Antigravity Plugin (With Lifecycle Hooks & Subagent)

Clone the entire repository into Antigravity's global plugins directory so `plugin.json`, `hooks.json`, `rules/AGENTS.md`, and `agents/video-skill-extractor.md` are active alongside the skill:

**macOS / Linux:**
```bash
git clone https://github.com/Gordey007/video-skill.git ~/.gemini/config/plugins/video-skill
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/Gordey007/video-skill.git "$env:USERPROFILE\.gemini\config\pluginsideo-skill"
```

The plugin loads automatically on the next turn.

> **Runtime requirements (both options):** Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (recommended — `uv run --script` automatically installs `yt-dlp`, `opencv-python-headless`, and `numpy` in an isolated cache without touching your project environment).

## Quick Usage

Drop any Video Skill link into your coding agent:

- **Token-saving build (`-si`, default)** — extracts only unique dark `[SI]` code/command keyframes:
  > Run `video-skill -si` on `https://www.youtube.com/watch?v=EToYLda9izI`
- **Full analysis (`-si+h`)** — extracts both `[SI]` code frames and `[H]` architecture/theory frames:
  > Run `video-skill -si+h` on `https://www.youtube.com/watch?v=EToYLda9izI`
- **Author QA mode (`--audit-only`)** — test your own local MP4 render before publishing:
  ```bash
  uv run --script skills/video-skill/scripts/process_video_skill.py path/to/course.mp4 --mode si --audit-only
  ```

## How It Works

1. **Download / Load**: Fetches the video stream (preferring H.264 `avc1` for ~5x faster decoding) + original-language subtitles via `yt-dlp`, or reads a local `.mp4`/`.mkv`/`.webm` + optional `.vtt`/`.srt`/`.json3`/`narration.json`.
2. **Dual-Signal OpenCV Classification**:
   - Detects the top-right purple `#8B3DFF` `[SI]` badge paired with the `#06090D` dark matte canvas — preventing false positives on dark cinematic `[H]` hooks and separating `[H+SI]` hybrid disclaimers.
   - Automatically falls back to brightness thresholding for third-party Video Skills without purple badges.
3. **Foreground-IoU Deduplication**: Masks out the badge and bottom subtitle bar and compares binary text masks (`1 - IoU`), ignoring card focus/opacity animations (`0.62 <-> 1.0`) and saving **1 crisp settled PNG per unique slide**.
4. **Aligned Manifest & Plan**: Embeds per-frame `transcript_excerpt` lines in `tmp/video-skill/manifest.json`, drafts `tmp/video-skill/plan.md`, and **pauses for human approval** before creating project files or installing dependencies.

## What the Optional Hooks Do (`hooks.json`)

When installed as a full plugin, `hooks.json` adds lightweight stdlib-only (<30ms, silent outside Video Skill runs) guardrails on top of `SKILL.md`:

- **`PreToolUse` (Raw Video Guard)**: Hard-blocks (`deny`) accidental reads of `tmp/video-skill/video.*` so the model never burns vision tokens on the raw MP4.
- **`PreToolUse` (Approval Gate)**: Prompts confirmation (`ask`) if the agent tries to write project files outside `tmp/video-skill/` before `plan.md` is approved.
- **`PostToolUse` & `PreInvocation` (State Machine)**: Tracks `extracted -> awaiting_approval -> approved` automatically when `plan.md` is written and when the user replies with approval.
- **`Stop` (Completeness Guard)**: Prevents stopping right after frame extraction if `plan.md` has not been drafted yet (still pauses normally once `plan.md` is ready for approval).

## Repository Layout

```text
video-skill/
├── skills/video-skill/                    # Self-contained Agent Skill (installed by `npx skills add`)
│   ├── SKILL.md                           # Main agent workflow runbook
│   ├── scripts/
│   │   ├── process_video_skill.py         # PEP 723 OpenCV + yt-dlp keyframe extractor
│   │   ├── clean_transcript.py            # VTT / SRT / JSON3 / narration.json cleaner
│   │   └── hooks_guard.py                 # Stdlib-only lifecycle hook & state helper
│   ├── references/
│   │   ├── format-spec.md                 # [SI] / [H] / [H+SI] visual contract & manifest schema
│   │   ├── plan-template.md               # Reviewable tmp/video-skill/plan.md template
│   │   └── troubleshooting.md             # yt-dlp, thresholds, Windows/Bash notes
│   └── examples/
│       └── sample-plan.md                 # Worked plan.md example
├── plugin.json                            # Full plugin manifest (Antigravity)
├── hooks.json                             # Deterministic lifecycle hooks
├── rules/AGENTS.md                        # Always-on guardrails
├── agents/video-skill-extractor.md        # Isolated vision subagent for long videos
└── assets/logo.svg                        # Icon asset
```

## License

[MIT](./LICENSE)
