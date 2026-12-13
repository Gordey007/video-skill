---
name: video-skill-evolve
description: >-
  Process open Video Skill feedback reports: debrief agent errors, give tailored practical
  advice to the human and video author, safely self-evolve the video-skill plugin via
  mandatory timestamped backup, verification gate, semver bump, and rollback-on-failure,
  update granular feedback checkboxes ([~] explained vs [x] fixed), and optionally prepare
  a sanitized upstream GitHub Issue or PR for https://github.com/Gordey007/video-skill.
  Use when the user asks to review feedback, process retrospectives, improve or upgrade the
  video-skill plugin from collected feedback, or report plugin issues upstream.
---

# Video Skill Feedback Processor & Safe Self-Evolver

Turn collected feedback in `<plugin_root>/feedback/` into real improvements without breaking the plugin, bloating `SKILL.md`, or marking unfixed plugin issues as done.

## Bundled Script & Reference

Resolve relative paths from this `SKILL.md` directory (`<SKILL_DIR>`):

- Deterministic feedback/evolution engine: [feedback_engine.py](../video-skill/scripts/feedback_engine.py)
- Safety, anti-bloat & upstream protocol: [evolve-protocol.md](./references/evolve-protocol.md)

## Workflow

### Step 1: Discover Open & Triaged Feedback

List all open (`[ ]`) and explained-but-unfixed (`[~]`) items deterministically:

```bash
python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" list --open-only
```

If the user pointed to a specific feedback `.md` file, read that file directly; otherwise read the relevant open/triaged file(s) surfaced by `list`. If no feedback files exist yet, tell the user and offer to run **`video-skill-feedback`** first.

### Step 2: Debrief Non-Code Items (`[agent]`, `[human]`, `[video]`)

Before proposing any plugin edits, address all open non-plugin items in the user's language with clarity and zero blame:

1. **`[agent]` items**: Candidly admit where the agent slipped (e.g., skipped a rule, extra reads, shell blunder) and state the concrete habit to keep next run.
2. **`[human]` items**: Give practical, respectful, level-adapted advice (e.g., prepping keys/tools before approval or how to phrase goals) tailored to any known user context.
3. **`[video]` items**: Present concrete, actionable production suggestions for the course video author (badge contrast, code framing, captions, snippet fixes).
4. Mark each debriefed `[agent]`, `[human]`, and `[video]` item via the engine (which closes them as `[x]` with a real OS timestamp):
   ```bash
   python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" mark "<feedback_file>" <FB-XX> explained --note "<short summary>"
   ```

### Step 3: Gated Plugin Self-Evolution (`[plugin]` Items)

Read [evolve-protocol.md](./references/evolve-protocol.md) before modifying any plugin file.

1. **Explain & Propose First (Approval Gate)**:
   Present each `[plugin]` item, its root cause, the exact minimal file edit(s) proposed, and expected impact. Ask the user whether to:
   - **Apply locally now** (safe backup → edit → verify → semver bump),
   - **Defer for later** (keeps `[~] explained` — never falsely marked `[x]`!), or
   - **Prepare an upstream GitHub Issue/PR** instead (or in addition).
2. **If the user declines editing right now**:
   Mark each explained `[plugin]` item as `explained`:
   ```bash
   python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" mark "<feedback_file>" <FB-XX> explained --note "explained to user; edit deferred"
   ```
   *(The engine enforces `[~] explained` and sets file status to `triaged` so it remains discoverable next time.)*
3. **If the user approves applying plugin edits**:
   Execute the strict 5-step safety sequence — never skip backup or verification:
   - **3a. Mandatory Backup**:
     ```bash
     python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" backup
     ```
     Record the printed `backup_name` (e.g., `v0.4.0_20261213_141500`).
   - **3b. Apply Minimal, Evidence-Backed Edits**:
     Modify only the targeted plugin files (`scripts/`, `skills/*/SKILL.md`, `references/`, `hooks.json`, `rules/`, `agents/`). Never write UTF-8 BOMs to JSON files and never bloat `SKILL.md` with speculative rules.
   - **3c. Deterministic Verification Gate**:
     ```bash
     python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" verify
     ```
     Plus run any targeted functional check for the modified script/hook.
     **If ANY check fails**: immediately restore from backup:
     ```bash
     python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" rollback <backup_name>
     ```
     Report the failure honestly and leave the item as `[~] explained` (never `[x]`).
   - **3d. Semver Bump & Copy Sync**:
     ```bash
     python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" bump patch
     ```
     *(Use `minor` only when adding a new user-facing capability.)* If both a local git repo copy and a global installed copy (`~/.gemini/config/plugins/video-skill`) exist on disk, inform the user and sync them if approved.
   - **3e. Close Fixed Items With Concrete Proof**:
     ```bash
     python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" mark "<feedback_file>" <FB-XX> fixed --note "v<new_ver> · backup: <backup_name> · verify OK"
     ```

### Step 4: Opt-In Upstream Contribution Notification

Whenever at least one `[plugin]` item was found (whether fixed locally or left `[~]`), end with a brief, non-intrusive notice:

> **Upstream tip**: Local improvements stay only on your machine and may be overwritten when you update the plugin. If you'd like the author to merge this fix into the official repository (`https://github.com/Gordey007/video-skill`) so everyone benefits, say the word and I can generate a **sanitized GitHub Issue draft** (secrets & local paths removed) or prepare a **PR branch** — nothing is ever sent or pushed without your confirmation.

If the user opts in:
- Run `python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" issue-draft "<feedback_file>"` and show the sanitized Markdown draft so the user can review and submit it (or run `gh issue create` / create a PR branch only after the user reviews the exact text and explicitly confirms).
- Once submitted upstream, optionally mark the item `reported` with the issue/PR URL via `feedback_engine.py mark "<file>" <FB-XX> reported --note "<url>"`.
