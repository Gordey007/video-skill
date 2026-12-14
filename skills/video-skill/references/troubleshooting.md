# Video Skill Troubleshooting Guide

## 1. `yt-dlp` Download or Subtitle Failures

### YouTube bot-check / 403 / age-restricted video
- Update `yt-dlp[default]` (includes the `yt-dlp-ejs` YouTube JS solver and `pycryptodomex`) via `uv`: `uv run --refresh --script <script> ...`
- Verify the video is Public/Unlisted (not Private) and check whether a VPN/proxy IP triggered the YouTube check.
- If authentication cookies are needed on the user's machine, do **not** bypass auth walls silently; tell the user `yt-dlp` was blocked and ask them to either:
  1. Explicitly approve passing their own signed-in browser session:
     ```bash
     uv run --script <script> "<url>" --cookies-from-browser firefox   # or edge / chrome / brave / safari
     ```
     *(On Windows, Chrome/Edge lock their cookie DB while running or use App-Bound Encryption — close the browser first, use `firefox`, or export Netscape cookies and pass `--cookies path/to/cookies.txt`.)*
  2. Download the MP4 locally and pass the local file path (add `--subs <path>` if needed).
- Use `--no-cache` to bypass persistent `$PLUGIN_DATA/media-cache` reads when forcing a fresh download (e.g., after changing `--max-height` or recovering missing subtitles).

### Subtitles unavailable (`transcript_status: "missing"`)
- Many Video Skill frames include burned-in bottom subtitles on the PNG itself — check those directly when inspecting `frames/*.png`.
- If the user has a local `.vtt`, `.srt`, `.json3`, or HyperFrames `narration.json`, re-run with `--reuse-video --subs <path>`.
- Do **not** blindly invent missing context from guesses; explicitly flag `"Transcript: missing"` in `plan.md`.

## 2. Zero `[SI]` Frames Detected or Unexpected Classification

Check `classifier_used` in `tmp/video-skill/manifest.json`:

1. **Non-standard or third-party Video Skill (no `#8B3DFF` purple `[SI]` badge)**:
   - `auto` automatically falls back to `brightness_fallback` if zero frames have purple badges.
   - If a stray purple graphic in one `[H]` scene accidentally triggered `badge` mode, override explicitly:
     ```bash
     uv run --script <script> "<source>" --reuse-video --classifier brightness --dark-threshold 95
     ```
2. **Heavy compression / low-res 480p video blurred the purple badge**:
   - Re-download at `--max-height 1080` (or `720`) or switch to `--classifier brightness`.
3. **Too many duplicate `[SI]` frames (e.g., cursor blink or animated progress bar)**:
   - Increase `--si-diff` slightly (e.g., `--si-diff 0.22`).
4. **Two distinct `[SI]` slides merged into one (very tiny 1-line edit on a huge code block)**:
   - Lower `--si-diff` slightly (e.g., `--si-diff 0.08`) or decrease `--interval 0.5`.

## 3. Windows PowerShell vs Universal Bash in `[SI]` Frames

`[SI]` frames display universal Bash snippets (designed for macOS/Linux Terminal and Windows Git Bash):

- `cat <<'EOF' > streamer/brain.py ... EOF` → On Windows, **use your native file-write tool** directly instead of translating heredocs into PowerShell!
- `mkdir -p streamer` → File-write tools create parent directories automatically, or use `New-Item -ItemType Directory -Force streamer`.
- `curl -LsSf https://astral.sh/uv/install.sh | sh` → Check `uv --version` first! If `uv` is already installed, skip reinstalling; if missing on Windows, use `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` or `winget install astral-sh.uv`.
- `echo '.env' >> .gitignore` → Edit `.gitignore` cleanly via native file-edit/write tools (avoid PowerShell `>>` UTF-16 BOM encoding issues!).

## 4. Missing Dependencies (`cv2` / `yt_dlp`)

- Preferred path: run via `uv run --script "<SKILL_DIR>/scripts/process_video_skill.py" ...` — PEP 723 metadata automatically resolves `yt-dlp[default]` (including `yt-dlp-ejs` and `pycryptodomex`), `opencv-python-headless`, and `numpy` in an isolated ephemeral environment without touching the user's project `.venv`.
- If `uv` is not installed: install into a dedicated tool venv or run `python -m pip install -q "yt-dlp[default]" opencv-python-headless numpy`.

## 5. Approval Gate / HITL State Management

Inspect, manually approve, pause on a HITL blocker, resume, complete, or clear `tmp/video-skill/state.json`:

```bash
python "<SKILL_DIR>/scripts/hooks_guard.py" status "<WORKDIR>"
python "<SKILL_DIR>/scripts/hooks_guard.py" approve "<WORKDIR>"
python "<SKILL_DIR>/scripts/hooks_guard.py" pause "<WORKDIR>" "Waiting for DEEPSEEK_API_KEY in .env"
python "<SKILL_DIR>/scripts/hooks_guard.py" resume "<WORKDIR>"
python "<SKILL_DIR>/scripts/hooks_guard.py" complete "<WORKDIR>"
python "<SKILL_DIR>/scripts/hooks_guard.py" reset "<WORKDIR>"
```
