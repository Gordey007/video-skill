---
name: video-skill
description: >-
  Process, co-build, or explain dual-layer [SI]/[H] Video Skill tutorials
  (YouTube/video URLs or local MP4/MKV/WebM renders). Extracts deduplicated
  keyframes and local environment preflight into tmp/video-skill/, runs primary
  analysis to surface human prerequisites (accounts, logins, API keys, local
  services), maintains a living checkboxed tmp/video-skill/plan.md with an
  execution log and mid-run HITL pause/resume loop, adapts explanations to the
  user's profile when available, and offers opt-in deep walkthroughs or
  interactive HTML visualizations with upfront token-cost warnings.
---

# Video Skill Processor

Execute, co-build, explain, or audit a dual-layer **Video Skill** tutorial cleanly and token-efficiently.
Video Skills separate one video into two visual tracks:

- **`[SI]`** — dark matte (`#06090D`) agent frames with purple `#8B3DFF` `[SI]` badge containing exact shell commands, schemas, and copy-paste-ready source code.
- **`[H]`** — bright white (`#FFFFFF`) or cinematic human frames covering architecture, intuition, and visual breakdowns.
- **`[H+SI]`** — brushed-titanium hybrid frames (course disclaimers, format guides).

## Modes & Intent

Parse the user's prompt for `<source>` (YouTube/Bilibili URL or local `.mp4`/`.mkv`/`.webm` path), **frame extraction mode**, and **collaboration goal**:

### Frame Extraction Modes
- **`-si`** *(default — Token-Saving)*: Extract only unique `[SI]` code/command keyframes (`si_XXXXs.png`).
- **`-si+h`** *(Full Analysis)*: Extract `[SI]`, `[H]`, and `[H+SI]` frames to capture theory alongside code.
- **`--include-hybrid`**: Optional modifier for `-si` that also retains `[H+SI]` frames.
- **`--audit-only`**: Author QA check on a render without creating a build approval gate or writing project files.

### Collaboration Goals (`--goal`)
- **`build`** *(default when asked to build/run/implement)*: Primary analysis → Human prep + Living plan → Approval gate → Logged execution with mid-run HITL pause/resume → Verification.
- **`guide`** *(co-build / "помоги разобраться" / "давай вместе")*: Same extraction & human prep, then walk step-by-step with the user, explaining each module at their level and letting them steer or edit along the way.
- **`explain`** *(learn/review without writing project code)*: Run with `--goal explain` (often `-si+h` if user asked for full theory; otherwise start with `-si` and offer `-si+h` with a token-cost note) and deliver a tailored walkthrough.

If no URL or local video path is provided, ask for one before running anything.

## Adaptive Personalization & Token-Cost Opt-In

1. **Adapt to the user naturally**: If user preferences, skill level, OS, preferred stack, or memory are already available in conversation context or workspace rules, match your explanation depth, tone, and prerequisite granularity to them (beginner: click-by-click setup & *why* each piece matters; senior: terse checklist & architectural trade-offs). Never fabricate memory or stall with an intake questionnaire.
2. **Never spend extra tokens silently**: Do **not** auto-extract `[H]` frames in `-si` mode and do **not** auto-generate interactive HTML visualizations unprompted. Only when genuinely helpful (complex pipelines, multi-service architecture, or user confusion), **offer it explicitly with a token-cost heads-up** (e.g., *"I can also analyze the `[H]` slides (`-si+h`) or build a self-contained HTML interactive walkthrough — this uses extra tokens, so let me know if you want it"*). Consult [teaching-and-visuals.md](./references/teaching-and-visuals.md) only when teaching, co-building, or generating an opted-in visual.

## Workspace Layout

```text
tmp/video-skill/
├── video.<ext>          # Downloaded video stream (URL mode only; NEVER read directly!)
├── transcript.txt       # Cleaned timestamped transcript
├── manifest.json        # Frame index, env preflight snapshot, per-frame transcript excerpts
├── state.json           # Lifecycle state (extracted -> awaiting_approval -> executing <-> blocked_hitl -> completed)
├── frames/              # Deduplicated settled keyframes only
├── plan.md              # Living plan: human prep, checkboxes, amendments, and execution log
└── visual.html          # Optional standalone interactive visual (ONLY when user opts in)
```

## Bundled Scripts & References

Resolve relative paths from this `SKILL.md` directory (`<SKILL_DIR>`):

- Extractor script: [process_video_skill.py](./scripts/process_video_skill.py)
- Transcript cleaner: [clean_transcript.py](./scripts/clean_transcript.py)
- Hook/state helper: [hooks_guard.py](./scripts/hooks_guard.py)
- Visual & classifier spec: [format-spec.md](./references/format-spec.md)
- Living plan template: [plan-template.md](./references/plan-template.md)
- Human prep, HITL & amendments playbook: [hitl-protocol.md](./references/hitl-protocol.md)
- Adaptive teaching & opt-in HTML visuals: [teaching-and-visuals.md](./references/teaching-and-visuals.md)
- Troubleshooting guide: [troubleshooting.md](./references/troubleshooting.md)
- Worked living plan example: [sample-plan.md](./examples/sample-plan.md)

## Workflow

### Phase 1: Extract & Environment Preflight

Never rewrite or copy the extraction script into the workspace. Run [process_video_skill.py](./scripts/process_video_skill.py) directly using `uv` (preferred — auto-provisions PEP 723 dependencies) or `python`:

```bash
uv run --script "<SKILL_DIR>/scripts/process_video_skill.py" "<SOURCE>" --mode <si|si+h> --goal <build|guide|explain|audit>
```

Useful flags: `--subs "<path>"`, `--reuse-video`, `--audit-only`, `--classifier brightness --dark-threshold 90`.
The script prints the detected local environment (`Env: OS | detected: ... | missing: ...`), `Manifest` path, and every saved PNG path in stdout. If extraction fails or returns 0 `[SI]` frames, read [troubleshooting.md](./references/troubleshooting.md).

### Phase 2: Primary Analysis, Human Prep & Living Plan

1. **Large-video rule (`saved_total_frames >= 8`)**: If a `video-skill-extractor` subagent is available, delegate frame inspection & initial `plan.md` drafting to it.
2. Otherwise, inspect `tmp/video-skill/manifest.json` **and all saved PNG paths printed in stdout in parallel in one turn** using your file/image read tool.
   - **Never** read or pass `tmp/video-skill/video.*` to a multimodal/file-read tool.
   - **Do NOT read `tmp/video-skill/transcript.txt`** in `-si` mode unless a frame's `transcript_excerpt` in `manifest.json` is empty or ambiguous.
   - **Do NOT read `state.json` or `hooks_guard.py`** — lifecycle state is managed automatically when hooks are enabled.
   - **Conflict rule**: Whenever visual code/identifiers on a `[SI]` frame disagree with speech-to-text transcripts, **trust the `[SI]` frame**.
3. **Separate Human Prerequisites from Agent Work** (consult [hitl-protocol.md](./references/hitl-protocol.md) if external accounts, OAuth, API keys, paid services, or GUI installs appear):
   - Cross-check required tools against `manifest.json -> environment.tools` so you never ask the human to install tools already present.
   - Clearly list everything the **human** must prepare (signups, logins, dashboard product/app creation, API keys/tokens, starting local GUI services/hardware) along with an **offline/placeholder fallback** whenever live credentials aren't needed to build and verify offline.
4. For `--goal explain` or `--audit-only`, stop after analysis and present the tailored explanation/QA report (offering optional `-si+h` or HTML visual with a token-cost warning if genuinely helpful).
5. For `build` or `guide`, read [plan-template.md](./references/plan-template.md) and write the living `tmp/video-skill/plan.md` containing: Audit Summary & Env Preflight, Human Prerequisites table, Keyframe Map, Architecture, Checkboxed Living Execution Plan (`- [ ]`), Verification Plan, and empty `Plan Amendments` + `Execution Log` sections.

### Phase 3: Mandatory Prep & Approval Gate

**STOP immediately after writing `tmp/video-skill/plan.md`.**
Do not run `uv init`, `uv add`, `pip install`, or create/edit project files outside `tmp/video-skill/` until the user approves.

Present a concise summary tailored to the user:
1. Audit stats from `manifest.json` + links to `tmp/video-skill/frames/` and `tmp/video-skill/plan.md`.
2. **Human Prep Checklist** (only if human actions are required — e.g., creating an API key, logging in, or confirming *"proceed offline with placeholders for now"*).
3. *(Only if appropriate)* A one-line opt-in offer for deeper explanation (`-si+h`) or an interactive HTML walkthrough, explicitly noting that it uses additional tokens.
4. Ask clearly whether the user wants to complete the prep & approve the plan, start in offline/placeholder mode, switch to guided co-build, or request changes first.

### Phase 4: Logged Execution, Mid-Run HITL & Plan Amendments

Proceed **only** after explicit user approval (keep tool turns minimal and batched):

1. **Verify completed human prerequisites** (if the user said they prepared them — e.g. check tool presence or `.env` key existence without printing secret values).
2. **Execute step-by-step and keep `plan.md` alive**:
   - Run setup/dependency commands (`uv init` / `uv add`, skipping installs for tools already detected in `environment.tools`).
   - Write source files and `.env` (placeholder only unless user already placed a real key — never overwrite an existing user `.env`!) in parallel batches, ensuring `.env` is in `.gitignore`.
   - After each milestone (or before pausing/finishing), check off `- [x]` steps and append concise rows to `## Execution Log` in `tmp/video-skill/plan.md`.
   - In `guide` (co-build) mode, pause between logical milestones to explain what was built and confirm the user is ready for the next step.
3. **Mid-Run HITL Loop** (when an unexpected human action or blocker appears during execution — see [hitl-protocol.md](./references/hitl-protocol.md)):
   - Mark the blocked step `- [!]` and log the exact error/blocker in `tmp/video-skill/plan.md`.
   - Set hook state to paused: `python "<SKILL_DIR>/scripts/hooks_guard.py" pause "<WORKDIR>" "<short reason>"`.
   - Send a crisp, numbered **Human Action Request** in chat (*what failed*, *exact steps for the human*, *what happens once they reply*) and **stop**.
   - When the human replies, verify the fix, log resolution in `Execution Log`, amend `## Living Execution Plan` + `## Plan Amendments` if the approach changed (asking confirmation for material scope/dependency changes), and continue.

### Phase 5: Verify, Close State & Optional Learning Offer

1. Run offline verification checks (syntax, imports, mocked pipeline test) **chained with closing lifecycle state** in one command:
   ```bash
   <verification-command> && python "<SKILL_DIR>/scripts/hooks_guard.py" complete "<WORKDIR>"
   ```
   (Run live API smoke tests only if real credentials are present and the user wants a live call.)
2. Update final `- [x]` checkboxes and verification outcome in `tmp/video-skill/plan.md`.
3. Deliver a concise completion report. Only if the project has non-trivial architecture or the user might want to study it further, add a brief opt-in offer (e.g., code walkthrough, `-si+h` theory breakdown, or interactive `tmp/video-skill/visual.html`) **explicitly warning that it spends extra tokens**.
4. Keep `tmp/video-skill/` intact for audit unless the user asks to remove it.
