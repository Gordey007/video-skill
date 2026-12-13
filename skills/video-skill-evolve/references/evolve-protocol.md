# Plugin Self-Evolution Safety & Upstream Protocol

Follow these strict engineering guardrails whenever running `video-skill-evolve`.

## 1. Anti-Bloat & Evidence Discipline

- **Evidence required**: Every plugin edit must trace directly to an observed error, waste signal, or repeated friction item (`FB-XX`) in a real feedback report. Never add speculative rules "just in case".
- **Keep `SKILL.md` lean**: Prefer fixing deterministic code (`scripts/*.py`, `hooks_guard.py`, `render_map.py`) over adding paragraphs of prompt prose. Put nuanced edge cases in `references/`, not top-level `SKILL.md`.
- **Single-responsibility edits**: Touch the smallest set of files needed to eliminate the root cause.

## 2. Mandatory Backup -> Edit -> Verify -> Bump -> Rollback Loop

1. **Backup (`feedback_engine.py backup`)**: Creates a full timestamped snapshot under `<plugin_root>/.backups/v<ver>_<YYYYMMDD_HHMMSS>/` (gitignored; excludes `.git`, `.backups`, `feedback`, `__pycache__`, `.venv`, `tmp`).
2. **UTF-8 No-BOM Rule**: Always write `plugin.json` and `hooks.json` as strict UTF-8 without BOM (never PowerShell `Set-Content -Encoding UTF8` in PS 5.1).
3. **Verify (`feedback_engine.py verify`)**: Checks strict JSON & 0 BOMs, `plugin.json` key allowlist & `suggestedPrompts <= 3`, `py_compile` across all Python scripts, YAML frontmatter on all `skills/*/SKILL.md` and `agents/*.md`, and all relative Markdown links.
4. **Immediate Rollback on Failure (`feedback_engine.py rollback <backup_name>`)**: Restores the plugin cleanly if `verify` or targeted tests fail. Never leave a half-broken plugin on disk.
5. **Version Bump (`feedback_engine.py bump patch|minor`)**: Only bump **after** verification succeeds, so the new version string uniquely identifies a verified state.

## 3. Truthful Status & Append-Only Audit Log

- Never mark a `[plugin]` item `[x] fixed` unless backup, edit, `verify`, and version bump all succeeded — include `vX.Y.Z`, backup name, and test proof in `--note`.
- Never downgrade a `[plugin]` item to `[x]` merely because it was explained in chat; use `explained` so `feedback_engine.py` keeps it as `[~] explained` (`triaged`).
- Never erase historical observations or past log entries in Section 6 (`Processing & Evolution Log`); all updates are append-only with real OS timestamps.

## 4. Upstream GitHub Issue / PR Consent & Redaction

- **Consent is mandatory**: Never run `gh issue create`, `gh pr create`, or `git push` automatically. Always inform the user, offer to generate the draft, and let them decide.
- **Sanitization check**: `feedback_engine.py issue-draft` automatically strips Windows/POSIX local home paths and common API token patterns (`sk-...`, `ghp_...`, `AIza...`). Still eyeball the printed draft before sharing externally to confirm zero private URLs, project names, or tokens leaked.
- **Dual-copy awareness**: Remember that Antigravity users may have a global installed copy at `~/.gemini/config/plugins/video-skill` (or `%USERPROFILE%\.gemini\config\plugins\video-skill`) separate from a cloned git checkout. Remind the user if only one copy was updated.
