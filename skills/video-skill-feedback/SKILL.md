---
name: video-skill-feedback
description: >-
  Analyze a completed or stalled Video Skill run, compute objective session metrics
  deterministically (duration, LLM turns, tool counts, tokens, errors, hook blocks,
  waste signals) from Antigravity transcript.jsonl + read-only SQLite DB (or cross-agent
  workspace artifacts), attribute friction across plugin, video, human, and agent, and
  write a timestamped retrospective into <plugin_root>/feedback/<video-slug>/. Use when
  the user asks for feedback, postmortem, session audit, or wants to see why a Video Skill
  run was slow, noisy, or failed.
---

# Video Skill Feedback Collector

Capture structured, evidence-backed retrospectives after any Video Skill run so friction is attributed honestly (`plugin` vs `video` vs `human` vs `agent`) and fed cleanly into `video-skill-evolve`.

## Bundled Script & Reference

Resolve relative paths from this `SKILL.md` directory (`<SKILL_DIR>`):

- Deterministic feedback engine: [feedback_engine.py](../video-skill/scripts/feedback_engine.py)
- Attribution rubric & status contract: [feedback-template.md](./references/feedback-template.md)

## Workflow

### Step 1: Collect Objective Metrics Deterministically (0 LLM Tokens on Raw Logs)

Never read a raw multi-hundred-KB `transcript.jsonl` into context to count tokens or tool calls. Run the deterministic collector first:

```bash
python "<SKILL_DIR>/../video-skill/scripts/feedback_engine.py" collect --workdir "<WORKDIR>"
```

Optional overrides when analyzing a different run or session:
- `--conversation-id <uuid>` — analyze a specific Antigravity session ID (otherwise auto-read from `tmp/video-skill/state.json`, which hooks stamp automatically).
- `--transcript <path/to/transcript.jsonl>` — point directly to a transcript file.
- `--video-slug <slug>` — override the output folder name under `<plugin_root>/feedback/<slug>/`.

How tracing adapts across hosts:
- **Antigravity (Flagship)**: Parses `transcript.jsonl`, recursively summarizes direct child subagents, and probes `conversations/<uuid>.db` in read-only mode (`?mode=ro`) for step/error verification.
- **Other agents (Claude Code, Kimi Code, Cursor, Codex, etc.)**: Automatically falls back to `tmp/video-skill/manifest.json`, `state.json`, and `plan.md` Execution Log.

The script creates `<plugin_root>/feedback/<video-slug>/<YYYY-MM-DD_HH-MM-SS>.md` using real OS timestamps and prints a compact stdout summary of metrics, waste signals, and errors.

### Step 2: Refine Qualitative Root-Cause Analysis

Read the newly created feedback `.md` file (and check [feedback-template.md](./references/feedback-template.md) when attribution between `plugin`, `video`, `human`, and `agent` is subtle).

Only inspect a single specific line in `transcript_full.jsonl` if an error or waste signal in Section 2 is truncated and ambiguous.

Edit Sections 3–5 of the generated feedback `.md` file:
1. **Section 3 (Friction & Root-Cause Attribution)**: Diagnose *where* time or tokens were spent and assign honest, 1-line-evidenced attribution across:
   - **`plugin`** — scripts, `SKILL.md`, `references/`, hooks, `render_map.py`, or subagent prompts.
   - **`video`** — missing/faint `[SI]` badge, clipped/unreadable code, broken snippet, missing/poor captions, or confusing narration.
   - **`human`** — skipped prerequisite, missing key/account setup, slow/unclear follow-up, or workflow friction.
   - **`agent`** — ignored a clear `SKILL.md` rule, misread `plan.md`, shell escaping blunder, or redundant file reads.
2. **Section 4 (Actionable Growth Items)**: Keep or refine the starter items and add any missed concrete items using the exact parseable line format so `feedback_engine.py list` and `mark` track them cleanly:
   ```markdown
   - [ ] `FB-01` [plugin] `open`: <specific, minimal, evidence-backed improvement>
   - [ ] `FB-02` [human] `open`: <clear practical advice>
   - [ ] `FB-03` [video] `open`: <concrete video/course author suggestion>
   - [ ] `FB-04` [agent] `open`: <honest mistake and prevention rule>
   ```
   - Never fabricate metrics, timestamps, or synthetic faults — if the run was genuinely clean, keep a single item or mark it `[-] rejected: clean run, no friction`.
3. **Section 5 (Tailored Takeaways & Advice)**: Match the user's language and adapt advice depth to any known user skill level/context (never patronizing).

### Step 3: Deliver Concise Markdown Digest & Pipeline Handoff

Do **not** generate heavy HTML for feedback reports — present a crisp Markdown summary in the user's language:
1. Compact metrics snapshot (wall time, LLM turns, tool calls, vision reduction %, errors/waste signals).
2. Honest 4-way root-cause breakdown (`plugin` / `video` / `human` / `agent`).
3. Clickable `file://` link to the saved feedback report (`feedback/<video-slug>/<datetime>.md`).
4. **1-line next-step handoff**: Offer to run **`video-skill-evolve`** now to debrief the takeaways, apply any approved `[plugin]` improvements safely (with backup + version bump), or draft an upstream GitHub Issue.
