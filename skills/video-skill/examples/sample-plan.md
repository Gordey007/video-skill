# Example Output: Living `tmp/video-skill/plan.md`

Reference example showing how `tmp/video-skill/plan.md` looks after primary analysis, human prep, a mid-run HITL check/amendment, and final verification on Episode 01 of the LangChain AI Streamer Video Skill (`-si` mode).

---

# Video Skill Living Plan — AI Streamer Core (Joi)

> **Goal**: `build` | **Status**: `completed`

## 1. Audit Summary & Environment Preflight
- **Source**: `https://www.youtube.com/watch?v=EToYLda9izI`
- **Mode**: `-si` | **Classifier**: `badge`
- **Transcript**: `available (71 cues)`
- **Environment Preflight**:
  - OS: `Windows` | Python `3.11.9`
  - Already detected: `uv`, `python`, `git`, `node`, `bun`, `curl` *(skipping Bash `curl ... | sh` uv reinstall)*
  - Missing (not needed for this episode): `docker`
- **Frame Audit**:
  - Sampled (1 FPS): `241`
  - Skipped: `140` `[H]`, `34` `[H+SI]`, `1` blank, `62` duplicates
  - Saved in `tmp/video-skill/frames/`: `4` `[SI]`, `0` `[H]`, `0` `[H+SI]` (total: `4`)
  - **Vision Token / Frame Reduction**: `98.3%`

## 2. Human Prerequisites (Action Required from You)

| # | Prerequisite | Why Needed | Status | Offline / Placeholder Fallback |
| :--- | :--- | :--- | :--- | :--- |
| H1 | Create a DeepSeek Platform account at `platform.deepseek.com`, generate an API key, and put `DEEPSEEK_API_KEY=...` in `ai-streamer/.env` | Required only for live streaming replies from `deepseek-flash` | `[ ]` Skipped for now *(user chose offline mode)* | Write placeholder `DEEPSEEK_API_KEY=sk-your-key-here` in `.env` and verify the full LCEL chain with a mocked chat model |

## 3. Extracted Keyframe Map
| Frame | Window | Type | Extracted Artifact / Purpose |
| :--- | :--- | :--- | :--- |
| `si_0096s.png` | `01:25 – 01:38` | `[SI]` | `uv init ai-streamer`, `uv add langchain langchain-deepseek python-dotenv` |
| `si_0159s.png` | `02:27 – 02:45` | `[SI]` | `.env`, `.gitignore`, `streamer/config.py`, `streamer/models.py` |
| `si_0170s.png` | `02:46 – 02:56` | `[SI]` | `streamer/brain.py` (`SYSTEM_PROMPT`, `StreamerBrain`, LCEL streaming) |
| `si_0183s.png` | `02:57 – 03:18` | `[SI]` | `streamer/adapters/console.py` (`ConsoleAdapter`), `main.py`, `uv run python main.py` |

## 4. Architecture & Context
- Clean modular core under `ai-streamer/`: `config.py` (env + `ChatDeepSeek`), `models.py` (Pydantic `ChatMessage`), `brain.py` (`prompt | get_llm() | StrOutputParser()`), `adapters/console.py`, and thin `main.py` entry point.
- Designed so future Twitch/YouTube adapters replace `ConsoleAdapter` without modifying `StreamerBrain`.
- **Visual-vs-Transcript resolutions**: trusted `[SI]` frames over ASR (`langchain-deepseek`, `python-dotenv`, `deepseek-flash`, `StrOutputParser`).

## 5. Living Execution Plan
- [x] **Step 1 — Initialize project & dependencies**: `uv init ai-streamer` and `uv add langchain langchain-deepseek python-dotenv`.
- [x] **Step 2 — Secrets & Git hygiene**: Write placeholder `ai-streamer/.env` and ensure `.env` is listed in `ai-streamer/.gitignore`.
- [x] **Step 3 — Create source modules**: Write `streamer/__init__.py`, `streamer/adapters/__init__.py`, `streamer/config.py`, `streamer/models.py`, `streamer/brain.py`, `streamer/adapters/console.py`, and `main.py`.
- [x] **Step 4 — Offline verification**: Run `py_compile`, module import checks, `ChatMessage` validation, and `StreamerBrain.reply_stream()` + `main.run()` test via `GenericFakeChatModel`.

## 6. Verification Plan
1. Offline syntax, imports, and mocked LCEL streaming check (no API key needed).
2. Live `uv run python main.py` check once real `DEEPSEEK_API_KEY` is added to `ai-streamer/.env`.

## 7. Plan Amendments
- **2026-12-13 (Minor)**: Skipped Bash `curl` install for `uv` because preflight detected `uv` on PATH; wrote files via native file-write tool instead of Bash heredocs on Windows PowerShell.
- **2026-12-13 (User Choice)**: User opted to skip H1 (`DEEPSEEK_API_KEY`) for now and run offline verification using `GenericFakeChatModel`.

## 8. Execution Log
- `02:01` — Extracted 4 `[SI]` keyframes (98.3% reduction); drafted living plan & H1 prerequisite; paused at Phase 3 gate.
- `02:02` — User approved plan in offline/placeholder mode; transitioned state to `executing`.
- `02:03` — Completed Step 1 (`uv init` + `uv add`, 46 packages installed) and Steps 2–3 (all 7 `.py` files, `.env` placeholder, `.gitignore` updated).
- `02:04` — Completed Step 4: `py_compile` passed, `ChatMessage` + `ConsoleAdapter` + `StreamerBrain` streaming test passed (`['Sharp', ' ', 'and', ' ', 'witty', ' ', 'reply.']`); marked state `completed`.
