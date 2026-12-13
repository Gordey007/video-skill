# Adaptive Teaching, Co-Building & Opt-In HTML Visualizations

Load this reference when the user wants explanations, guided co-building (`--goal guide`), an architecture review (`--goal explain`), or opts into an interactive HTML visualization.

## 1. User-Aware Personalization (Passive & Respectful)

Before explaining concepts or writing prerequisite guides, check context that is **already available** in the session (host user memory, workspace `AGENTS.md`/`GEMINI.md`/`CLAUDE.md`, recent conversation turns, detected OS/tools in `manifest.json -> environment`):

| Signal / Profile | How to Adapt Explanations & Tone |
| :--- | :--- |
| **Beginner / Learning the stack** | Explain *why* each file and boundary exists (e.g., why `config.py` separates secrets from `brain.py`), define acronyms once (`LCEL`, `KV cache`, `Pydantic`), give click-by-click prep steps, use concrete analogies. |
| **Intermediate builder** | Focus on dataflow, module interfaces, common pitfalls, and how upcoming extensions (e.g., swapping `ConsoleAdapter` for Twitch/YouTube) plug in cleanly. |
| **Experienced / Senior engineer** | Stay terse and high-signal: skip Python/Git/env basics, highlight architectural trade-offs, coupling boundaries, runtime gotchas, and latency/cost implications. |
| **Language & Style** | Match the user's language (e.g., Russian, English, Chinese) and preferred verbosity. Keep technical identifiers (`ChatDeepSeek`, `LCEL`, `uv`) exact. |
| **No profile available** | Default to clear, practical, zero-fluff explanations; adjust naturally after the user's first follow-up question. Never block progress with a long personality survey. |

---

## 2. Guided Co-Build (`guide`) vs. Explain (`explain`) Modes

### Guided Co-Build (`--goal guide`)
Use when the user wants to **understand while building** rather than have the agent dump 10 files at once:
1. Run Phase 1–3 normally (extract `[SI]`, list Human Prerequisites, draft living `plan.md`, get approval).
2. Break implementation into **2–4 small milestones** (e.g., Milestone 1: environment + `config.py`/`models.py`; Milestone 2: `brain.py` LCEL chain; Milestone 3: adapter + `main.py` + test).
3. For each milestone: briefly explain *what* it solves and *how* data flows through it → implement (or let the user write/edit it if they prefer) → run a quick check → update `plan.md` checkboxes & Execution Log → ask if they want to tweak anything or move to the next milestone.

### Explain / Architecture Review (`--goal explain`)
Use when the user wants to **understand the video without modifying their repo**:
1. Run `process_video_skill.py` with `--goal explain` (no `state.json` write lock).
   - Start with `-si` if the user only asked for a quick code/stack breakdown, or `-si+h` if they explicitly asked for full theory + visuals.
   - If you ran `-si` and notice complex conceptual gaps explained in skipped `[H]` frames, **offer `-si+h` with a token-cost warning** rather than running it automatically.
2. Summarize: core architecture, module responsibility map, dataflow, key trade-offs, and what prerequisites would be needed if they decide to build it later.

---

## 3. Two Visual Tiers & Token-Cost Transparency

Separate **deterministic navigation maps** from **bespoke LLM-authored concept visuals**:

1. **Tier 1 — Interactive Video Map & Live Plan Graph (`render_map.py`)**:
   - Standalone `tmp/video-skill/map.html`: **0 LLM tokens** (script-generated automatically and kept in sync by `PostToolUse`).
   - Antigravity inline `<agent-embed>`: compact Apple-glass widget generated via `render_map.py --inline-out` (~900–1,300 output tokens), shown at Phase 3 & `explain` when `>= 3` timeline chapters exist (see [interactive-map.md](./interactive-map.md)).
2. **Tier 2 — Bespoke Concept Simulator (`tmp/video-skill/visual.html`) or Full `-si+h` Re-Scan (Strict Opt-In)**:
   - **Always warn first and wait for opt-in** before re-running `-si+h` across all skipped `[H]` frames or authoring a custom interactive HTML algorithm/dataflow simulator (`tmp/video-skill/visual.html`).
   - For a single skipped `[H]` chapter, prefer the cheap path first: delegate to `video-skill-tutor` (`model: flash`) to discuss by transcript (**0 vision tokens**), or inspect **just 1** lazy `previews/h_*.jpg` frame on demand!

### Good Opt-In Offer Pattern
> *"You can already click any `[H]` chapter on the Video Map to discuss it by transcript (0 vision tokens) or inspect just 1 preview frame. If you want a custom interactive HTML simulator of the LCEL streaming pipeline (`visual.html`) or a full `-si+h` scan, note that it spends extra tokens — just say the word."*

---

## 4. Interactive HTML Visualization Spec (`tmp/video-skill/visual.html`)

Generate an interactive HTML visualization **ONLY when**:
1. The user explicitly asked for one or accepted your opt-in offer, **AND**
2. The topic genuinely benefits from interactivity (dataflow pipelines like `prompt | llm | parser`, adapter architectures, RAG/memory/agent loops, state machines, streaming token flow, before/after comparisons). For trivial single-command setups, stick to plain text or a short Mermaid diagram instead.

### Engineering & Craft Rules for `tmp/video-skill/visual.html`
- **100% self-contained single file**: Inline CSS and vanilla JS; **zero external CDN links** (no Tailwind/React/GSAP CDN imports) so it opens instantaneously offline in any browser via `file://`.
- **Clean, readable design**: High contrast, crisp system/monospace typography, generous spacing, responsive layout, clean light/dark palette (or automatic `prefers-color-scheme` with a toggle).
- **Real interactivity, zero filler**:
  - Interactive step-through or clickable architecture nodes that highlight the exact corresponding file/code snippet from the Video Skill.
  - Simulated dataflow animation (e.g., clicking *"Send message"* traces a `ChatMessage` through `ConsoleAdapter -> StreamerBrain -> prompt | llm | parser -> streamed chunks`).
  - No fake telemetry, decorative HUD clutter, or walls of prose.
- **Host UI integration**: If the host agent supports inline interactive HTML rendering (generative UI widgets), render it inline when appropriate; otherwise write `tmp/video-skill/visual.html` and give the user a clickable `file://` link to open in their browser.
