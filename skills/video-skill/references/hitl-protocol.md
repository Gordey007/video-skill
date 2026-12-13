# Human Prerequisites, Mid-Run HITL & Living Plan Protocol

Load this reference when a Video Skill requires external accounts, credentials, local services, OS/GUI installs, mid-run human follow-up, or plan changes.

## 1. Primary Analysis: Human Prerequisites vs. Agent Setup

During Phase 2, classify every dependency discovered in `[SI]` frames and transcript excerpts into **Human-Only** vs **Agent-Handled** — always cross-checking `manifest.json -> environment.tools` so you never ask for tools already installed.

| Category | Owner | Examples | How to Present to Human |
| :--- | :--- | :--- | :--- |
| **Accounts & Registrations** | **Human** | Creating DeepSeek / OpenAI / Twitch / Supabase / Vercel / GitHub accounts | Direct signup URL + exact plan/tier note if mentioned in video |
| **Auth, OAuth & 2FA** | **Human** | Browser login, `gh auth login`, cloud CLI login, Twitch OAuth app approval, CAPTCHAs | Exact login command or browser step; never attempt to bypass auth or CAPTCHAs |
| **External Products & Projects** | **Human** | Creating a bot/app in Discord/Telegram/Twitch Developer Portal, creating a DB project, enabling billing | Exact portal steps & fields needed (e.g. redirect URI, scopes) |
| **Secrets & API Keys** | **Human** | `DEEPSEEK_API_KEY`, `TWITCH_TOKEN`, database URLs | Exact `.env` variable name & where to paste it; offer **offline/placeholder mode** so build & offline tests can proceed even without a live key yet |
| **GUI / Privileged Installs & Daemons** | **Human** *(or ask first)* | Docker Desktop, Ollama/CUDA drivers, OBS Studio, Homebrew/winget OS tools requiring admin elevation | Check `environment.tools` first; give OS-specific install/start command only if missing |
| **Project Scaffolding & Code** | **Agent** | `uv init`, `uv add`, `mkdir`, writing source files, `.gitignore`, offline mocked tests | Keep inside Agent Execution Plan; do not burden the human |

### Prerequisite Depth by User Level
- **Beginner / unfamiliar stack**: Briefly explain *why* each prerequisite is needed (e.g., why `.env` is kept out of Git), provide exact step-by-step clicks/commands, and clarify that offline placeholder mode is safe to start with.
- **Experienced developer**: Give a compact 1-line-per-item checklist (`DEEPSEEK_API_KEY -> ai-streamer/.env`, `uv` already detected — skipped).

---

## 2. Mid-Run HITL Pause & Resume Loop

Execution is not fire-and-forget. Pause and hand control to the human whenever you hit a blocker that requires human credentials, authentication, hardware, billing, or a judgment call:

### When to Pause (`blocked_hitl`)
- A required API key, OAuth token, or account permission was missing or rejected (`401` / `403` / insufficient balance).
- A local service must be started or authorized by the human (Docker daemon stopped, Ollama model not pulled/running, browser login required).
- A port conflict, OS permission error, or hardware device (microphone/GPU) requires user choice.
- A dependency or upstream API in the video has changed incompatibly and requires deciding between alternatives.

### Exact Pause Sequence
1. **Update `tmp/video-skill/plan.md`**:
   - Change the affected step checkbox from `- [ ]` to `- [!]` with a brief note.
   - Append an entry to `## Execution Log` recording the timestamp, command/step, and exact error snippet (redacting any secrets!).
2. **Transition lifecycle state** (when hooks are active):
   ```bash
   python "<SKILL_DIR>/scripts/hooks_guard.py" pause "<WORKDIR>" "<short blocker summary>"
   ```
3. **Send a crisp Human Action Request in chat** using 3 parts:
   - **What happened**: 1–2 sentences with the exact blocker (no raw wall of stacktrace).
   - **What you need to do**: Numbered, concrete steps (e.g., create key → paste into `ai-streamer/.env` — never ask the user to paste raw secrets into chat when editing `.env` directly is safer!).
   - **What happens next**: State clearly that once they reply *"done / готово"* (or ask to switch to an offline fallback), you will verify and resume from Step N.
4. **Stop immediately** and wait for the human's reply.

### Exact Resume Sequence (After Human Replies)
1. **Verify first**: Confirm the human action took effect (e.g., check `.env` key is non-placeholder without printing its value, check daemon/port/CLI status). If still failing, explain clearly what is still missing instead of looping blindly.
2. **Log & amend**: Append the resolution to `## Execution Log` in `tmp/video-skill/plan.md`. If the fix changed steps, packages, or file paths, record a dated entry in `## Plan Amendments` and update the remaining `- [ ]` steps.
3. **Continue**: Resume from the blocked step (`- [!] -> - [x]`) and finish remaining steps.

---

## 3. Living Plan Amendments Policy

`tmp/video-skill/plan.md` is a **living plan**, not a frozen contract:

- **Minor tactical adjustments** *(auto-log & continue)*: OS shell syntax adaptation (Bash → Windows PowerShell), minor import/typo fix compared against `si_*.png`, adding an extra offline unit check, updating a deprecated flag with identical behavior. Record a 1-line note in `## Plan Amendments` + `## Execution Log`.
- **Material changes** *(amend `plan.md`, pause & confirm with human first)*: Swapping LLM provider or framework, adding paid/external services not in the video, installing heavy system dependencies, or changing project folder/architecture significantly. Update `plan.md`, call `hooks_guard.py pause`, and get user approval before executing the new steps.
