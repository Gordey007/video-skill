# Video Skill

An open **Agent Skill** for building, co-building, explaining, and auditing dual-layer **`[SI]` / `[H]` Video Skill** tutorials (YouTube/Bilibili URLs or local MP4/MKV/WebM renders) with up to **98% vision-token reduction**, upfront human-prerequisite analysis, a living plan with execution log, mid-run human-in-the-loop (HITL) pause/resume, and opt-in interactive HTML visualizations.

Works with **Claude Code**, **Kimi Code**, **Cursor**, **Codex**, **Gemini CLI**, **Windsurf**, **Antigravity**, and any other coding agent supporting the [Agent Skills](https://skills.sh) format.

## Installation

Choose either the **universal skill** (works in any agent) or the **full plugin bundle** (adds deterministic lifecycle hooks & an isolated extractor subagent in Antigravity):

| Feature | Universal Skill (`npx skills add`) | Full Plugin (`git clone` in Antigravity) |
| :--- | :---: | :---: |
| Works in Claude Code, Kimi Code, Cursor, Codex, Antigravity, etc. | Yes | Antigravity only |
| OpenCV `[SI]` / `[H]` / `[H+SI]` extractor + `yt-dlp` + env preflight | Yes | Yes |
| Primary analysis, Human Prep checklist, living `plan.md`, HITL & adaptive teaching | Yes | Yes |
| Hard lifecycle hooks (`hooks.json`: raw-video block, approval & HITL pause/resume gates) | Prompt-enforced | **Hook-enforced** |
| Always-on rules (`rules/AGENTS.md`) & isolated subagent (`video-skill-extractor`) | — | **Included** |

### Option 1 — Universal Skill (Recommended for Any Agent)

```bash
npx skills add Gordey007/video-skill
```

Installs the self-contained `skills/video-skill/` bundle (`SKILL.md`, `scripts/`, `references/`, `examples/`). Everything needed to download, extract frames, run environment preflight, draft a living plan, handle HITL follow-ups, teach, and build works out of the box.

### Option 2 — Full Antigravity Plugin (With Lifecycle Hooks & Subagent)

Clone the entire repository into Antigravity's global plugins directory so `plugin.json`, `hooks.json`, `rules/AGENTS.md`, and `agents/video-skill-extractor.md` are active alongside the skill:

**macOS / Linux:**
```bash
git clone https://github.com/Gordey007/video-skill.git ~/.gemini/config/plugins/video-skill
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/Gordey007/video-skill.git "$env:USERPROFILE\.gemini\config\plugins\video-skill"
```

The plugin loads automatically on the next turn.

> **Runtime requirements (both options):** Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (recommended — `uv run --script` automatically installs `yt-dlp`, `opencv-python-headless`, and `numpy` in an isolated cache without touching your project environment).

## Quick Usage

Drop any Video Skill link into your coding agent — choose both the **frame mode** (`-si` / `-si+h`) and **how you want to collaborate**:

- **Build (`-si`, default)** — primary analysis, human prep checklist, living plan, logged execution with HITL:
  > Run `video-skill -si` on `https://www.youtube.com/watch?v=EToYLda9izI`
- **Co-Build / Guided Learning** — step-by-step explanations adapted to your experience level:
  > Help me understand and co-build this Video Skill step-by-step: `https://www.youtube.com/watch?v=EToYLda9izI`
- **Explain / Review Only** — understand the architecture without touching your repo (can also opt into `-si+h` or an interactive HTML visual):
  > Explain the architecture in this Video Skill (`-si+h`): `https://www.youtube.com/watch?v=EToYLda9izI`
- **Author QA Mode (`--audit-only`)** — verify your own local MP4 render before publishing:
  ```bash
  uv run --script skills/video-skill/scripts/process_video_skill.py path/to/course.mp4 --mode si --audit-only
  ```

## How It Works (5-Phase Living Workflow)

1. **Extract & Environment Preflight**: Fetches the video stream (preferring H.264 `avc1` for ~5x faster decoding) + subtitles via `yt-dlp` (or loads a local MP4 + `narration.json`), runs dual-signal OpenCV `[SI]`/`[H]`/`[H+SI]` classification and foreground-IoU deduplication (~98% frame reduction), and records already-installed local tools (`uv`, `git`, `node`, `docker`, etc.) in `manifest.json`.
2. **Primary Analysis & Human Prerequisites**: Separates **human-only setup** (accounts, OAuth logins, dashboard product creation, API keys, local GUI services) from **agent setup** — skipping already-detected tools and always offering an offline/placeholder fallback where possible.
3. **Prep & Approval Gate**: Drafts a living checkboxed `tmp/video-skill/plan.md` and pauses so the human can complete prerequisites, adjust the plan, or approve offline/placeholder execution.
4. **Logged Execution, Mid-Run HITL & Plan Amendments**: Checks off `- [x]` steps and appends to `## Execution Log`. If an unexpected blocker requires human action mid-run (missing key, login, service startup, breaking API drift), logs `- [!]`, pauses (`blocked_hitl`), asks the human with concrete steps, verifies upon return, amends `plan.md` if needed, and continues.
5. **Adaptive Teaching & Opt-In Visuals**: Tailors explanation depth to available user context/memory without nagging. Extra token spend (`-si+h` human slides or a self-contained single-file `tmp/video-skill/visual.html` walkthrough) is **never generated silently** — it is offered explicitly with a token-cost heads-up first.

## What the Optional Hooks Do (`hooks.json`)

When installed as a full plugin, `hooks.json` adds lightweight stdlib-only (<30ms, silent outside Video Skill runs) guardrails on top of `SKILL.md`:

- **`PreToolUse` (Raw Video Guard)**: Hard-blocks (`deny`) accidental reads of `tmp/video-skill/video.*` so the model never burns vision tokens on the raw MP4.
- **`PreToolUse` (Approval & HITL Gate)**: Prompts confirmation (`ask`) if the agent tries to write project files outside `tmp/video-skill/` while `status` is `extracted`, `awaiting_approval`, or `blocked_hitl` (writes inside `tmp/video-skill/` like `plan.md` logs or opt-in `visual.html` remain allowed).
- **`PostToolUse` & `PreInvocation` (State Machine)**: Tracks `extracted -> awaiting_approval -> executing <-> blocked_hitl -> completed` automatically when `plan.md` is written, when the user approves, and when the user replies to a mid-run HITL blocker.
- **`Stop` (Completeness Guard)**: Prevents stopping right after frame extraction if `plan.md` has not been drafted yet, while allowing clean pauses at `awaiting_approval` and `blocked_hitl`.

## Repository Layout

```text
video-skill/
├── skills/video-skill/                    # Self-contained Agent Skill (installed by `npx skills add`)
│   ├── SKILL.md                           # Main 5-phase living workflow runbook
│   ├── scripts/
│   │   ├── process_video_skill.py         # PEP 723 OpenCV + yt-dlp extractor & env preflight
│   │   ├── clean_transcript.py            # VTT / SRT / JSON3 / narration.json cleaner
│   │   └── hooks_guard.py                 # Stdlib-only lifecycle hook & HITL state helper
│   ├── references/
│   │   ├── format-spec.md                 # [SI] / [H] / [H+SI] visual contract & manifest schema
│   │   ├── plan-template.md               # Living plan template (human prep, checkboxes, log)
│   │   ├── hitl-protocol.md               # Human prerequisites, mid-run HITL pause/resume & amendments
│   │   ├── teaching-and-visuals.md        # User personalization, co-build & opt-in HTML visual spec
│   │   └── troubleshooting.md             # yt-dlp, thresholds, Windows/Bash & state commands
│   └── examples/
│       └── sample-plan.md                 # Worked living plan.md example with log & amendments
├── plugin.json                            # Full plugin manifest (Antigravity)
├── hooks.json                             # Deterministic lifecycle hooks
├── rules/AGENTS.md                        # Always-on guardrails
├── agents/video-skill-extractor.md        # Isolated vision subagent for long videos
└── assets/logo.svg                        # Icon asset
```

## License

[MIT](./LICENSE)
