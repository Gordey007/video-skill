# Video Skill

An open **Agent Skill** for processing dual-layer **`[SI]` / `[H]` Video Skill** tutorials (YouTube/Bilibili URLs or local MP4/MKV/WebM renders) with up to **98% vision-token reduction**, transcript alignment, and a human-in-the-loop approval gate.

Works with **Claude Code**, **Kimi Code**, **Cursor**, **Codex**, **Gemini CLI**, **Windsurf**, and any other coding agent supporting the [Agent Skills](https://skills.sh) format.

## Quick Install

Install in one command:

```bash
npx skills add Gordey007/video-skill
```

Everything required to run the skill (`SKILL.md`, Python extraction & transcript scripts, format specs, plan template, and examples) is self-contained inside `skills/video-skill/`.

> **Runtime requirements:** Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (recommended — `uv run --script` automatically installs `yt-dlp`, `opencv-python-headless`, and `numpy` in an isolated cache without touching your project environment).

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
├── plugin.json                            # Optional plugin bundle manifest
├── hooks.json                             # Optional deterministic lifecycle hooks
├── rules/AGENTS.md                        # Optional always-on guardrails
├── agents/video-skill-extractor.md        # Optional isolated vision subagent for long videos
└── assets/logo.svg                        # Icon asset
```

## Optional Plugin Bundle Extras

Agents that support full plugin bundles (`plugin.json` + `hooks.json` + `rules/` + `agents/`) can also clone the entire repository into their plugins directory to enable:

- **Lifecycle hooks (`hooks.json`)**: Hard-block accidental raw video reads (`tmp/video-skill/video.*`), enforce the `plan.md` approval gate on file writes, auto-detect user approval, and prevent stopping between extraction and planning.
- **Extractor subagent (`agents/video-skill-extractor.md`)**: Isolates vision inspection for long courses (8+ keyframes) from the main context window.

## License

[MIT](./LICENSE)
