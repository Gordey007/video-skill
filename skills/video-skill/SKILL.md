---
name: video-skill
description: >-
  Process dual-layer [SI]/[H] Video Skill tutorials (YouTube/video URLs or local
  MP4/MKV/WebM renders) by extracting deduplicated keyframes into
  tmp/video-skill/frames/, aligning transcripts in tmp/video-skill/manifest.json,
  drafting tmp/video-skill/plan.md, and pausing for human approval before
  implementing project code. Use when the user shares a Video Skill tutorial link,
  passes -si or -si+h flags, asks to build a project from an agent-ready course
  video, or wants to audit a local course render for [SI] frame parsability.
---

# Video Skill Processor

Execute or audit a dual-layer **Video Skill** tutorial cleanly and deterministically.
Video Skills separate a single video into two visual tracks:

- **`[SI]`** — dark matte (`#06090D`) agent frames with purple `#8B3DFF` `[SI]` badge containing exact commands, schemas, and copy-paste-ready source code.
- **`[H]`** — bright white (`#FFFFFF`) or cinematic human frames covering architecture, intuition, and visual breakdowns.
- **`[H+SI]`** — brushed-titanium hybrid frames (course disclaimers, format guides).

This skill enforces strict vision-token efficiency and human auditability: keyframes are deduplicated by our bundled OpenCV script before the model ever sees an image, and no project file is written until the user approves `tmp/video-skill/plan.md`.

## Modes & Arguments

Parse the user's request for a `<source>` (YouTube/Bilibili URL or local `.mp4`/`.mkv`/`.webm` path) and mode:

- **`-si`** *(default — Token-Saving Mode)*: Extract and inspect only unique `[SI]` code/command keyframes (`si_XXXXs.png`). Skips `[H]` and `[H+SI]` frames to minimize vision tokens.
- **`-si+h`** *(Full Analysis Mode)*: Extract and inspect unique `[SI]`, `[H]`, and `[H+SI]` frames to capture architectural rationale alongside code.
- **`--include-hybrid`**: Optional modifier for `-si` mode that also retains `[H+SI]` frames.
- **`--audit-only`** *(Author QA Mode)*: Extract frames and report parsability/token-reduction metrics on a local render **without** creating a build approval gate or writing project code.

If no URL or local video path is provided, ask the user for one before running anything.

## Workspace Layout

All intermediate artifacts live under `tmp/video-skill/` in the active workspace:

```text
tmp/video-skill/
├── video.<ext>          # Downloaded video stream (URL mode only; NEVER read directly!)
├── transcript.txt       # Cleaned timestamped transcript
├── manifest.json        # Frame index, classifier stats, and per-frame transcript excerpts
├── state.json           # Lifecycle state for approval-gate hooks (omitted in --audit-only)
├── frames/              # Deduplicated settled keyframes only
│   ├── si_0056s.png
│   └── h_0105s.png      # Present only in -si+h mode
└── plan.md              # Reviewable implementation plan awaiting approval
```

## Bundled Scripts & References

Resolve relative paths from this `SKILL.md` directory (`<SKILL_DIR>`):

- Extractor script: [process_video_skill.py](./scripts/process_video_skill.py)
- Transcript cleaner: [clean_transcript.py](./scripts/clean_transcript.py)
- Hook/state helper: [hooks_guard.py](./scripts/hooks_guard.py)
- Visual & classifier spec: [format-spec.md](./references/format-spec.md)
- Plan template: [plan-template.md](./references/plan-template.md)
- Troubleshooting guide: [troubleshooting.md](./references/troubleshooting.md)
- Worked example plan: [sample-plan.md](./examples/sample-plan.md)

## Workflow

### Step 1: Run the Bundled Extractor

Never rewrite or copy the extraction script into the workspace. Run [process_video_skill.py](./scripts/process_video_skill.py) directly using `uv` (preferred — auto-provisions PEP 723 dependencies in an isolated cache) or `python` as fallback:

```bash
# Preferred (zero global installs):
uv run --script "<SKILL_DIR>/scripts/process_video_skill.py" "<SOURCE>" --mode <si|si+h>

# Fallback if uv is unavailable:
python "<SKILL_DIR>/scripts/process_video_skill.py" "<SOURCE>" --mode <si|si+h>
```

Useful flags:
- Local course render with explicit subtitles or HyperFrames `narration.json`: `--subs "<path>"`
- Re-run extraction without re-downloading video: `--reuse-video`
- Author QA check (no build plan / no hook gate): `--audit-only`
- Non-standard dark video without `#8B3DFF` `[SI]` badges: `--classifier brightness --dark-threshold 90`

If extraction fails or returns 0 `[SI]` frames, consult [troubleshooting.md](./references/troubleshooting.md).

### Step 2: Inspect Keyframes & Aligned Transcript (Single Parallel Turn)

1. `process_video_skill.py` prints the exact `Manifest` path and every saved PNG path in stdout.
2. **Large-video rule (`saved_total_frames >= 8`)**: If a `video-skill-extractor` subagent is available, delegate Steps 2–3 to it so heavy vision inspection stays isolated from the main context window.
3. For `< 8` frames, inspect `tmp/video-skill/manifest.json` **and all saved PNG paths printed in stdout in parallel in one turn** using your file/image read tool.
   - **Never** read or pass `tmp/video-skill/video.*` to a multimodal/file-read tool.
   - **Do NOT read `tmp/video-skill/transcript.txt`** in `-si` mode unless a frame's `transcript_excerpt` in `manifest.json` is empty or ambiguous.
   - **Do NOT read `state.json` or `hooks_guard.py`** — lifecycle state is managed automatically when hooks are enabled.
4. For each frame, combine:
   - Exact visual commands, file paths, imports, types, and code from the PNG.
   - Its pre-aligned `transcript_excerpt` in `manifest.json`.
   - **Conflict rule**: Whenever visual code/identifiers on a `[SI]` frame disagree with speech-to-text transcripts (e.g., `langchain-deepseek` vs `"Lang chain deep seek"`), **trust the `[SI]` frame**.
5. In `--audit-only` mode, stop here and report: extraction stats, classifier used, whether every `[SI]` frame is crisp/unclipped/complete, and any false positives or missed frames.

### Step 3: Draft `tmp/video-skill/plan.md`

Read [plan-template.md](./references/plan-template.md) (in parallel with Step 1 if desired) and write a complete, auditable implementation plan directly to `tmp/video-skill/plan.md` immediately after Step 2 (no extra intermediate reads). Include:
- Audit metrics from `manifest.json` (mode, classifier, sampled/skipped/saved counts, token reduction %).
- Every file to create/modify with exact paths and responsibilities.
- Ordered shell commands and OS adaptations (e.g., mapping Bash `cat <<'EOF'` to native file-write tools on Windows PowerShell).
- Required `.env` keys (placeholders only — never invent real secrets) and `.gitignore` hygiene.
- Concrete verification commands (syntax/import check, unit/smoke test).

### Step 4: Mandatory Approval Gate

**STOP immediately after writing `tmp/video-skill/plan.md`.**
Do not run `uv init`, `uv add`, `pip install`, or create/edit project files outside `tmp/video-skill/` until the user approves.

Present a concise summary of the audit stats from `manifest.json` pointing the user to `tmp/video-skill/frames/` and `tmp/video-skill/plan.md`, and ask:

> Please review the extracted keyframes in `tmp/video-skill/frames/` and the implementation plan in `tmp/video-skill/plan.md`. Would you like to approve this plan and start implementation, or request changes first?

### Step 5: Execute, Verify, and Close State

Proceed **only** after explicit user approval (keep tool turns minimal and batched):

1. Run setup/dependency commands (`uv init` / `uv add`, skipping `uv` reinstall if `uv` is already installed).
2. Write all source files and `.env` (placeholder only) in **one parallel batch** of file writes, and ensure `.env` is listed in `.gitignore`. If a live smoke test requires a real API key (such as `DEEPSEEK_API_KEY`), pause and ask the user rather than fabricating a value.
3. Run your offline verification checks **chained with closing lifecycle state** in one command (passing `<WORKDIR>` if working in a subfolder; default is current directory):
   ```bash
   <verification-command> && python "<SKILL_DIR>/scripts/hooks_guard.py" complete "<WORKDIR>"
   ```
   If an import or syntax error occurs, compare against the corresponding `tmp/video-skill/frames/si_*.png` frame and fix it.
4. Keep `tmp/video-skill/` intact for audit unless the user asks to clean it up.
