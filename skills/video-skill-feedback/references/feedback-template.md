# Video Skill Feedback Rubric & Status Contract

Use this reference when refining Section 3–5 of a generated feedback report in `<plugin_root>/feedback/<video-slug>/<YYYY-MM-DD_HH-MM-SS>.md`.

## 1. Fair 4-Way Root-Cause Attribution

Attribute every noticeable stall, error, or wasted token to its **true** owner (one incident may involve more than one owner; cite concrete step numbers or file evidence):

| Owner | When to Attribute Here | Concrete Examples |
| :--- | :--- | :--- |
| **`plugin`** | A bundled script, `SKILL.md` instruction, hook, map renderer, or subagent prompt caused or failed to prevent the issue. | `process_video_skill.py` missed valid `[SI]` frames; `SKILL.md` had an ambiguous CLI command; `hooks_guard.py` triggered a false-positive block; `render_map.py` misparsed a valid `plan.md`. |
| **`video`** | The source tutorial video itself has formatting, content, or audio defects that impair agent or human comprehension. | Missing/cropped `#8B3DFF` `[SI]` badge (forcing `brightness_fallback`); clipped code lines or low-contrast font; missing subtitles/narration; typo or missing import in the recorded snippet. |
| **`human`** | Human-side setup, prerequisites, instructions, or turnaround slowed or blocked the run. | Missing API key / account / local service that was listed in Phase 2 Human Prep; ambiguous goal or changing requirements mid-run; environment-specific permissions or firewall block. |
| **`agent`** | The executing agent ignored an already-documented rule, misread `plan.md`, or made avoidable tool/shell mistakes. | Read `hooks_guard.py`, `state.json`, or full `transcript.txt` despite `SKILL.md` forbidding it; inspected `frames/*.png` across 4 sequential turns instead of 1 parallel batch; used Bash syntax (`&&`, heredoc) in Windows PowerShell 5.1. |

> **Honesty Rule**: Never blame the user for an unclear `SKILL.md`, and never blame the plugin when the agent simply ignored an explicit rule.

## 2. Granular Per-Item Status Contract

Every item in Section 4 **must** follow this exact single-line format so `feedback_engine.py list` and `feedback_engine.py mark` parse and update it deterministically:

```markdown
- [ ] `FB-01` [plugin] `open`: <concise observation & concrete fix target>
```

| Owner | Checkbox & Status Progression | Semantics |
| :--- | :--- | :--- |
| **`[plugin]`** | `[ ] open` -> `[~] explained` -> `[x] fixed` (or `[x] reported`, `[-] deferred`, `[-] rejected`) | **Critical**: Explaining a plugin flaw to the user only moves it to `[~] explained` (overall file status becomes `triaged`, **not** `resolved`). It becomes `[x] fixed` **only** after backup + edit + verification pass + version bump, or `[x] reported` if explicitly handed off to an upstream GitHub Issue/PR with URL. |
| **`[video]`** | `[ ] open` -> `[x] explained` (or `[-] deferred`, `[-] rejected`) | Explaining the video defect and concrete recording fix closes the item as `[x]`. |
| **`[human]`** | `[ ] open` -> `[x] explained` (or `[-] deferred`, `[-] rejected`) | Sharing calm, tailored practical advice closes the item as `[x]`. |
| **`[agent]`** | `[ ] open` -> `[x] explained` (or `[-] deferred`, `[-] rejected`) | Candidly acknowledging the agent mistake and noting the prevention takeaway closes the item as `[x]`. |

Document frontmatter `status:` is automatically recomputed by `feedback_engine.py mark`:
- `open`: at least one `[ ]` item remains.
- `triaged`: zero `[ ]` items remain, but at least one `[~]` `[plugin]` item still needs real implementation or upstream reporting.
- `resolved`: all items are `[x]` or `[-]`.

## 3. Session Trace Sources by Host

- **Antigravity (Flagship)**:
  - Primary trace: `<appDataDir>/brain/<conversation-id>/.system_generated/logs/transcript.jsonl` (auto-stamped into `tmp/video-skill/state.json` by `hooks_guard.py`).
  - Read-only verification probe: `<appDataDir>/conversations/<conversation-id>.db` (`sqlite3` URI `?mode=ro` reading step/error/subtrajectory row counts — never opens write locks and never decodes private binary blobs unnecessarily).
  - Subagent rollup: Automatically summarizes direct child conversations referenced via `conversationId`.
- **Claude Code, Kimi Code, Cursor, Codex & Other Agents**:
  - Falls back cleanly to workspace artifacts (`tmp/video-skill/manifest.json`, `state.json`, `plan.md`). Token/tool counts display as `n/a` unless an explicit `--transcript` file is supplied.
