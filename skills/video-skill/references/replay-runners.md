# Deterministic Web & Desktop Replay Runners (`AGENT REPLAY` on Visual `[SI]` Slides)

Load this reference whenever an extracted `frames/si_*.png` visual slide includes an **`AGENT REPLAY`** block (`mode: web` or `mode: desktop` with pre-recorded selectors, UIA IDs, OCR labels, or config patches).

## Core Principle: Teacher -> Student Replay (Zero Reasoning Waste)

The tutorial author already explored the website/app and encoded the exact deterministic recipe onto the `[SI]` slide. Do **not** spend 10+ vision/click iterations rediscovering selectors from scratch:

1. Transcribe the `AGENT REPLAY` block from `frames/si_*.png` into `tmp/video-skill/recipes/<slug>.yaml`.
2. In **`--goal explain`** (or `--audit-only`): never run replay scripts; summarize the steps and show the recipe as reference.
3. In **`--goal build`** or **`--goal guide`**: wait for the **Phase 3 Approval Gate** first (confirm with the user before opening a browser or automating a desktop app!), then execute the recipe in **1 CLI call** via the bundled PEP-723 runners (or delegate to the viewer's already-configured `@playwright/mcp` / `Windows-MCP` if preferred).
4. **Fast HITL & Lazy Step-Preview Fallback**:
   - Multi-step visual `[SI]` setup slides cycle through step-by-step screenshots on the left while keeping the right `AGENT REPLAY` YAML static. `process_video_skill.py` collapses the entire slide into **1** primary `frames/si_XXXXs.png` (1× vision tokens) and saves each distinct left-side screenshot as a lazy JPEG (`tmp/video-skill/previews/si_XXXXs_step01.jpg`, ..., listed under `step_previews[]` in `manifest.json`).
   - **Run the recipe first** without opening `step_previews[]`. Only if a runner returns `selector_mismatch` or `control_not_found` (e.g. UI changed), lazily inspect the specific step's `previews/si_XXXXs_stepNN.jpg` to orient quickly or show the user what screen to look for.
   - Whenever a runner returns `"status": "hitl"` (CAPTCHA, login, 2FA, `Allow` popup, missing variable, or UI layout changed), **never retry blindly or loop for minutes** — run `hooks_guard.py pause`, show the user the crisp numbered Human Action Request (plus the saved screenshot/grid if helpful), wait for *"done / готово"*, and resume via `--start-step <resume_step>`.

---

## 1. Web Replay (`scripts/web_replay.py` — Patchright over System Chrome)

Uses `patchright` (Playwright drop-in without detectable CDP flags) over the user's installed Chrome/Edge (`headless=False`, persistent profile `tmp/video-skill/browser-profile` so cookies/login survive HITL resume!) with built-in CAPTCHA & auth wall detection:

```bash
# Dry-run validate YAML:
uv run --script "<SKILL_DIR>/scripts/web_replay.py" tmp/video-skill/recipes/twitch-app.yaml --dry-run

# Execute (stops cleanly on CAPTCHA, login, 2FA, or planned hitl):
uv run --script "<SKILL_DIR>/scripts/web_replay.py" tmp/video-skill/recipes/twitch-app.yaml --var APP_NAME=ai_streamer

# Resume from step N after human completes login/2FA/CAPTCHA:
uv run --script "<SKILL_DIR>/scripts/web_replay.py" tmp/video-skill/recipes/twitch-app.yaml --start-step 4
```

- **Never bypass CAPTCHAs or logins**: `web_replay.py` automatically detects Cloudflare Turnstile, reCAPTCHA, hCaptcha, Arkose, and unexpected password walls, saves `tmp/video-skill/replay-hitl.png`, and exits cleanly with `status: "hitl"`.
- If the viewer already has **`@playwright/mcp`** (`npx @playwright/mcp@latest`) configured in their agent, you may alternatively replay the exact `selector` / `fallback` steps from the YAML through Playwright MCP — keeping the same HITL boundary.

---

## 2. Desktop Replay (`scripts/desktop_replay.py` — Config -> UIA -> WinRT OCR -> HITL)

Zero heavy ML downloads (no 1.5 GB PyTorch/YOLO). Resolves steps in deterministic priority order:

1. **Tier 0 (`config_json`)**: Idempotent JSON config patch with automatic timestamped `.bak` backup (0 GUI clicks, cross-OS, e.g., `%APPDATA%\obs-studio\plugin_config\obs-websocket\config.json`).
2. **Tier 1 (Windows UIA)**: Uses built-in `.NET UIAutomationClient` (`uia_id` -> language-independent -> `uia_role` + localized `name[]` -> `menu_index`). Scans active same-PID modal dialogs and popup menus first.
3. **Tier 2 (Unity / DirectX — WinRT OCR + Maximize + `rel_xy`)**: Maximizes window, searches built-in offline `Windows.Media.Ocr` (`ocr: ["Start API", "Запустить API"]`), falls back to `rel_xy` when `uses_vision: true`.
4. **Tier 3 (Fast HITL + A1..H6 Grid)**: On any `hitl` step, non-Windows GUI step, missing app, or failed `expect_ocr`, saves an annotated coordinate-grid PNG (`tmp/video-skill/desktop-hitl-grid.png`) and returns `status: "hitl"` immediately.

```bash
# Dry-run validate YAML:
uv run --script "<SKILL_DIR>/scripts/desktop_replay.py" tmp/video-skill/recipes/obs-ws.yaml --dry-run

# Execute desktop recipe:
uv run --script "<SKILL_DIR>/scripts/desktop_replay.py" tmp/video-skill/recipes/obs-ws.yaml

# Resume after human finishes a step:
uv run --script "<SKILL_DIR>/scripts/desktop_replay.py" tmp/video-skill/recipes/obs-ws.yaml --start-step 4
```

- **Security guarantees**: Hard-blocks terminals (`cmd`, `powershell`, `pwsh`, `WindowsTerminal`), UAC, `regedit`, `Win`/`Meta` hotkeys, and `Ctrl+Alt+Del`. Physical **`Escape`** immediately aborts replay.
- If the viewer already has **`CursorTouch/Windows-MCP`** (`uvx windows-mcp`) installed, the same `uia_id` / `name` / `ocr` targets from the YAML work directly as hints there too.

---

## 3. Compact `si-recipe/v1` YAML Schema

```yaml
schema: "si-replay/v1"
mode: "web" # or "desktop"
slug: "obs-websocket-setup"
app: "obs64.exe" # desktop mode (or url: "https://..." in web mode)
steps:
  - action: "focus" # focus | click | fill | select | press | verify | config_json | hitl
    app: "obs64.exe"
    maximize: true
  - action: "click"
    uia_role: "MenuItem"
    name: ["Tools", "Инструменты"]
    menu_index: 6
  - action: "verify"
    uia_id: "OBSApp.SettingsDialog.serverSettingsGroupBox.serverPortSpinBox"
  - action: "hitl"
    reason: "Click Show Connect Info and copy OBS_PASSWORD into .env"
```
