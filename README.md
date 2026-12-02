# Video Skill — Antigravity Plugin

Process dual-layer **`[SI]` / `[H]` Video Skill** tutorials (YouTube URLs or local course renders) with maximum vision-token efficiency, transcript alignment, and a human-in-the-loop approval gate.

## What's Inside

```text
video-skill/
├── plugin.json                            # Antigravity plugin manifest
├── hooks.json                             # Lifecycle hooks (token guard + approval gate)
├── assets/logo.svg                        # Plugin icon
├── rules/AGENTS.md                        # Always-on Video Skill guardrails
├── agents/video-skill-extractor.md        # Isolated vision subagent for long videos
├── scripts/
│   ├── process_video_skill.py             # PEP 723 OpenCV + yt-dlp keyframe extractor
│   ├── clean_transcript.py                # VTT/SRT/JSON3/HyperFrames narration.json cleaner
│   └── hooks_guard.py                     # Stdlib-only Antigravity hook runner
└── skills/video-skill/
    ├── SKILL.md                           # Progressive-disclosure workflow runbook
    ├── references/
    │   ├── format-spec.md                 # [SI]/[H]/[H+SI] visual contract & manifest schema
    │   ├── plan-template.md               # Auditable tmp/video-skill/plan.md template
    │   └── troubleshooting.md             # yt-dlp, thresholds, Windows/Bash notes
    └── examples/
        └── sample-plan.md                 # Concrete worked plan.md example
```

## Key Improvements Over Naive Brightness Filtering

1. **Dual-signal `[SI]` / `[H]` / `[H+SI]` detection**: Detects the signature top-right `#8B3DFF` purple `[SI]` badge paired with the `#06090D` dark matte canvas — eliminating false positives on dark cinematic `[H]` hooks (e.g., noir intros, space/portal scenes, manga beats), while automatically falling back to brightness thresholding for third-party videos without badges.
2. **Content-ROI foreground-IoU deduplication**: Masks out the top badge and bottom subtitle bar and compares binary foreground text masks (`1 - IoU`). Card focus opacity shifts (`0.62 ↔ 1.0`) and subtitle updates no longer generate duplicate PNGs.
3. **Settled best-frame picking**: Clusters each slide into `[start_sec .. end_sec]` and saves the single sharpest, peak-contrast frame per slide (~95–98% vision-token reduction).
4. **Per-frame aligned transcripts**: Cleans YouTube rolling VTT captions, SRT, JSON3, and HyperFrames `narration.json` and embeds exact `transcript_excerpt` lines per keyframe in `tmp/video-skill/manifest.json`.
5. **Local MP4 + Author QA mode (`--audit-only`)**: Works on both remote URLs and local HyperFrames renders so course creators can test SI-agent parsability before publishing.
6. **Zero-overhead lifecycle hooks**:
   - Denies accidental `read_file` calls on raw downloaded video files (`tmp/video-skill/video.*`).
   - Enforces the `tmp/video-skill/plan.md` approval gate before modifying project files.
   - Prevents stopping prematurely between frame extraction and `plan.md` drafting.

## Installation

### Option A — Global User Installation (Recommended)

Clone directly into your Antigravity plugins directory:

```bash
git clone https://github.com/Gordey007/video-skill.git ~/.gemini/config/plugins/video-skill
```

On Windows PowerShell:

```powershell
git clone https://github.com/Gordey007/video-skill.git "$env:USERPROFILE\.gemini\config\plugins\video-skill"
```

The plugin loads automatically on the next turn.

### Option B — Local Workspace

Place `video-skill/` inside your workspace and register it in `.agents/plugins.json`:

```json
{
  "entries": [
    {
      "path": ".",
      "include_only": ["video-skill"]
    }
  ]
}
```

## Quick Usage

- **Token-saving build (`-si`, default)**:
  > Process this Video Skill in `-si` mode: `https://www.youtube.com/watch?v=...`
- **Full analysis (`-si+h`, code + architecture theory)**:
  > Run Video Skill `-si+h` on `https://www.youtube.com/watch?v=...`
- **Course author QA on a local MP4 render**:
  ```bash
  uv run --script video-skill/scripts/process_video_skill.py path/to/en-16x9.mp4 --mode si --audit-only
  ```
