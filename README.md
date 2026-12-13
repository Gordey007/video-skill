# Video Skill

An open **Agent Skill & Antigravity Plugin** for building, co-building, explaining, and auditing dual-layer **`[SI]` / `[H]` Video Skill** tutorials (YouTube/Bilibili URLs or local MP4/MKV/WebM renders) with **~98% vision-token reduction**, a deterministic **Apple-glass Interactive Video Map & Live Plan Graph**, upfront human-prerequisite analysis, mid-run HITL pause/resume, and flash-tiered subagents.

- **Flagship Full Plugin**: **Antigravity** (adds inline `<agent-embed>` interactive Video Map & Live Plan Graph, deterministic lifecycle hooks, automatic `PostToolUse` map syncing, lazy `[H]` preview guard, `$PLUGIN_DATA` media cache, and 3 specialized subagents).
- **Universal Agent Skill**: Works out of the box in **Claude Code**, **Kimi Code**, **Cursor**, **Codex**, **Gemini CLI**, **Windsurf**, and any agent supporting [Agent Skills](https://skills.sh) via `npx skills add Gordey007/video-skill`.

## Installation

| Feature | Universal Skill (`npx skills add`) | Full Plugin (`git clone` in Antigravity — Flagship) |
| :--- | :---: | :---: |
| Works in Claude Code, Kimi Code, Cursor, Codex, Antigravity, etc. | Yes | Antigravity |
| OpenCV `[SI]`/`[H]`/`[H+SI]` extractor + full `timeline[]` + lazy `[H]` previews | Yes | Yes |
| Deterministic Apple-glass `map.html` (Video Map + Live Plan Graph, 0 LLM tokens) | Yes (browser) | Yes (browser + **inline `<agent-embed>`**) |
| Primary Human Prep analysis, living `plan.md`, HITL & adaptive teaching | Yes | Yes |
| Hard hooks (`hooks.json`: raw-video block, lazy-preview guard, HITL gate, auto-map refresh) | Prompt-enforced | **Hook-enforced** |
| 3-Subagent Cost Optimization (`extractor`, `tutor` on `flash`, `auditor` on `flash`) | — | **Included** |
| Cross-workspace persistent media cache (`$PLUGIN_DATA/media-cache`) | Via `--cache-dir` | **Automatic** |

### Option 1 — Full Antigravity Plugin (Recommended for Antigravity)

Clone directly into Antigravity's global plugins directory:

**macOS / Linux:**
```bash
git clone https://github.com/Gordey007/video-skill.git ~/.gemini/config/plugins/video-skill
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/Gordey007/video-skill.git "$env:USERPROFILE\.gemini\config\plugins\video-skill"
```

The plugin loads automatically on the next turn.

### Option 2 — Universal Skill (Claude Code, Kimi Code, Cursor, Codex & More)

```bash
npx skills add Gordey007/video-skill
```

Installs the self-contained `skills/video-skill/` bundle (`SKILL.md`, `scripts/`, `references/`, `examples/`). Everything needed to extract keyframes, generate the standalone Apple-glass `tmp/video-skill/map.html`, analyze human prerequisites, run HITL loops, and build works out of the box.

> **Runtime requirements (both options):** Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (recommended — `uv run --script` automatically installs `yt-dlp`, `opencv-python-headless`, and `numpy` in an isolated cache without touching your project environment).

## Quick Usage

Two orthogonal axes let you combine **what frames to Vision-inspect (`-si` / `-si+h`)** with **how to collaborate (`build` / `guide` / `explain` / `audit`)**:

- **Build (`-si`, default)** — primary analysis, interactive Video Map + Live Plan Graph, Human Prep checklist, logged execution with HITL:
  > Run `video-skill -si` on `https://www.youtube.com/watch?v=EToYLda9izI`
- **Co-Build / Guided Learning (`guide`)** — step-by-step explanations adapted to your skill level:
  > Show the Video Map and guide me step-by-step through `https://www.youtube.com/watch?v=EToYLda9izI`
- **Explain / Review (`explain`)** — explore `[SI]` + `[H]` chapters via the interactive map without touching your repo:
  > Explain the architecture in `https://www.youtube.com/watch?v=EToYLda9izI`
- **Author QA (`--audit-only`)** — verify your own local MP4 render before publishing:
  ```bash
  uv run --script skills/video-skill/scripts/process_video_skill.py path/to/course.mp4 --mode si --audit-only
  ```

## Token & Time Optimization Architecture

| Optimization | How It Works | Impact |
| :--- | :--- | :--- |
| **Dual-signal `[SI]`/`[H]`/`[H+SI]` + IoU dedupe** | `#8B3DFF` badge + dark-matte check + foreground text-mask Jaccard diff (`1 - IoU`) | **~98% fewer Vision frames** (e.g., 241 → 4 PNGs, 0 false positives) |
| **Lazy `[H]` timeline previews (`previews/*.jpg`)** | Indexes all `[H]` chapters by free transcript + saves 1–2 lightweight JPEGs on disk; hooks block auto-reading in `-si` | **Full video map at 0 extra Vision tokens**; inspect 1 specific `[H]` frame only on click/request |
| **Deterministic map rendering (`render_map.py`)** | Pure-stdlib Python builds the Apple-glass Video Map + Live Plan Graph from `manifest.json` + `plan.md` + tiny `map_notes.json` | **0 LLM output tokens** for standalone `map.html` (and <50ms auto-refresh on every plan edit!) |
| **H.264 `avc1` preference + JS runtime + media cache** | Prefers H.264 over AV1 in `yt-dlp`, auto-detects `deno`/`node`/`bun`, caches URL downloads in `$PLUGIN_DATA` | **~5.2× faster OpenCV decode**; instant repeat runs |
| **3-Subagent context & model tiering** | `video-skill-extractor` (`inherit` OCR), `video-skill-tutor` (`flash` Q&A & `[H]` discussion), `video-skill-auditor` (`flash` verification) | Isolates vision/test bloat from parent thread & cuts Q&A/audit cost **5–10×** |

## Interactive Video Map & Live Plan Graph (`render_map.py`)

Every run generates a localized (`ru` / `en` / `zh`) Apple Space-Black Titanium & Frosted Glass workspace with two tabs:

1. **Video Map**: Proportional timeline scrubber (`00:00 → end`), `[SI]` / `[H]` / `[H+SI]` filters, title + summary per chapter, expandable on-disk frame previews & transcript drawer (in standalone `map.html`), and **1-click Copy-Prompt** buttons (*"Discuss by text (0 vision)"*, *"Inspect 1 frame (`previews/h_XXXXs.jpg`)"*, *"Explain this code"*).
2. **Live Plan Graph**: Interactive node flow parsed directly from `tmp/video-skill/plan.md` and `state.json` (`Preflight → Human Prep → Steps 1..N → Verify`), live status dots (`done`, `pending`, `blocked_hitl`), amendments/execution log, and 1-click collaboration buttons (*"Done, resume"*, *"Discuss node"*, *"Revise step"*).

## Lifecycle Hooks (`hooks.json`)

Lightweight stdlib-only (<40ms, silent outside Video Skill runs) guardrails when installed as a full Antigravity plugin:

- **`PreToolUse` (Raw Video & Lazy Preview Guard)**: Hard-blocks (`deny`) reading `tmp/video-skill/video.*` and blocks accidental reading of `tmp/video-skill/previews/*` during Phase 2 extraction in `-si` mode.
- **`PreToolUse` (Approval & HITL Gate)**: Prompts confirmation (`ask`) on project file writes outside `tmp/video-skill/` while `status` is `extracted`, `awaiting_approval`, or `blocked_hitl`.
- **`PostToolUse` (State & Live-Map Auto-Sync)**: Transitions `extracted -> awaiting_approval` when `plan.md` is written and automatically refreshes `tmp/video-skill/map.html` whenever `plan.md` or `map_notes.json` changes.
- **`PreInvocation` & `Stop`**: Tracks `awaiting_approval -> executing <-> blocked_hitl -> completed` automatically on user approval/follow-up replies, and ensures `plan.md` is drafted before stopping.

## Repository Layout

```text
video-skill/
├── skills/video-skill/                    # Self-contained Agent Skill (installed by `npx skills add`)
│   ├── SKILL.md                           # Main 5-phase living workflow runbook
│   ├── scripts/
│   │   ├── process_video_skill.py         # Schema v3 OpenCV + yt-dlp extractor, timeline, previews, preflight
│   │   ├── render_map.py                  # Deterministic Apple-glass Video Map & Live Plan Graph renderer
│   │   ├── clean_transcript.py            # VTT / SRT / JSON3 / narration.json cleaner
│   │   └── hooks_guard.py                 # Stdlib-only lifecycle hooks, HITL state & auto-map refresh
│   ├── references/
│   │   ├── interactive-map.md             # map_notes.json schema, render_map.py & <agent-embed> guide
│   │   ├── format-spec.md                 # [SI] / [H] / [H+SI] visual contract & manifest v3 schema
│   │   ├── plan-template.md               # Living plan template (human prep, checkboxes, log)
│   │   ├── hitl-protocol.md               # Human prerequisites, mid-run HITL pause/resume & amendments
│   │   ├── teaching-and-visuals.md        # User personalization, co-build & opt-in visual tiers
│   │   └── troubleshooting.md             # yt-dlp, thresholds, Windows/Bash & state commands
│   └── examples/
│       └── sample-plan.md                 # Worked living plan.md example with log & amendments
├── plugin.json                            # Full Antigravity plugin manifest (v0.3.0)
├── hooks.json                             # Deterministic lifecycle hooks
├── rules/AGENTS.md                        # Always-on guardrails
├── agents/
│   ├── video-skill-extractor.md           # Isolated OCR/extraction subagent (inherit model)
│   ├── video-skill-tutor.md               # Low-cost [H] discussion & summary subagent (flash)
│   └── video-skill-auditor.md             # Low-cost Phase 5 verification subagent (flash)
└── assets/logo.svg                        # Icon asset
```

## License

[MIT](./LICENSE)
