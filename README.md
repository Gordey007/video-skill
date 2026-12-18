# Video Skill

An open **Agent Skill Suite & Antigravity Plugin (`v0.5.0`)** for building, co-building, explaining, and auditing dual-layer **`[SI]` / `[H]` Video Skill** tutorials (YouTube/Bilibili URLs or local MP4/MKV/WebM renders) with **~98% vision-token reduction**, **visual `[SI]` `AGENT REPLAY` (`si-replay/v1`) deterministic web & Windows desktop execution** (Patchright + native Windows UIA / WinRT OCR + fast CAPTCHA/auth HITL), a deterministic **Apple-glass Interactive Video Map & Live Plan Graph**, upfront human-prerequisite analysis, mid-run HITL pause/resume, flash-tiered subagents, and a **self-improving retrospective & safe plugin evolution loop**.

- **Flagship Full Plugin**: **Antigravity** (verified end-to-end across `build`, `guide`, and `explain` modes; adds inline `<agent-embed>` interactive Video Map & Live Plan Graph, deterministic lifecycle hooks, automatic `PostToolUse` map syncing, lazy `[H]` preview guard, `$PLUGIN_DATA` media cache, 3 specialized subagents, and deep session tracing via `transcript.jsonl` + read-only SQLite `.db` probing).
- **Universal Agent Skills**: Bundled skills and PEP-723 `uv run --script` runners (`process_video_skill.py`, `web_replay.py`, `desktop_replay.py`, `render_map.py`) are portable to **Claude Code**, **Kimi Code**, **Cursor**, **Codex**, **Gemini CLI**, **Windsurf**, and any agent supporting [Agent Skills](https://skills.sh) via `npx skills add Gordey007/video-skill` *(note: currently E2E/A-B verified primarily on Antigravity)*.

## Installation

| Feature | Universal Skills (`npx skills add`) | Full Plugin (`git clone` in Antigravity — Flagship) |
| :--- | :---: | :---: |
| Works in Claude Code, Kimi Code, Cursor, Codex, Antigravity, etc. | Yes | Antigravity |
| 3 Modular Skills (`video-skill`, `video-skill-feedback`, `video-skill-evolve`) | Yes | Yes |
| OpenCV `[SI]`/`[H]`/`[H+SI]` extractor + visual `[SI]` border-matte guard + full `timeline[]` + lazy `[H]` previews | Yes | Yes |
| Deterministic `AGENT REPLAY` (`si-replay/v1`) runners (`web_replay.py` Patchright + `desktop_replay.py` UIA/WinRT OCR) | Yes (`uv run --script`) | Yes (`uv run --script`) |
| Deterministic Apple-glass `map.html` (Video Map + Live Plan Graph, 0 LLM tokens) | Yes (browser) | Yes (browser + **inline `<agent-embed>`**) |
| Primary Human Prep analysis, living `plan.md`, HITL & adaptive teaching | Yes | Yes |
| Hard hooks (`hooks.json`: raw-video block, lazy-preview guard, HITL gate, auto-map & trace-ID stamping) | Prompt-enforced | **Hook-enforced** |
| Session Feedback Metrics (`feedback_engine.py`) | Workspace artifacts (`manifest.json` + `plan.md`) | **Full Antigravity `transcript.jsonl` + ro SQLite `.db` + subagent rollup** |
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

> **Tip — Enable only when needed (recommended for global installs):**
> While enabled globally, Antigravity executes the plugin's synchronous lifecycle hooks (`PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`) on every model call and file read/write across all workspaces, and injects its always-on `rules/AGENTS.md` plus the 3 skill and 3 subagent descriptions into every conversation's system prompt (~1.4k tokens total — Antigravity and the Agent Skills standard load full `SKILL.md` bodies on demand, but skill/subagent metadata and always-on rules are still loaded upfront).
>
> Keeping `video-skill` **disabled** between Video Skill runs eliminates both the background hook overhead and the prompt-token cost while preserving your cached media and `feedback/` history. Toggle it live (no restart needed):
> - **Antigravity App:** **Customizations → Installed → `video-skill`** (toggle off/on)
> - **Antigravity CLI:** `/plugin disable video-skill` / `/plugin enable video-skill` (or shell: `agy plugin disable video-skill` / `agy plugin enable video-skill`)
> - **Project-only alternative:** Clone into `.agents/plugins/video-skill` inside a single workspace instead of `~/.gemini/config/plugins/` so it loads only in that project.

### Option 2 — Universal Skills (Claude Code, Kimi Code, Cursor, Codex & More)

```bash
npx skills add Gordey007/video-skill
```

Installs the 3 modular sibling skills (`video-skill`, `video-skill-feedback`, `video-skill-evolve`) with all bundled scripts, templates, and references. Everything needed to extract keyframes, generate the standalone Apple-glass `tmp/video-skill/map.html`, analyze human prerequisites, run HITL loops, collect retrospectives, and evolve skills works out of the box.

> **Runtime requirements (both options):** Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (recommended — `uv run --script` automatically installs `yt-dlp`, `opencv-python-headless`, and `numpy` in an isolated cache without touching your project environment).

## Modular 3-Skill Pipeline

Instead of one monolithic prompt, the plugin splits cleanly into 3 discoverable skills that hand off to one another gently (so users don't have to memorize commands or read docs):

1. **`video-skill`** — Extract, map, prep, co-build, explain, or audit a Video Skill tutorial. Ends with a 1-line opt-in offer to collect feedback.
2. **`video-skill-feedback`** — Deterministically crunches the session trace (`0 LLM tokens` on raw logs), attributes friction honestly across **`plugin`**, **`video`**, **`human`**, and **`agent`**, and writes a timestamped report to `<plugin_root>/feedback/<video-slug>/<YYYY-MM-DD_HH-MM-SS>.md`.
3. **`video-skill-evolve`** — Reviews open feedback, candidly debriefs `agent` / `human` / `video` items, safely self-evolves the plugin (**mandatory timestamped backup → minimal edit → `verify` gate → rollback on failure → semver bump**), tracks granular checkboxes, and offers an **opt-in sanitized GitHub Issue / PR draft** for upstream improvements.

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
- **Collect Run Feedback (`video-skill-feedback`)** — analyze where time/tokens went and save a retrospective:
  > Run `video-skill-feedback` on this run and show where we wasted time or tokens
- **Debrief & Safely Evolve (`video-skill-evolve`)** — review open feedback, get tailored tips, upgrade the plugin with backup + version bump, or draft an upstream GitHub Issue:
  > Process open feedback with `video-skill-evolve`

## Deterministic Visual `[SI]` Replay (`v0.5.0` — Teacher → Student)

When a Video Skill tutorial includes **visual `[SI]` setup slides** (annotated real GUI/web screenshots paired with an `AGENT REPLAY` `si-replay/v1` YAML block), the student agent no longer wastes turns or tokens guessing clicks across websites or desktop apps:

1. **Zero-Friction Extraction & Multi-Step Carousel Dedupe**: `process_video_skill.py` validates both the compact purple `[SI]` pill and the outer `#06090D` matte safe-area border (`border_dark_ratio >= 0.85`), capturing visual `[SI]` slides with **0 false positives** on `[H+SI]` titanium or dark cinema clips (~98% frame reduction). When a visual `[SI]` slide cycles through step-by-step screenshots on the left while keeping the right-side `AGENT REPLAY` recipe static, the extractor deduplicates the entire multi-step sequence into **1** primary `frames/si_XXXXs.png` (1× vision tokens) and saves every distinct step screenshot as a lazy JPEG (`previews/si_XXXXs_stepNN.jpg`, `step_previews[]` in `manifest.json`) — opened on demand **only** if replay fails or a user wants to view a step.
2. **1-Command Web Replay (`scripts/web_replay.py`)**: PEP-723 (`patchright` + `pyyaml`) launches the viewer's already-installed **Chrome/Edge** with a persistent profile (`tmp/video-skill/browser-profile`), supports Playwright `role=` / `text=` / CSS selectors + fallbacks + `${VAR}`/`<VAR>`, and **never bypasses auth/CAPTCHAs** — it immediately detects Cloudflare Turnstile, reCAPTCHA, hCaptcha, Arkose, and unexpected OAuth/login redirects, saves `tmp/video-skill/replay-hitl.png`, and returns `status: "hitl"` with `resume_step`.
3. **1-Command Desktop Replay (`scripts/desktop_replay.py`, 6.9 MB deps — zero heavy ML/YOLO)**:
   - **Tier 0 (`config_json`)**: idempotent JSON patching with UTF-8 BOM support and automatic timestamped `.bak` backups (0 GUI clicks, cross-OS).
   - **Tier 1 (Windows UIA)**: native `.NET UIAutomationClient` targeting only target-app HWNDs via Win32 `EnumWindows` + `FromHandle` (popups/menus scanned first, `automation_id` → `role` + multi-language `name[]` with `rel_xy` proximity tie-breaker → `menu_index`).
   - **Tier 2 (Unity / DirectX — WinRT OCR + `maximize` + `rel_xy`)**: built-in offline `Windows.Media.Ocr` + normalized coordinates when no UIA tree exists (e.g. VTube Studio).
   - **Tier 3 (Fast HITL + `A1..H6` Grid)**: saves an annotated coordinate-grid PNG (`tmp/video-skill/desktop-hitl-grid.png`) and hands off immediately to the human instead of looping. Hard-blocks terminals (`cmd`, `powershell`, `pwsh`, `WindowsTerminal`), UAC, `regedit`, `Win`-chords, and `Ctrl+Alt+Del`; physical `Escape` aborts immediately.

```bash
# Validate extracted recipes before Phase 4 execution
uv run --script skills/video-skill/scripts/web_replay.py tmp/video-skill/recipes/vtube-studio-steam.yaml --dry-run
uv run --script skills/video-skill/scripts/desktop_replay.py tmp/video-skill/recipes/obs-websocket-setup.yaml --dry-run

# Resume from step N after human finishes login / 2FA / CAPTCHA / Allow
uv run --script skills/video-skill/scripts/web_replay.py tmp/video-skill/recipes/twitch-dev-register-app.yaml --var APP_NAME=my_bot --start-step 2
```

## Self-Improving Feedback & Safe Evolution (`v0.4.0+`)

Every retrospective is stored locally (and **gitignored** so personal paths or traces are never pushed) under:

```text
<plugin_root>/feedback/<video-slug>/<YYYY-MM-DD_HH-MM-SS>.md
```

### Trace Sources (Antigravity Flagship vs. Other Agents)

- **Antigravity**: Hooks automatically stamp `conversation_id` and `transcript_path` into `tmp/video-skill/state.json`. `feedback_engine.py collect` parses `transcript.jsonl` (wall clock, LLM turns, per-tool call counts, cache hit %, errors, hook interventions, slow gaps `>= 20s`, waste signals, and child subagent rollups) and performs a read-only (`?mode=ro`) probe on `<appDataDir>/conversations/<uuid>.db` for step/error verification — without feeding huge raw logs into the LLM context.
- **Claude Code, Kimi Code, Cursor, Codex & other agents**: Different agents store session logs in different host formats, so `feedback_engine.py` falls back cleanly to workspace artifacts (`tmp/video-skill/manifest.json`, `state.json`, `plan.md` Execution Log), or accepts `--transcript <path>` when available.

### Granular Status Contract & Safe Plugin Self-Upgrades

| Owner Tag | Status Progression | Rule |
| :--- | :--- | :--- |
| **`[plugin]`** | `[ ] open` → `[~] explained` → `[x] fixed` (or `[x] reported`, `[-] deferred/rejected`) | Explaining a plugin bug in chat only marks `[~] explained` (doc status `triaged`). It becomes `[x] fixed` **only** after `backup` → edit → `verify` pass → `bump`. |
| **`[video]` / `[human]` / `[agent]`** | `[ ] open` → `[x] explained` (or `[-] deferred/rejected`) | Debriefing actionable advice or acknowledging agent mistakes closes the item as `[x]` with a real OS timestamp. |

- **Backup & Rollback**: `feedback_engine.py backup` creates a gitignored snapshot in `.backups/v<ver>_<timestamp>/` before any plugin edit; if `feedback_engine.py verify` (strict UTF-8 no-BOM JSON, `plugin.json` schema, `py_compile`, frontmatter, relative Markdown links) fails, `feedback_engine.py rollback <name>` restores immediately.
- **Opt-In Upstream Contribution**: Local self-upgrades stay on your machine (and may be overwritten on update). When `[plugin]` items exist, `video-skill-evolve` notifies you and offers to generate a **sanitized** (secrets & local home paths stripped) GitHub Issue draft (`feedback_engine.py issue-draft`) or PR branch for `https://github.com/Gordey007/video-skill` — **never** auto-submitted without your explicit confirmation.

## Token & Time Optimization Architecture

| Optimization | How It Works | Impact |
| :--- | :--- | :--- |
| **Dual-signal `[SI]`/`[H]`/`[H+SI]` + outer-matte guard + IoU dedupe** | `#8B3DFF` badge + outer `#06090D` border matte (`>= 0.85`) + text-mask Jaccard diff (`1 - IoU`) + visual slide `absdiff` | **~98% fewer Vision frames** (0 false positives on `[H+SI]`/cinema, preserves all visual `[SI]` setup slides) |
| **Deterministic `AGENT REPLAY` (`web_replay.py` / `desktop_replay.py`)** | Transcribes `si-replay/v1` YAML from visual `[SI]` slides into `tmp/video-skill/recipes/` and executes via Patchright / Windows UIA / WinRT OCR | **1 CLI call per setup** instead of multi-turn LLM guessing; instant HITL on CAPTCHA/2FA/Allow |
| **Lazy `[H]` timeline previews (`previews/*.jpg`)** | Indexes all `[H]` chapters by free transcript + saves 1–2 lightweight JPEGs on disk; hooks block auto-reading in `-si` | **Full video map at 0 extra Vision tokens**; inspect 1 specific `[H]` frame only on click/request |
| **Deterministic map & feedback scripts** | Pure-stdlib `render_map.py` & `feedback_engine.py` build HTML maps and crunch multi-hundred-KB traces locally | **0 LLM tokens** for standalone `map.html` and raw trace parsing |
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
- **`PostToolUse` (State, Trace-ID & Live-Map Auto-Sync)**: Auto-stamps Antigravity `conversation_id` / `transcript_path` into `state.json`, transitions `extracted -> awaiting_approval` on `plan.md`, and auto-refreshes `tmp/video-skill/map.html` whenever `plan.md` or `map_notes.json` changes.
- **`PreInvocation` & `Stop`**: Tracks `awaiting_approval -> executing <-> blocked_hitl -> completed` automatically on user approval/follow-up replies, counts HITL pauses, and ensures `plan.md` is drafted before stopping.

> **Tip:** Because Antigravity runs enabled plugin hooks synchronously across all workspaces (including `PreInvocation` before every model call and `PreToolUse`/`PostToolUse` on file reads/writes), disable `video-skill` when you aren't working on a Video Skill tutorial (see [Option 1](#option-1--full-antigravity-plugin-recommended-for-antigravity)) to avoid unnecessary hook invocations and ~1.4k tokens/session of always-on rules and metadata.

## Repository Layout

```text
video-skill/
├── skills/
│   ├── video-skill/                       # Skill 1: Execute, co-build, explain & audit Video Skills
│   │   ├── SKILL.md
│   │   ├── scripts/
│   │   │   ├── process_video_skill.py     # Schema v3 OpenCV + yt-dlp extractor, visual [SI] matte guard, timeline, previews, preflight
│   │   │   ├── web_replay.py              # PEP-723 deterministic Patchright web replay over system Chrome/Edge + CAPTCHA/auth HITL
│   │   │   ├── desktop_replay.py          # PEP-723 deterministic desktop replay (Config JSON -> Windows UIA -> WinRT OCR -> HITL grid)
│   │   │   ├── render_map.py              # Deterministic Apple-glass Video Map & Live Plan Graph renderer
│   │   │   ├── clean_transcript.py        # VTT / SRT / JSON3 / narration.json cleaner
│   │   │   ├── hooks_guard.py             # Stdlib-only lifecycle hooks, HITL state, trace-ID & auto-map sync
│   │   │   └── feedback_engine.py         # Stdlib-only trace analyzer, status tracker, backup/rollback, verify & issue-draft
│   │   ├── references/
│   │   │   ├── replay-runners.md          # si-replay/v1 YAML schema, web_replay.py & desktop_replay.py + MCP interop guide
│   │   │   ├── interactive-map.md         # map_notes.json schema, render_map.py & <agent-embed> guide
│   │   │   ├── format-spec.md             # [SI] / [H] / [H+SI] visual contract & manifest v3 schema
│   │   │   ├── plan-template.md           # Living plan template (human prep, checkboxes, log)
│   │   │   ├── hitl-protocol.md           # Human prerequisites, mid-run HITL pause/resume & amendments
│   │   │   ├── teaching-and-visuals.md    # User personalization, co-build & opt-in visual tiers
│   │   │   └── troubleshooting.md         # yt-dlp, thresholds, Windows/Bash & state commands
│   │   └── examples/
│   │       └── sample-plan.md             # Worked living plan.md example with log & amendments
│   ├── video-skill-feedback/              # Skill 2: Session trace analysis & 4-way retrospective collector
│   │   ├── SKILL.md
│   │   └── references/
│   │       └── feedback-template.md       # Attribution rubric, granular status contract & host trace notes
│   └── video-skill-evolve/                # Skill 3: Feedback debrief, safe backup/verify/bump self-evolution & upstream drafts
│       ├── SKILL.md
│       └── references/
│           └── evolve-protocol.md         # Anti-bloat, backup/rollback SOP & upstream redaction/consent rules
├── plugin.json                            # Full Antigravity plugin manifest (v0.5.0)
├── hooks.json                             # Deterministic lifecycle hooks
├── rules/AGENTS.md                        # Always-on guardrails
├── agents/
│   ├── video-skill-extractor.md           # Isolated OCR/extraction subagent (inherit model)
│   ├── video-skill-tutor.md               # Low-cost [H] discussion & summary subagent (flash)
│   └── video-skill-auditor.md             # Low-cost Phase 5 verification subagent (flash)
├── assets/logo.svg                        # Icon asset
├── feedback/                              # Local gitignored retrospectives (<video-slug>/<datetime>.md)
└── .backups/                              # Local gitignored timestamped snapshots created before self-upgrades
```

## License

[MIT](./LICENSE)
