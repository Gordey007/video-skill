# Living Implementation Plan Template (`tmp/video-skill/plan.md`)

Use this structure when drafting `tmp/video-skill/plan.md` before the Phase 3 Prep & Approval Gate, and **keep updating Sections 2, 5, 7, and 8 during Phase 4 execution**. Keep every path, package name, and command verbatim from the extracted `[SI]` frames.

```markdown
# Video Skill Living Plan

> **Goal**: `build` *(or `guide`)* | **Status**: `awaiting_approval` *(updates to `executing` -> `blocked_hitl` -> `completed`)*

## 1. Audit Summary & Environment Preflight
- **Source**: `<URL or local file path>`
- **Mode**: `-si` *(or `-si+h`)* | **Classifier**: `badge` *(or `brightness_fallback`)*
- **Transcript**: `available (<N> cues)` *(or `missing — relying on on-frame subtitles`)*
- **Environment Preflight** *(from `manifest.json -> environment`)*:
  - OS: `<Windows / macOS / Linux>` | Python `<version>`
  - Already detected: `<uv, git, ...>` *(skip reinstalling these!)*
  - Missing (if needed by video): `<none / tool names>`
- **Frame Audit**:
  - Sampled (1 FPS): `<sampled_frames_total>`
  - Skipped: `<skipped_human_frames>` `[H]`, `<skipped_hybrid_frames>` `[H+SI]`, `<skipped_blank_frames>` blank, `<skipped_duplicate_frames>` duplicates
  - Saved in `tmp/video-skill/frames/`: `<saved_si_frames>` `[SI]`, `<saved_h_frames>` `[H]`, `<saved_hsi_frames>` `[H+SI]` (total: `<saved_total_frames>`)
  - **Vision Token / Frame Reduction**: `<token_reduction_percent>%`

## 2. Human Prerequisites (Action Required from You)
*(If none are required, write "None — everything can be run locally by the agent.")*

| # | Prerequisite | Why Needed | Status | Offline / Placeholder Fallback |
| :--- | :--- | :--- | :--- | :--- |
| H1 | Create `<Provider>` API key and paste into `<project>/.env` (`<KEY_NAME>=...`) | Required for live API smoke test | `[ ]` Pending | Proceed with placeholder in `.env` and run offline mocked checks only |
| H2 | *(e.g. Log in / start local service / install GUI app)* | `<reason>` | `[ ]` Pending | `<fallback or "Required before Step N">` |

## 3. Extracted Keyframe Map
| Frame | Window | Type | Extracted Artifact / Purpose |
| :--- | :--- | :--- | :--- |
| `si_0095s.png` | `01:25 – 01:38` | `[SI]` | Project initialization (`uv init`, `uv add ...`) |
| `si_0156s.png` | `02:27 – 02:45` | `[SI]` | `.env`, `.gitignore`, `config.py`, `models.py` |

## 4. Architecture & Context
- Core goal and module boundaries (1–4 concise bullets adapted to the user's level).
- *(If `-si+h`)* Key rationale or constraints extracted from `[H]` frames.
- *(If any visual-vs-transcript discrepancy was resolved)* Note that `[SI]` frame text took precedence.

## 5. Living Execution Plan
Use `- [ ]` (pending), `- [x]` (done), `- [!]` (blocked on HITL — see Execution Log).

- [ ] **Step 1 — Initialize environment & dependencies**:
  ```bash
  uv init <project>
  cd <project>
  uv add <packages>
  ```
  *(Note OS adaptations here, e.g., Windows PowerShell + skipping already-installed `uv`.)*
- [ ] **Step 2 — Secrets & Git hygiene**: Create `<project>/.env` (placeholder only; never overwrite existing user `.env`) and ensure `.env` is in `<project>/.gitignore`.
- [ ] **Step 3 — Create source modules**: Write `<list exact files>` verbatim from `[SI]` frames.
- [ ] **Step 4 — Verification**: Run offline syntax/import/mocked checks (and live smoke test only if human provided real credentials in H1).

## 6. Verification Plan
1. **Offline syntax, import & mocked pipeline check** *(runs without live API keys)*:
   ```bash
   uv run python -c "import ...; print('offline checks OK')"
   ```
2. **Live smoke test** *(runs only after H1 is completed and user confirms)*:
   ```bash
   uv run python main.py
   ```

## 7. Plan Amendments
*(Append dated entries if execution reveals drift, dependency updates, or user-requested changes.)*
- *(None yet)*

## 8. Execution Log
*(Append concise timestamped entries during Phase 4: step outcomes, HITL pauses, human resolutions, verification results.)*
- *(Not started — awaiting human prep & plan approval)*
```

## Pre-Pause Quality Checklist
Before presenting `plan.md` at Phase 3, verify:
- [ ] Every saved `si_*.png` in `manifest.json` was inspected.
- [ ] `environment.tools` was checked so already-installed tools are not listed as human prerequisites.
- [ ] All accounts, logins, portals, API keys, and local services requiring human action are isolated in Section 2 with offline fallbacks where possible.
- [ ] No real secrets are hardcoded; `.env` is covered by `.gitignore`.
- [ ] Zero project files outside `tmp/video-skill/` have been modified yet.
