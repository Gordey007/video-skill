# Video Skill Visual & Extraction Specification

Reference for how `scripts/process_video_skill.py` classifies, deduplicates, and selects keyframes from dual-layer Video Skill tutorials.

## 1. Visual Layer Contract

| Audience | Badge (top-right) | Canvas / Palette | Purpose |
| :--- | :--- | :--- | :--- |
| **`[SI]`** | Purple border & purple text (`#8B3DFF`, dark translucent pill) | Pure dark matte `#06090D`, cards `#0B1016`, green commands `#4ADE80`, white code `#F8FAFC` | Machine-targeted, copy-paste-ready shell commands, configs, and source code displayed from frame 1 (no letter-by-letter typing). |
| **`[H]`** | White/dark neutral pill (`#09090B` on white, translucent dark on cinematics), **no `#8B3DFF` purple** | Pure white `#FFFFFF` motion graphics, plus cinematic hooks/story beats (which may be visually dark!) | Human intuition, architecture diagrams, mental models, narrative hooks. |
| **`[H+SI]`** | Purple-bordered pill with white text (`#F8FAFC`) | Brushed anodized titanium (`#454B56 → #22262E`) | Shared disclaimers and Video Skill format explainers. |

### Safe Layout Zones (16:9 & scaled resolutions)

- **Top badge ROI**: `y ∈ [1.2%, 9.5%]`, `x ∈ [84.0%, 99.5%]`
- **Content ROI** (used for deduplication): `y ∈ [8.5%, 85.5%]`, `x ∈ [6.0%, 94.0%]`
- **Bottom subtitle bar** (excluded from content diff): `y ∈ [85.5%, 100%]`

Excluding the top badge and bottom subtitle bar prevents narration subtitle changes from triggering duplicate keyframe saves when the code block on screen has not changed.

## 2. Dual-Signal Classifier (`--classifier auto|badge|brightness`)

Naive brightness-only filtering (`mean_gray <= 100`) misclassifies dark cinematic `[H]` scenes (e.g., dark intro hooks or noir/manga scenes with `mean_gray = 4..95`) as `[SI]`.

`process_video_skill.py` uses a two-pass strategy:

1. **Auto-calibration (`--classifier auto`, default)**:
   - Scans all 1 FPS samples and checks whether any frame exhibits the signature `#8B3DFF` purple badge in the top-right badge ROI (`HSV H ∈ [118, 152], S ≥ 65, V ≥ 65`, covering `≥ 1.2%` of the ROI).
   - If detected (`classifier_used: "badge"`):
     - `mean_brightness < 3.5` → `blank` (skipped)
     - Compact purple `[SI]` badge (`aspect w/h < 2.65`) + either dark matte canvas (`mean_brightness ≤ 48` and `dark_ratio(gray ≤ 32) ≥ 0.72`) OR visual `[SI]` screenshot+recipe slide (`border_dark_ratio ≥ 0.85`, `badge_white_ratio < 0.02`, and `mean_brightness ≤ 155`) → **`si`**
     - Wide purple `[H+SI]` badge (`aspect w/h ≥ 2.65`) OR bright/titanium canvas with white badge text → **`h+si`**
     - No purple badge → **`h`** (even when the frame itself is dark!)
   - If **zero** frames in the entire video have a purple badge (`classifier_used: "brightness_fallback"`):
     - Falls back to `mean_brightness ≤ --dark-threshold` (default `90.0`) so third-party Video Skills without purple badges still work seamlessly.

## 3. Content Deduplication & Settled-Frame Selection

### Why Foreground-Text Jaccard Diff (`1 - IoU`) for `[SI]`?

`[SI]` scenes display all code cards from frame 1 and guide human eyes by shifting card opacity (`0.62 ↔ 1.0`) and left-border accent (`#4ADE80`) as narration progresses.

- Raw grayscale `absdiff` spikes to `5–6` on opacity focus shifts (false duplicates) while diluting a 1-line code edit across 95% empty dark background.
- Thresholding the full-resolution content ROI (`gray > 55`, above card borders at `~35` and well below dimmed `opacity: 0.62` text at `~155`) before area-pooling and 2×2 dilation produces a clean text-only binary mask.
- Computing `jaccard_diff = xor(mask_a, mask_b) / union(mask_a, mask_b)`:
  - Opacity focus shift on identical code → `0.007 – 0.015` (**deduplicated!**)
  - 1-line edit or new code slide → `0.10 – 0.95` (**kept!**)
  - Tunable via `--si-diff` (default `0.08`).
- **Multi-step Visual `[SI]` Carousels (Right-Pane Recipe Dedupe + Lazy `step_previews`)**:
  - When a visual `[SI]` setup slide cycles through step-by-step screenshots on the left (`x ∈ [0%, 50%]`, `left_media_ratio > 14 ≥ 0.18`) while keeping the title strip and right-side `AGENT REPLAY` (`si-replay/v1`) YAML static (`right_jaccard_diff < --si-diff`), `process_video_skill.py` collapses the entire multi-step sequence into **1** primary `frames/si_XXXXs.png` (1× vision tokens) and saves each distinct settled left screenshot (`left_mask_jaccard ≥ 0.025` and `mean_diff ≥ 2.5` or `changed_px ≥ 0.0045`) as a lazy JPEG (`previews/si_XXXXs_stepNN.jpg`, listed under `step_previews[]` — **0 vision tokens** unless opened on demand if replay fails).

### Best-Frame Selection Inside Each Segment

Contiguous identical samples are grouped into a segment `[start_sec .. end_sec]`:

- **`[SI]` segments**: Pick the frame with the **highest content mean luminance** (avoiding boundary samples when `len >= 3`), automatically capturing the sharpest post-fade-in frame where cards are at peak contrast (e.g., when all blocks reach `opacity: 1.0`).
- **`[H]` / `[H+SI]` segments**: Pick the lowest-motion settled frame biased toward ~70% into the beat (after GSAP entrance animations finish, before exit transitions start).

## 4. `manifest.json` Schema (v3)

```json
{
  "schema_version": 3,
  "source": "https://www.youtube.com/watch?v=... or local path",
  "goal": "build",
  "ui_lang": "ru",
  "video_file": "tmp/video-skill/video.mp4",
  "subtitle_file": "tmp/video-skill/video.en.vtt",
  "transcript_file": "tmp/video-skill/transcript.txt",
  "previews_dir": "tmp/video-skill/previews",
  "map_file": "tmp/video-skill/map.html",
  "environment": {
    "os": "Windows",
    "os_release": "10",
    "python_version": "3.11.9",
    "cwd": "d:/project",
    "has_env_file": false,
    "has_gitignore": false,
    "tools": {
      "uv": true,
      "python": true,
      "git": true,
      "node": true,
      "npm": true,
      "bun": true,
      "docker": false,
      "ffmpeg": true,
      "gh": false,
      "curl": true
    }
  },
  "resolution": "1920x1080",
  "fps": 30.0,
  "duration_sec": 240.5,
  "mode": "si",
  "include_hybrid": false,
  "classifier_used": "badge",
  "sample_interval_sec": 1.0,
  "transcript_status": "available",
  "transcript_cues_count": 71,
  "stats": {
    "sampled_frames_total": 241,
    "skipped_blank_frames": 1,
    "skipped_human_frames": 140,
    "skipped_hybrid_frames": 34,
    "skipped_duplicate_frames": 62,
    "saved_si_frames": 4,
    "saved_h_frames": 0,
    "saved_hsi_frames": 0,
    "saved_total_frames": 4,
    "timeline_segments_total": 9,
    "lazy_preview_files": 7,
    "token_reduction_percent": 98.3
  },
  "frames": [
    {
      "file": "tmp/video-skill/frames/si_0095s.png",
      "filename": "si_0095s.png",
      "type": "si",
      "timestamp_sec": 95,
      "start_sec": 85,
      "end_sec": 98,
      "segment_samples": 14,
      "brightness": 10.63,
      "dark_ratio": 0.977,
      "purple_badge_ratio": 0.0329,
      "transcript_excerpt": ["[00:01:25] Open Bash and install uv..."]
    }
  ],
  "timeline": [
    {
      "id": "seg-05",
      "type": "h",
      "start_sec": 98,
      "end_sec": 146,
      "vision_inspected": false,
      "frame": null,
      "previews": ["tmp/video-skill/previews/h_0115s.jpg", "tmp/video-skill/previews/h_0136s.jpg"],
      "auto_title": "Building AI apps from scratch means writing messy glue code...",
      "auto_summary": "...",
      "transcript_excerpt": ["[00:01:40] Building AI apps from scratch..."]
    }
  ]
}
```
