# Video Skill Plugin Rules

These guardrails apply whenever executing, co-building, explaining, or auditing a Video Skill tutorial (dual-layer `[SI]` / `[H]` video):

1. **Never inspect raw video files directly.** Always extract deduplicated keyframes via the bundled `skills/video-skill/scripts/process_video_skill.py` and inspect only the PNG images listed in `tmp/video-skill/manifest.json`.
2. **Never inline or rewrite the extraction script.** Run `skills/video-skill/scripts/process_video_skill.py` directly (prefer `uv run --script`; fall back to `python`).
3. **Primary analysis & Human Prep before building.** After extracting keyframes and checking `manifest.json -> environment`, separate human-only prerequisites (accounts, logins, OAuth, API keys, external apps/services) from agent setup, write the living `tmp/video-skill/plan.md`, and pause for human prep/approval before modifying project files outside `tmp/video-skill/`.
4. **Living plan & mid-run HITL.** Update checkboxes and `## Execution Log` in `tmp/video-skill/plan.md` as you build. If an unexpected human blocker or breaking drift appears mid-run, pause cleanly (log `[!]`, call `hooks_guard.py pause`, give clear numbered instructions), and resume/amend the plan once the human replies. Never fabricate credentials, overwrite an existing user `.env`, or commit secrets.
5. **Explicit token-cost opt-in & adaptive teaching.** Adapt explanations to available user context/memory without interrogating the user. Offer deeper `-si+h` walkthroughs or standalone interactive HTML visuals (`tmp/video-skill/visual.html`) only when genuinely useful — and always warn upfront that they spend extra tokens before generating them.
6. **Cross-platform shell fidelity.** `[SI]` frames use universal Bash (`cat <<'EOF'`, `mkdir -p`, `uv run`). On Windows PowerShell, use native file-write tools and clean shell adaptations without altering the resulting project files or dependencies.
