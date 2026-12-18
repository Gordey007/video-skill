---
name: video-skill
description: >-
  Process, co-build, explain, or audit dual-layer [SI]/[H] Video Skill tutorials
  (YouTube/video URLs or local MP4/MKV/WebM renders). Extracts deduplicated [SI]
  keyframes, full chronological [SI]/[H]/[H+SI] chapter timeline with lazy 0-vision
  [H] previews, and environment preflight; renders a deterministic Apple-glass
  interactive Video Map & Live Plan Graph (map.html + Antigravity inline embed);
  surfaces human prerequisites, runs logged execution with mid-run HITL pause/resume,
  and delegates heavy extraction, [H] tutoring, and verification to subagents.
---

# Video Skill Processor

Execute, co-build, explain, or audit a dual-layer **Video Skill** tutorial cleanly and token-efficiently.
Video Skills separate one video into two visual tracks:

- **`[SI]`** — dark matte (`#06090D`) agent frames with purple `#8B3DFF` `[SI]` badge containing exact shell commands, schemas, copy-paste-ready source code, or **visual setup slides** (annotated app/web screenshot + compact `AGENT REPLAY` selector/UIA/OCR recipe for 1-command deterministic execution).
- **`[H]`** — bright white (`#FFFFFF`) or cinematic human frames covering architecture, intuition, and visual breakdowns.
- **`[H+SI]`** — brushed-titanium hybrid frames (course disclaimers, format guides).

## Modes & Intent

Parse the user's prompt for `<source>` (YouTube/Bilibili URL or local `.mp4`/`.mkv`/`.webm` path), **frame extraction mode**, and **collaboration goal**:

### Frame Extraction Modes
- **`-si`** *(default — Token-Saving)*: Vision-inspect only unique `[SI]` code keyframes (`frames/si_*.png`). `[H]` and `[H+SI]` chapters are still indexed in `timeline[]` via free transcripts + lazy `previews/*.jpg` (**0 extra vision tokens** unless the user explicitly asks to inspect 1 specific `[H]` frame!).
- **`-si+h`** *(Full Vision Analysis)*: Vision-inspect `[SI]`, `[H]`, and `[H+SI]` frames to capture visual diagrams alongside code.
- **`--include-hybrid`**: Optional modifier for `-si` that also Vision-inspects `[H+SI]` frames.
- **`--audit-only`**: Author QA check on a render without creating a build approval gate or writing project files.

### Collaboration Goals (`--goal`)
- **`build`** *(default when asked to build/run/implement)*: Extract + preflight → Primary analysis, Human Prep, Living Plan & Interactive Map → Approval gate → Logged execution with mid-run HITL pause/resume → Verification.
- **`guide`** *(co-build / "помоги разобраться" / "давай вместе")*: Same extraction, prep & map, then walk milestone-by-milestone explaining each piece at the user's level.
- **`explain`** *(learn/review without modifying project files)*: Run with `--goal explain` (no write lock), deliver the interactive Video Map + tailored walkthrough, and let the user pick any `[H]` chapter to discuss by text (0 vision) or lazily inspect 1 frame.

If no URL or local video path is provided, ask for one before running anything.

## Subagent Cost & Context Isolation (When Supported)

Use the plugin's specialized subagents to keep heavy vision tokens, long discussions, and noisy test logs out of the main conversation:
- **`video-skill-extractor`** (`model: inherit` for exact code OCR): Delegate Phases 1–2 whenever `saved_total_frames >= 6` or in `-si+h` mode.
- **`video-skill-tutor`** (`model: flash`, 5–10× cheaper, clean context): Delegate `[H]` chapter discussions, conceptual Q&A, localized `map_notes.json` drafting, or lazy 1-frame `previews/h_*.jpg` inspection.
- **`video-skill-auditor`** (`model: flash`): Delegate Phase 5 offline verification (`py_compile`, imports, mocked tests, `.env`/`.gitignore` hygiene) for multi-file projects.

## Adaptive Personalization & Token-Cost Transparency

1. **Adapt to the user naturally**: Match the user's language (`--ui-lang ru|en|zh`) and use any already-available user memory/profile/workspace rules to calibrate explanation depth and Human Prep detail (beginner: click-by-click & *why*; senior: terse checklist & trade-offs). Never fabricate memory or stall with questionnaires.
2. **Transparent visual costs**:
   - **Standalone Interactive Map (`tmp/video-skill/map.html`)**: Rendered deterministically by `render_map.py` (**~0 LLM tokens**) — always generated and auto-refreshed on disk.
   - **Antigravity Inline Map (`<agent-embed>`)**: Compact 2-tab Apple-glass widget (**Video Map** + **Live Plan Graph**, ~900–1,300 output tokens) — shown at Phase 3 & `explain` when `timeline` has `>= 3` chapters (skip inline on `--audit-only` or 1–2 segment clips).
   - **Custom Concept Simulator (`tmp/video-skill/visual.html`)** or **Full `-si+h` re-scan**: **Strict opt-in** — always warn upfront that it spends extra tokens and generate only if the user says yes (see [teaching-and-visuals.md](./references/teaching-and-visuals.md)).

## Workspace Layout

```text
tmp/video-skill/
├── video.<ext>          # Downloaded video stream (URL mode only; NEVER read directly!)
├── transcript.txt       # Cleaned timestamped transcript
├── manifest.json        # Schema v3: frames[], full timeline[], environment preflight, stats
├── state.json           # Lifecycle state (extracted -> awaiting_approval -> executing <-> blocked_hitl -> completed)
├── frames/              # Vision keyframes (si_*.png; plus h_*.png only in -si+h)
├── previews/            # Lazy [H]/[H+SI] JPEGs (0 vision tokens; NEVER auto-read in -si!)
├── map_notes.json       # Tiny localized titles/summaries/tags for timeline[]
├── map.html             # Auto-generated Apple-glass Video Map + Live Plan Graph (0 LLM tokens)
├── plan.md              # Living plan: human prep, checkboxes, amendments, and execution log
└── visual.html          # Optional bespoke concept visual (ONLY when user opts in)
```

## Bundled Scripts & References

Resolve relative paths from this `SKILL.md` directory (`<SKILL_DIR>`):

- Extractor script: [process_video_skill.py](./scripts/process_video_skill.py)
- Deterministic web replay (Patchright + CAPTCHA/auth HITL): [web_replay.py](./scripts/web_replay.py)
- Deterministic desktop replay (Config -> UIA -> WinRT OCR -> HITL): [desktop_replay.py](./scripts/desktop_replay.py)
- Deterministic map renderer: [render_map.py](./scripts/render_map.py)
- Transcript cleaner: [clean_transcript.py](./scripts/clean_transcript.py)
- Hook/state helper: [hooks_guard.py](./scripts/hooks_guard.py)
- Web & desktop replay protocol: [replay-runners.md](./references/replay-runners.md)
- Interactive map & Live Plan Graph spec: [interactive-map.md](./references/interactive-map.md)
- Visual & classifier spec: [format-spec.md](./references/format-spec.md)
- Living plan template: [plan-template.md](./references/plan-template.md)
- Human prep, HITL & amendments playbook: [hitl-protocol.md](./references/hitl-protocol.md)
- Adaptive teaching & opt-in HTML visuals: [teaching-and-visuals.md](./references/teaching-and-visuals.md)
- Troubleshooting guide: [troubleshooting.md](./references/troubleshooting.md)
- Worked living plan example: [sample-plan.md](./examples/sample-plan.md)

## Workflow

### Phase 1: Extract, Preflight & Baseline Map

Never rewrite or copy the extraction script into the workspace. Run [process_video_skill.py](./scripts/process_video_skill.py) directly (`--ui-lang` matched to the user's language):

```bash
uv run --script "<SKILL_DIR>/scripts/process_video_skill.py" "<SOURCE>" --mode <si|si+h> --goal <build|guide|explain|audit> --ui-lang <ru|en|zh>
```

The script automatically probes local tools (`environment`), builds the full chronological `timeline[]` + lazy `previews/*.jpg`, writes `tmp/video-skill/map.html` (0 LLM tokens), and prints `Env`, `Manifest`, `Interactive Map`, and exact `frames/` paths in stdout. If extraction fails (e.g., YouTube bot-check/403) or returns 0 `[SI]` frames, read [troubleshooting.md](./references/troubleshooting.md) — never bypass auth/bot checks silently; ask the user before passing opt-in `--cookies-from-browser <browser>` / `--cookies <cookies.txt>` or a local MP4 path.

### Phase 2: Primary Analysis, Localized Map Notes & Living Plan

1. If `saved_total_frames >= 6` (or `-si+h`), delegate to `video-skill-extractor` when available.
2. Otherwise, inspect `tmp/video-skill/manifest.json` **and all `frames/*.png` paths printed in stdout in parallel in one turn**.
   - **Never** read `tmp/video-skill/video.*`, **never** auto-read `tmp/video-skill/previews/*` in `-si` mode, and **never** read `state.json` or `hooks_guard.py`.
   - **Do NOT read `transcript.txt`** in `-si` mode unless a timeline segment's `transcript_excerpt` is empty.
   - **Conflict rule**: Whenever visual code/identifiers on a `[SI]` frame disagree with speech-to-text transcripts, **trust the `[SI]` frame**.
3. **Separate Human Prerequisites from Agent Work** (read [hitl-protocol.md](./references/hitl-protocol.md) when accounts, OAuth, API keys, portals, or GUI installs appear), cross-checking `manifest.json -> environment.tools` so already-installed tools are skipped.
   - **Visual `[SI]` `AGENT REPLAY` slides**: Whenever a `[SI]` frame displays an `AGENT REPLAY` (`si-replay/v1`) YAML block, transcribe it verbatim into `tmp/video-skill/recipes/<slug>.yaml` during Phase 2 (for `build`/`guide`, NEVER in `explain`) and reference it in `plan.md` so Phase 4 executes it in 1 CLI call (`web_replay.py` / `desktop_replay.py`) — keeping Human Prerequisites minimal (only true HITL checkpoints like Login/2FA/CAPTCHA, passwords, or `Allow` dialogs).
4. Write `tmp/video-skill/map_notes.json` (tiny localized titles/summaries/tags for all `timeline[]` segments — using only `transcript_excerpt` for `[H]` chapters; see [interactive-map.md](./references/interactive-map.md)).
5. For `--goal explain` or `--audit-only`, skip `plan.md` and jump to delivering the localized report (+ interactive map for `explain`).
6. For `build` or `guide`, read [plan-template.md](./references/plan-template.md) and write the living `tmp/video-skill/plan.md`. Writing `plan.md` / `map_notes.json` auto-refreshes `tmp/video-skill/map.html` via hooks (if hooks are not active, run `render_map.py --lang <lang>`).

### Phase 3: Interactive Map, Prep & Approval Gate

**STOP immediately after writing `tmp/video-skill/plan.md`.**
Do not run `uv init`, `uv add`, `pip install`, or create/edit project files outside `tmp/video-skill/` until the user approves.

1. Link the free standalone map `tmp/video-skill/map.html`. If the host supports Antigravity `<agent-embed>` and `timeline` has `>= 3` segments, generate `--inline-out tmp/video-skill/embed_inline.html` via `render_map.py`, register it in the artifact directory via `write_file` (`UserFacing: true, RequestFeedback: false`), and embed it inline (see [interactive-map.md](./references/interactive-map.md)).
2. Present a concise summary tailored to the user: audit stats, links to `frames/` & `plan.md`, and the **Human Prep Checklist** (with offline/placeholder fallback).
3. Ask whether to complete prep & approve, proceed in offline/placeholder mode, switch to `guide` (co-build), or discuss any `[H]` chapter from the map first.

### Phase 4: Logged Execution, Mid-Run HITL & Plan Amendments

Proceed **only** after explicit user approval:

1. Verify any completed human prerequisites (never print raw secret values or overwrite an existing user `.env`).
2. Execute step-by-step (batched writes, OS adaptations, skipping already-detected tools). Update `- [x]` checkboxes and `## Execution Log` in `tmp/video-skill/plan.md` — hooks automatically keep the **Live Plan Graph** in `map.html` synced.
   - **Visual `[SI]` `AGENT REPLAY` slides (web / desktop setup)**: Load [replay-runners.md](./references/replay-runners.md), save the extracted recipe to `tmp/video-skill/recipes/<slug>.yaml`, and run **`web_replay.py`** (Patchright over system Chrome) or **`desktop_replay.py`** (Config JSON -> Windows UIA -> WinRT OCR -> Maximize+rel_xy) in **1 command** instead of guessing clicks with LLM loops. Do **not** auto-read `step_previews` (`tmp/video-skill/previews/si_*_stepNN.jpg`) in Phase 2 — inspect a specific step preview lazily in Phase 4 **only** if replay hits `selector_mismatch`/`control_not_found` and you need visual context to recover or explain the step. On any `"status": "hitl"` (CAPTCHA, login, 2FA, `Allow`, or changed UI), immediately pause via `hooks_guard.py pause` and let the human finish fast.
3. If the user clicks/pastes a `[H]` discussion prompt mid-run, delegate to `video-skill-tutor` (`flash`): discuss by transcript first (0 vision), and inspect a single `previews/h_*.jpg` only when explicitly requested.
4. **Mid-Run HITL Blocker** (see [hitl-protocol.md](./references/hitl-protocol.md)): mark `- [!]`, log error in `plan.md`, run `python "<SKILL_DIR>/scripts/hooks_guard.py" pause "<WORKDIR>" "<reason>"`, send a numbered Human Action Request, and stop. On reply, verify, log resolution, amend `plan.md` if needed, and resume.

### Phase 5: Verify, Close State & Optional Deep-Dive Offer

1. Run offline verification checks (delegate to `video-skill-auditor` on `flash` for larger multi-file projects) **chained with closing lifecycle state**:
   ```bash
   <verification-command> && python "<SKILL_DIR>/scripts/hooks_guard.py" complete "<WORKDIR>"
   ```
2. Update final `- [x]` checkboxes and `## Execution Log` in `tmp/video-skill/plan.md` (auto-syncing final `map.html`).
3. Report results cleanly. Only if genuinely valuable, offer an opt-in custom interactive concept simulator (`visual.html`) or deeper `-si+h` walkthrough — **always warning upfront about extra token cost**.
4. Keep `tmp/video-skill/` intact for audit unless the user asks to remove it.
5. **Opt-in retrospective handoff (1 line)**: Let the user know they can run **`video-skill-feedback`** to record objective run metrics & root-cause takeaways (and **`video-skill-evolve`** afterward to debrief or safely upgrade the plugin).
