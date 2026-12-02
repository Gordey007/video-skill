# Video Skill Plugin Rules

These guardrails apply whenever executing or auditing a Video Skill tutorial (dual-layer `[SI]` / `[H]` video):

1. **Never inspect raw video files directly.** Always extract deduplicated keyframes via the bundled `skills/video-skill/scripts/process_video_skill.py` and read only the PNG images listed in `tmp/video-skill/manifest.json`.
2. **Never inline or rewrite the extraction script.** Run the bundled `skills/video-skill/scripts/process_video_skill.py` directly (prefer `uv run --script`; fall back to `python`).
3. **Respect the mandatory approval gate.** After extracting keyframes and writing `tmp/video-skill/plan.md`, stop immediately and wait for explicit user approval before running setup/install commands or creating/modifying project files outside `tmp/video-skill/`.
4. **Never commit secrets or fabricate missing API keys.** If `[SI]` frames reference `.env` variables (e.g., `DEEPSEEK_API_KEY`), write only the template placeholder, ensure `.env` is listed in `.gitignore`, and ask the user for real credentials only when live execution requires them.
5. **Cross-platform shell fidelity.** `[SI]` frames use universal Bash (`cat <<'EOF'`, `mkdir -p`, `uv run`). On Windows PowerShell, translate file writes to native file tools (`write_file`) and adapt shell invocations cleanly without altering the resulting project files or dependencies.
