# Example Output: `tmp/video-skill/plan.md`

Below is a reference example showing the expected depth and formatting of `tmp/video-skill/plan.md` after processing Episode 01 of the LangChain AI Streamer Video Skill in `-si` mode.

---

# Video Skill Implementation Plan — AI Streamer Core (LangChain LCEL)

## 1. Audit Summary
- **Source**: `https://www.youtube.com/watch?v=EToYLda9izI`
- **Mode**: `-si` | **Classifier**: `badge`
- **Transcript**: `available (31 cues)`
- **Frame Audit**:
  - Sampled (1 FPS): `192`
  - Skipped: `135` `[H]`, `0` `[H+SI]`, `1` blank, `52` duplicates
  - Saved in `tmp/video-skill/frames/`: `4` `[SI]`, `0` `[H]`, `0` `[H+SI]` (total: `4`)
  - **Vision Token / Frame Reduction**: `97.9%`

## 2. Extracted Keyframe Map
| Frame | Window | Type | Extracted Artifact / Purpose |
| :--- | :--- | :--- | :--- |
| `si_0040s.png` | `00:38 – 00:41` | `[SI]` | Course disclaimer (informational, no code commands) |
| `si_0065s.png` | `00:56 – 01:08` | `[SI]` | Install `uv`, run `uv init ai-streamer`, `uv add langchain langchain-deepseek python-dotenv` |
| `si_0125s.png` | `01:57 – 02:11` | `[SI]` | Create `.env` (`DEEPSEEK_API_KEY`), append `.env` to `.gitignore`, write `llm.py` (`get_llm`) |
| `si_0153s.png` | `02:12 – 02:33` | `[SI]` | Create `streamer/brain.py` with LCEL pipeline `prompt \| get_llm() \| StrOutputParser()` and test via `uv run python -m streamer.brain` |

## 3. Architecture & Context
- Clean separation between model configuration (`llm.py`) and streamer persona/pipeline logic (`streamer/brain.py`).
- Direct DeepSeek Platform integration via `langchain-deepseek` (`ChatDeepSeek`, default model `"deepseek-flash"`, `max_retries=2`) for low-cost streaming and automatic KV cache.
- Streaming output via LCEL pipe (`prompt | get_llm() | StrOutputParser()`) exposed through `reply_stream(user, text)`.

## 4. Dependencies & Environment
- **Toolchain**: `uv` (already installed — skip reinstall step)
- **Packages**: `langchain`, `langchain-deepseek`, `python-dotenv`
- **Environment Variables**:
  - `DEEPSEEK_API_KEY=sk-your-key-here` in `ai-streamer/.env` (placeholder only; `.env` added to `.gitignore`).

## 5. Files to Create or Modify
- `ai-streamer/.gitignore` — ensure `.env` is ignored.
- `ai-streamer/.env` — placeholder DeepSeek API key.
- `ai-streamer/llm.py` — `load_dotenv()` + `get_llm(model="deepseek-flash", temperature=0.7) -> ChatDeepSeek`.
- `ai-streamer/streamer/brain.py` — Joi system prompt, LCEL chain, `reply_stream()`, and `__main__` streaming smoke test.

## 6. Ordered Execution Steps
1. Initialize project and install dependencies:
   ```bash
   uv init ai-streamer
   cd ai-streamer
   uv add langchain langchain-deepseek python-dotenv
   ```
2. Create `ai-streamer/.env` with `DEEPSEEK_API_KEY=sk-your-key-here` and add `.env` to `ai-streamer/.gitignore`.
3. Create `ai-streamer/llm.py` via `write_file`.
4. Create `ai-streamer/streamer/brain.py` via `write_file`.

## 7. Verification Plan
1. **Offline import & syntax check** (runs immediately without an API key):
   ```bash
   uv run --directory ai-streamer python -c "import llm, streamer.brain; print('LCEL chain loaded:', type(streamer.brain.chain).__name__)"
   ```
2. **Live streaming check** (only after user supplies a real `DEEPSEEK_API_KEY` in `ai-streamer/.env`):
   ```bash
   uv run --directory ai-streamer python -m streamer.brain
   ```
