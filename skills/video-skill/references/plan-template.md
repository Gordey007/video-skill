# Implementation Plan Template (`tmp/video-skill/plan.md`)

Use this exact structure when drafting `tmp/video-skill/plan.md` before the mandatory approval gate. Keep every path, package name, and command verbatim from the extracted `[SI]` frames.

```markdown
# Video Skill Implementation Plan

## 1. Audit Summary
- **Source**: `<URL or local file path>`
- **Mode**: `-si` *(or `-si+h`)* | **Classifier**: `badge` *(or `brightness_fallback`)*
- **Transcript**: `available (<N> cues)` *(or `missing — relying on on-frame subtitles`)*
- **Frame Audit**:
  - Sampled (1 FPS): `<sampled_frames_total>`
  - Skipped: `<skipped_human_frames>` `[H]`, `<skipped_hybrid_frames>` `[H+SI]`, `<skipped_blank_frames>` blank, `<skipped_duplicate_frames>` duplicates
  - Saved in `tmp/video-skill/frames/`: `<saved_si_frames>` `[SI]`, `<saved_h_frames>` `[H]`, `<saved_hsi_frames>` `[H+SI]` (total: `<saved_total_frames>`)
  - **Vision Token / Frame Reduction**: `<token_reduction_percent>%`

## 2. Extracted Keyframe Map
| Frame | Window | Type | Extracted Artifact / Purpose |
| :--- | :--- | :--- | :--- |
| `si_0056s.png` | `00:56 – 01:08` | `[SI]` | Project initialization (`uv init`, `uv add ...`) |
| `si_0125s.png` | `01:57 – 02:11` | `[SI]` | `.env`, `.gitignore`, and `llm.py` (`get_llm`) |

## 3. Architecture & Context
- Core goal and module boundaries (1–4 bullet points).
- *(If `-si+h`)* Key rationale or constraints extracted from `[H]` frames.
- *(If any OCR/transcript discrepancy was resolved)* Note which visual frame took precedence.

## 4. Dependencies & Environment
- **Runtime / Tooling**: e.g. Python 3.11+, `uv`
- **Packages**: exact package names from `[SI]` frames (e.g., `langchain`, `langchain-deepseek`, `python-dotenv`)
- **Environment Variables (`.env`)**:
  - `DEEPSEEK_API_KEY` — placeholder written to `.env` (real key required from user for live API test); `.env` added to `.gitignore`.

## 5. Files to Create or Modify
- `<project_root>/.gitignore` — ignore `.env`
- `<project_root>/.env` — placeholder `DEEPSEEK_API_KEY=sk-your-key-here`
- `<project_root>/llm.py` — `get_llm()` factory returning `ChatDeepSeek`
- `<project_root>/streamer/brain.py` — `ChatPromptTemplate | get_llm() | StrOutputParser()` streaming pipeline

## 6. Ordered Execution Steps
1. Initialize project & install dependencies:
   ```bash
   uv init <project>
   cd <project>
   uv add <packages>
   ```
   *(Note any Windows PowerShell adaptations here if running on Windows.)*
2. Write each source file cleanly via `write_file` (exact contents verified from `si_*.png`).
3. Ensure `.env` is ignored in `.gitignore`.

## 7. Verification Plan
1. Static import & syntax check (no API key required):
   ```bash
   uv run python -c "import llm, streamer.brain; print('imports OK')"
   ```
2. Live streaming smoke test (requires real `DEEPSEEK_API_KEY` in `.env` — ask user before running if placeholder is still present):
   ```bash
   uv run python -m streamer.brain
   ```
```

## Pre-Pause Quality Checklist
Before presenting `plan.md` to the user, verify:
- [ ] Every saved `si_*.png` in `manifest.json` was actually inspected via `read_file`.
- [ ] Every imported module in the extracted code has a matching install command (`uv add` / `pip install`).
- [ ] No real secrets are hardcoded; `.env` is covered by `.gitignore`.
- [ ] Zero project files outside `tmp/video-skill/` have been modified yet.
