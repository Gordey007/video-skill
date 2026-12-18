#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "yt-dlp[default]>=2025.12.0",
#   "opencv-python-headless>=4.9.0",
#   "numpy>=1.26.0",
# ]
# ///
"""Extract deduplicated [SI] / [H] / [H+SI] keyframes and aligned transcript for Video Skills.

Works on both remote URLs (YouTube, Bilibili, etc. via yt-dlp) and local video files
(.mp4, .mkv, .webm, .mov). Designed for token-efficient AI/SI agent consumption.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from clean_transcript import (  # noqa: E402
    format_timestamp,
    load_transcript,
    pick_best_subtitle,
    render_transcript_text,
    slice_transcript,
)

# Visual signature constants calibrated against the Video Skill format spec
# (pure dark matte #06090D [SI], pure white #FFFFFF [H], titanium [H+SI], purple #8B3DFF badge)
BADGE_Y_RANGE = (0.012, 0.095)
BADGE_X_RANGE = (0.840, 0.995)
CONTENT_Y_RANGE = (0.085, 0.855)  # Exclude top-right audience badge and bottom subtitle bar
CONTENT_X_RANGE = (0.060, 0.940)  # Exclude left/right card border-accent focus bars

PURPLE_HUE_RANGE = (118, 152)  # OpenCV H in [0..179]; #8B3DFF sits around H=132
PURPLE_MIN_SAT = 65
PURPLE_MIN_VAL = 65
PURPLE_BADGE_RATIO_MIN = 0.012  # ~1.2% of badge ROI (>= ~300px at 1080p, ~140px at 720p)
HYBRID_BADGE_ASPECT_MIN = 2.65  # [SI] pill aspect w/h ≈ 2.1; wider [H+SI] pill w/h ≈ 3.0+

SI_MAX_MEAN_BRIGHTNESS = 48.0
SI_MIN_DARK_PIXEL_RATIO = 0.72
SI_DARK_PIXEL_CUTOFF = 32
SI_TEXT_MASK_CUTOFF = 55  # Above card borders (~35), well below dimmed opacity=0.62 text (~155)

# Deduplication thresholds
SI_FG_JACCARD_DIFF_THRESHOLD = 0.08  # Same-slide focus shifts ≈ 0.007–0.015; new slides ≈ 0.85–0.95
H_GRAY_ABS_DIFF_THRESHOLD = 6.5      # Mean absdiff (0..255) on content ROI for [H]/[H+SI]
BRIGHTNESS_FALLBACK_THRESHOLD = 90.0
MIN_NON_BLACK_BRIGHTNESS = 3.5       # Skip pure-black fade/blank frames

URL_RE = re.compile(r"^https?://", re.IGNORECASE)


@dataclass
class SampledMeta:
    frame_idx: int
    timestamp_sec: int
    mean_brightness: float
    dark_ratio: float
    purple_ratio: float
    badge_aspect: float
    badge_white_ratio: float
    border_dark_ratio: float
    content_thumb: Any  # downscaled uint8 grayscale content ROI
    text_mask: Any      # downscaled uint8 binary mask (0 or 1) for [SI] IoU dedupe
    content_mean: float
    frame_type: str = "h"


def _require_cv_deps() -> tuple[Any, Any]:
    try:
        import cv2
        import numpy as np
        return cv2, np
    except ImportError as exc:
        raise RuntimeError(
            "Missing OpenCV/NumPy. Run with `uv run --script <script>` or install: "
            "`pip install \"yt-dlp[default]\" opencv-python-headless numpy`."
        ) from exc


def _detect_js_runtime() -> str | None:
    for rt in ("deno", "node", "quickjs", "bun"):
        if shutil.which(rt):
            return rt
    return None


def probe_environment(workdir: Path) -> dict[str, Any]:
    """Fast stdlib-only preflight snapshot so primary analysis knows what is already installed."""
    probe_tools = ("uv", "python", "git", "node", "npm", "bun", "docker", "ffmpeg", "gh", "curl")
    tools = {name: bool(shutil.which(name)) for name in probe_tools}
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "python_version": platform.python_version(),
        "cwd": workdir.resolve().as_posix(),
        "has_env_file": (workdir / ".env").exists(),
        "has_gitignore": (workdir / ".gitignore").exists(),
        "tools": tools,
    }


def _resolve_cache_dir(explicit: Path | None) -> Path | None:
    if explicit:
        return explicit.expanduser().resolve()
    for env_key in ("VIDEO_SKILL_CACHE_DIR", "PLUGIN_DATA"):
        val = os.environ.get(env_key)
        if val and val.strip():
            base = Path(val).expanduser().resolve()
            return base / "media-cache" if env_key == "PLUGIN_DATA" else base
    return None


def _find_video_files(directory: Path) -> list[Path]:
    return [
        p
        for ext in ("mp4", "mkv", "webm", "mov")
        for p in directory.glob(f"video.{ext}")
    ]


def _find_sub_files(directory: Path) -> list[Path]:
    return [
        p
        for ext in ("vtt", "srt", "json3")
        for p in directory.glob(f"video*.{ext}")
    ]


def download_remote_media(
    url: str,
    out_dir: Path,
    langs: list[str],
    max_height: int,
    skip_download_if_cached: bool,
    cache_dir: Path | None = None,
    cookies_from_browser: str | None = None,
    cookies_file: Path | None = None,
    use_cache: bool = True,
) -> tuple[Path, Path | None]:
    out_dir.mkdir(parents=True, exist_ok=True)
    if cookies_file is not None:
        cookies_file = cookies_file.expanduser().resolve()
        if not cookies_file.exists():
            raise FileNotFoundError(f"Cookies file not found: {cookies_file}")

    cached_videos = _find_video_files(out_dir)
    cached_subs = _find_sub_files(out_dir)

    if skip_download_if_cached and cached_videos:
        return cached_videos[0], pick_best_subtitle(cached_subs, langs)

    # Check persistent cross-workspace URL cache (e.g. $PLUGIN_DATA/media-cache)
    cache_slot: Path | None = None
    if cache_dir is not None:
        key_src = url.strip() if max_height == 1080 else f"{url.strip()}|h={max_height}"
        url_key = hashlib.sha256(key_src.encode("utf-8")).hexdigest()[:16]
        cache_slot = cache_dir / url_key
        if use_cache and cache_slot.exists():
            slot_videos = _find_video_files(cache_slot)
            slot_subs = _find_sub_files(cache_slot)
            cookies_supplied = bool(cookies_from_browser or cookies_file)
            if slot_videos and (slot_subs or not cookies_supplied):
                for old in cached_videos + cached_subs:
                    old.unlink(missing_ok=True)
                copied_video = out_dir / slot_videos[0].name
                shutil.copy2(slot_videos[0], copied_video)
                copied_subs: list[Path] = []
                for sub in slot_subs:
                    dst_sub = out_dir / sub.name
                    shutil.copy2(sub, dst_sub)
                    copied_subs.append(dst_sub)
                return copied_video, pick_best_subtitle(copied_subs, langs)

    # Clear stale downloads before fetching fresh media
    for old in cached_videos + cached_subs:
        old.unlink(missing_ok=True)

    # Narrow subtitle selection to original-language auto-sub + primary manual lang
    # (wide globs like "en.*,ru.*,zh.*" request 6-10 tracks and trigger YouTube HTTP 429).
    primary_lang = langs[0] if langs else "en"
    sub_langs = f".*-orig,{primary_lang}"
    video_template = str(out_dir / "video.%(ext)s")
    # Prefer H.264 (avc1) over AV1 (av01): ~5x faster CPU OpenCV decoding at identical 1080p clarity.
    fmt = (
        f"bestvideo[height<={max_height}][vcodec^=avc1][ext=mp4]/"
        f"bestvideo[height<={max_height}][ext=mp4]/"
        f"bestvideo[height<={max_height}]/"
        f"best[height<={max_height}]"
    )

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "--ignore-errors",
        "--concurrent-fragments",
        "4",
        "--retries",
        "2",
        "--extractor-retries",
        "1",
        "-f",
        fmt,
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs",
        sub_langs,
        "--sub-format",
        "vtt/srt/json3/best",
        "-o",
        video_template,
    ]
    js_rt = _detect_js_runtime()
    if js_rt:
        cmd.extend(["--js-runtimes", js_rt])
    if cookies_from_browser:
        cmd.extend(["--cookies-from-browser", cookies_from_browser])
    elif cookies_file is not None:
        cmd.extend(["--cookies", str(cookies_file)])
    cmd.append(url)

    result = subprocess.run(cmd, capture_output=True, text=True)

    video_files = _find_video_files(out_dir)
    if not video_files:
        err_tail = (result.stderr or result.stdout or "").strip()[-1000:]
        hints: list[str] = []
        low = err_tail.lower()
        if "sign in to confirm" in low or "not a bot" in low or "http error 403" in low:
            hints.append(
                "YouTube blocked anonymous download (bot-check / 403). Recovery options:\n"
                "  1. Refresh yt-dlp: rerun with `uv run --refresh --script ...`\n"
                "  2. Check video visibility (Public/Unlisted) and try without VPN/proxy if active\n"
                "  3. With explicit user approval, authenticate using your own browser session:\n"
                "     --cookies-from-browser firefox   (or edge / chrome / brave / safari)\n"
                "     or pass exported Netscape cookies: --cookies path/to/cookies.txt\n"
                "  4. Or download the MP4 locally and pass the local file path instead of the URL."
            )
        if "cookie database" in low or "dpapi" in low or "failed to decrypt" in low:
            hints.append(
                "Browser cookie access failed (on Windows, Chrome/Edge lock their cookie DB while open "
                "or use App-Bound Encryption). Close the browser and retry, use `--cookies-from-browser firefox`, "
                "export Netscape cookies via `--cookies cookies.txt`, or pass a locally downloaded MP4."
            )
        hint_block = ("\n\nHint:\n" + "\n".join(hints)) if hints else ""
        raise RuntimeError(f"yt-dlp failed to download video into {out_dir}:\n{err_tail}{hint_block}")

    sub_files = _find_sub_files(out_dir)

    # Populate persistent cache slot on fresh download
    if cache_slot is not None:
        try:
            cache_slot.mkdir(parents=True, exist_ok=True)
            for old_slot in _find_video_files(cache_slot) + _find_sub_files(cache_slot):
                old_slot.unlink(missing_ok=True)
            shutil.copy2(video_files[0], cache_slot / video_files[0].name)
            for sf in sub_files:
                shutil.copy2(sf, cache_slot / sf.name)
        except OSError:
            pass

    return video_files[0], pick_best_subtitle(sub_files, langs)


def _stem_matches_subtitle(video_stem: str, sub_stem: str) -> bool:
    if sub_stem.startswith(video_stem):
        return True
    base_sub = sub_stem.split(".", 1)[0]
    return bool(base_sub) and (
        video_stem == base_sub
        or video_stem.startswith(f"{base_sub}-")
        or video_stem.startswith(f"{base_sub}_")
        or video_stem.startswith(f"{base_sub}.")
    )


def find_local_subtitle(video_path: Path, explicit_subs: Path | None, langs: list[str]) -> Path | None:
    if explicit_subs:
        if not explicit_subs.exists():
            raise FileNotFoundError(f"Subtitle file not found: {explicit_subs}")
        return explicit_subs

    stem = video_path.stem
    parent = video_path.parent
    candidates = [
        p
        for ext in ("*.vtt", "*.srt", "*.json3")
        for p in parent.glob(ext)
        if _stem_matches_subtitle(stem, p.stem)
    ]
    if candidates:
        return pick_best_subtitle(candidates, langs)

    # Auto-detect HyperFrames narration.json in nearby parent folders (e.g., output/<proj>/en-16x9.mp4)
    for ancestor in (parent, parent.parent, parent.parent.parent):
        narration = ancestor / "narration.json"
        if narration.exists():
            return narration
    return None


def _measure_sample(cv2: Any, np: Any, frame: Any, frame_idx: int, timestamp_sec: int) -> SampledMeta:
    h, w = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    mean_b = float(np.mean(gray))
    dark_ratio = float(np.mean(gray <= SI_DARK_PIXEL_CUTOFF))
    # Outer safe-area matte margins (#06090D <= 22): separates [SI] (0.98-1.00) from [H+SI] titanium (~0.04) and cinema (<0.60)
    bw_strip = max(1, int(w * 0.03))
    bh_top = max(1, int(h * 0.025))
    bh_bot = max(1, int(h * 0.04))
    border_pixels = np.concatenate([
        gray[:, :bw_strip].ravel(),
        gray[:, w - bw_strip:].ravel(),
        gray[:bh_top, :].ravel(),
        gray[h - bh_bot:, :].ravel(),
    ])
    border_dark_ratio = float(np.mean(border_pixels <= 22))

    # Top-right badge ROI
    by1, by2 = int(h * BADGE_Y_RANGE[0]), max(int(h * BADGE_Y_RANGE[1]), int(h * BADGE_Y_RANGE[0]) + 1)
    bx1, bx2 = int(w * BADGE_X_RANGE[0]), max(int(w * BADGE_X_RANGE[1]), int(w * BADGE_X_RANGE[0]) + 1)
    badge_roi = frame[by1:by2, bx1:bx2]
    badge_hsv = cv2.cvtColor(badge_roi, cv2.COLOR_BGR2HSV)
    badge_gray = cv2.cvtColor(badge_roi, cv2.COLOR_BGR2GRAY)

    purple_mask = (
        (badge_hsv[:, :, 0] >= PURPLE_HUE_RANGE[0])
        & (badge_hsv[:, :, 0] <= PURPLE_HUE_RANGE[1])
        & (badge_hsv[:, :, 1] >= PURPLE_MIN_SAT)
        & (badge_hsv[:, :, 2] >= PURPLE_MIN_VAL)
    )
    purple_ratio = float(np.mean(purple_mask))

    # Measure purple badge bounding-box aspect ratio: [SI] is compact (~2.1), [H+SI] is wide (~3.0+)
    badge_aspect = 0.0
    if purple_ratio >= PURPLE_BADGE_RATIO_MIN:
        ys, xs = np.where(purple_mask)
        bw = int(xs.max() - xs.min() + 1)
        bh = int(ys.max() - ys.min() + 1)
        badge_aspect = bw / max(1, bh)

    # Detect white badge text inside a dark/titanium badge (helps distinguish [H+SI] from [SI])
    badge_white_mask = (badge_hsv[:, :, 1] < 45) & (badge_gray > 205)
    badge_white_ratio = float(np.mean(badge_white_mask))

    # Content ROI excluding top badge, bottom subtitle bar, and left/right card border focus bars
    cy1, cy2 = int(h * CONTENT_Y_RANGE[0]), int(h * CONTENT_Y_RANGE[1])
    cx1, cx2 = int(w * CONTENT_X_RANGE[0]), int(w * CONTENT_X_RANGE[1])
    content = gray[cy1:cy2, cx1:cx2]
    content_mean = float(np.mean(content))

    # Compute high-res binary text mask BEFORE downscaling so dimmed opacity=0.62 strokes stay crisp!
    # Also exclude the leftmost 6% border-accent stripe region where GSAP toggles #4ADE80 focus bars.
    full_text_mask = (content > SI_TEXT_MASK_CUTOFF).astype(np.uint8) * 255
    thumb_w = 480
    thumb_h = max(1, int(round(content.shape[0] * (thumb_w / content.shape[1]))))
    thumb = cv2.resize(content, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)

    # Downscale the full-res binary mask with INTER_AREA and threshold > 0 (acts like max-pool)
    mask_small = cv2.resize(full_text_mask, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
    raw_mask = (mask_small > 10).astype(np.uint8)
    kernel = np.ones((2, 2), np.uint8)
    text_mask = cv2.dilate(raw_mask, kernel, iterations=1)

    return SampledMeta(
        frame_idx=frame_idx,
        timestamp_sec=timestamp_sec,
        mean_brightness=mean_b,
        dark_ratio=dark_ratio,
        purple_ratio=purple_ratio,
        badge_aspect=badge_aspect,
        badge_white_ratio=badge_white_ratio,
        border_dark_ratio=border_dark_ratio,
        content_thumb=thumb,
        text_mask=text_mask,
        content_mean=content_mean,
    )


def _classify_samples(
    samples: list[SampledMeta],
    classifier_mode: str,
    dark_threshold: float,
) -> str:
    has_any_purple_badge = any(s.purple_ratio >= PURPLE_BADGE_RATIO_MIN for s in samples)

    if classifier_mode == "badge" or (classifier_mode == "auto" and has_any_purple_badge):
        used = "badge"
        for s in samples:
            if s.mean_brightness < MIN_NON_BLACK_BRIGHTNESS:
                s.frame_type = "blank"
            elif s.purple_ratio >= PURPLE_BADGE_RATIO_MIN:
                is_wide_hybrid_badge = s.badge_aspect >= HYBRID_BADGE_ASPECT_MIN
                is_dark_matte = (
                    s.mean_brightness <= SI_MAX_MEAN_BRIGHTNESS
                    and s.dark_ratio >= SI_MIN_DARK_PIXEL_RATIO
                )
                # Visual [SI] screenshot+recipe slide: compact purple [SI] pill + true #06090D matte outer border
                # (excludes brushed-titanium [H+SI] border ~0.04 and purple-lit cinema clips <0.60 even if inner screenshot is white).
                is_visual_si = (
                    (not is_wide_hybrid_badge)
                    and s.border_dark_ratio >= 0.85
                    and s.badge_white_ratio < 0.02
                    and s.mean_brightness <= 155.0
                )
                if (is_dark_matte and not is_wide_hybrid_badge) or is_visual_si:
                    s.frame_type = "si"
                else:
                    s.frame_type = "h+si"
            else:
                s.frame_type = "h"
        return used

    # Brightness-only fallback for third-party Video Skills without purple #8B3DFF badges
    for s in samples:
        if s.mean_brightness < MIN_NON_BLACK_BRIGHTNESS:
            s.frame_type = "blank"
        elif s.mean_brightness <= dark_threshold:
            s.frame_type = "si"
        else:
            s.frame_type = "h"
    return "brightness_fallback"


def _visual_si_pane_slices(mask_or_thumb: Any) -> tuple[Any, Any, Any]:
    """Split a content ROI (y in 8.5..85.5%, x in 6..96%) into (title_strip, left_media, right_recipe)."""
    h, w = mask_or_thumb.shape[:2]
    row_body = max(1, int(round(h * 0.14)))
    col_left = max(1, int(round(w * 0.50)))
    col_right = min(w - 1, int(round(w * 0.55)))
    return (
        mask_or_thumb[:row_body, :],
        mask_or_thumb[row_body:, :col_left],
        mask_or_thumb[row_body:, col_right:],
    )


def _is_visual_si_split_layout(np: Any, sample: SampledMeta) -> bool:
    """Detect split visual [SI] setup slides (left GUI screenshot + right AGENT REPLAY recipe)."""
    if sample.frame_type != "si" or sample.border_dark_ratio < 0.85:
        return False
    _, left_thumb, _ = _visual_si_pane_slices(sample.content_thumb)
    _, _, right_mask = _visual_si_pane_slices(sample.text_mask)
    if int(np.sum(right_mask > 0)) < 180:
        return False
    # Pure-code [SI] cards have #0B1016/#101722 dark backgrounds (gray <= 14) with thin font strokes (<13% >14);
    # even dark-mode GUI screenshots (Twitch Dev ~0.23, OBS ~0.66, Steam/VTS ~0.70+) fill >=18% >14.
    left_media_ratio = float(np.mean(left_thumb > 14))
    return left_media_ratio >= 0.18


def _is_visual_si_carousel_same(
    np: Any,
    a: SampledMeta,
    b: SampledMeta,
    si_iou_diff: float,
) -> bool:
    """Return True when two visual [SI] frames share the exact same title & right-side AGENT REPLAY recipe
    (even when the left-side screenshot cycles across step-by-step images)."""
    if not (_is_visual_si_split_layout(np, a) and _is_visual_si_split_layout(np, b)):
        return False
    title_a, _, right_a = _visual_si_pane_slices(a.text_mask)
    title_b, _, right_b = _visual_si_pane_slices(b.text_mask)

    r_union = int(np.sum((right_a | right_b) > 0))
    if r_union < 180:
        return False
    r_xor = int(np.sum((right_a ^ right_b) > 0))
    if (r_xor / r_union) >= si_iou_diff:
        return False

    t_union = int(np.sum((title_a | title_b) > 0))
    if t_union >= 40:
        t_xor = int(np.sum((title_a ^ title_b) > 0))
        if (t_xor / t_union) >= max(si_iou_diff, 0.16):
            return False
    return True


def _left_pane_diff(cv2: Any, np: Any, a: SampledMeta, b: SampledMeta) -> tuple[float, float, float]:
    """Return (mean_absdiff, ratio_of_pixels_changed_ge_22, left_text_mask_jaccard_diff) on left pane."""
    _, la, _ = _visual_si_pane_slices(a.content_thumb)
    _, lb, _ = _visual_si_pane_slices(b.content_thumb)
    ad = cv2.absdiff(la, lb)
    _, ma, _ = _visual_si_pane_slices(a.text_mask)
    _, mb, _ = _visual_si_pane_slices(b.text_mask)
    u = int(np.sum((ma | mb) > 0))
    j = (int(np.sum((ma ^ mb) > 0)) / u) if u > 0 else 0.0
    return float(np.mean(ad)), float(np.mean(ad >= 22)), j


def _extract_si_step_previews(
    cv2: Any,
    np: Any,
    cap: Any,
    seg: list[SampledMeta],
    best: SampledMeta,
    previews_dir: Path,
) -> list[str]:
    """For a multi-step visual [SI] carousel segment whose right recipe stayed static, save 1 lazy JPEG
    per distinct left-side screenshot step (0 extra vision tokens by default; fallback if replay fails)."""
    if len(seg) < 3 or not _is_visual_si_split_layout(np, best):
        return []

    def _is_step_change(mean_d: float, chg_r: float, mask_j: float) -> bool:
        # Require actual structural/spatial change on the left pane (mask_j >= 0.025) so pure-code
        # [SI] card opacity focus pulses (0.62 <-> 1.0, where mask_j ~ 0.005) never emit false steps.
        if mask_j < 0.025:
            return False
        return mean_d >= 2.5 or chg_r >= 0.0045

    # Skip 1-sample mid-crossfade blend frames between two distinct settled screenshots
    settled: list[SampledMeta] = []
    for idx, s in enumerate(seg):
        if 0 < idx < len(seg) - 1:
            d_prev, c_prev, j_prev = _left_pane_diff(cv2, np, seg[idx - 1], s)
            d_next, c_next, j_next = _left_pane_diff(cv2, np, s, seg[idx + 1])
            d_span, _, _ = _left_pane_diff(cv2, np, seg[idx - 1], seg[idx + 1])
            is_diff_both = _is_step_change(d_prev, c_prev, j_prev) and _is_step_change(d_next, c_next, j_next)
            if is_diff_both and d_span > 1.0 and (d_prev + d_next) <= (d_span * 1.28):
                continue
        settled.append(s)

    if len(settled) < 2:
        return []

    sub_clusters: list[list[SampledMeta]] = [[settled[0]]]
    for s in settled[1:]:
        mean_d, chg_r, mask_j = _left_pane_diff(cv2, np, sub_clusters[-1][-1], s)
        if _is_step_change(mean_d, chg_r, mask_j):
            sub_clusters.append([s])
        else:
            sub_clusters[-1].append(s)

    if len(sub_clusters) < 2:
        return []

    out_paths: list[str] = []
    for step_num, cluster in enumerate(sub_clusters, start=1):
        # Pick the most settled sample (latter half of the sub-step, post-crossfade)
        pick = cluster[len(cluster) // 2]
        cap.set(cv2.CAP_PROP_POS_FRAMES, pick.frame_idx)
        ok, frame = cap.read()
        if not ok:
            continue
        pfile = previews_dir / f"si_{best.timestamp_sec:04d}s_step{step_num:02d}.jpg"
        _save_preview_jpeg(cv2, frame, pfile, max_width=1280, quality=85)
        out_paths.append(pfile.as_posix())
    return out_paths


def _frames_are_same_slide(
    cv2: Any,
    np: Any,
    a: SampledMeta,
    b: SampledMeta,
    si_iou_diff: float,
    h_diff: float,
) -> bool:
    if a.frame_type != b.frame_type:
        return False

    if a.frame_type == "si":
        # Multi-step visual [SI] setup carousel: if right-side AGENT REPLAY recipe + slide title
        # stay identical while the left screenshot steps through clicks, keep as ONE [SI] segment
        # (individual step screenshots are saved as lazy previews/si_*_stepNN.jpg at 0 vision cost).
        if _is_visual_si_carousel_same(np, a, b, si_iou_diff):
            return True

        union = int(np.sum((a.text_mask | b.text_mask) > 0))
        if union == 0:
            return True
        xor = int(np.sum((a.text_mask ^ b.text_mask) > 0))
        jaccard_diff = xor / union
        if jaccard_diff >= si_iou_diff:
            return False
        # Visual [SI] slides with embedded screenshots share large bright regions in text_mask;
        # require grayscale content similarity as well so two distinct screenshots never collapse.
        if a.dark_ratio < SI_MIN_DARK_PIXEL_RATIO or b.dark_ratio < SI_MIN_DARK_PIXEL_RATIO:
            gray_diff = float(np.mean(cv2.absdiff(a.content_thumb, b.content_thumb)))
            return gray_diff < h_diff
        return True

    # [H] and [H+SI]: grayscale content-ROI mean absdiff
    diff = float(np.mean(cv2.absdiff(a.content_thumb, b.content_thumb)))
    return diff < h_diff


def _is_si_transition_blip(
    np: Any,
    segments: list[list[SampledMeta]],
    idx: int,
    interval_sec: float,
) -> bool:
    """Detect <=1.5s crossfade / fade-in / fade-out ghost frames adjacent to settled [SI] slides.

    During a crossfade between Slide A and Slide B, nearly all bright foreground text pixels
    in the transition sample fall inside (A.text_mask | B.text_mask), yielding coverage ~0.95-1.00
    (whereas a genuinely distinct short slide has coverage ~0.15-0.45).
    """
    seg = segments[idx]
    if not seg or seg[0].frame_type != "si":
        return False
    span_sec = seg[-1].timestamp_sec - seg[0].timestamp_sec
    if len(seg) > 2 or span_sec > 1.5 or (len(seg) * interval_sec) > 1.5:
        return False

    max_gap = max(2, int(round(interval_sec * 2)))
    prev_seg = segments[idx - 1] if idx > 0 else None
    next_seg = segments[idx + 1] if idx + 1 < len(segments) else None

    adj_prev = (
        prev_seg is not None
        and prev_seg[0].frame_type == "si"
        and len(prev_seg) >= 2
        and (seg[0].timestamp_sec - prev_seg[-1].timestamp_sec) <= max_gap
    )
    adj_next = (
        next_seg is not None
        and next_seg[0].frame_type == "si"
        and len(next_seg) >= 2
        and (next_seg[0].timestamp_sec - seg[-1].timestamp_sec) <= max_gap
    )
    if not (adj_prev or adj_next):
        return False

    combined = None
    if adj_prev and prev_seg is not None:
        p_ref = prev_seg[-2] if len(prev_seg) >= 3 else prev_seg[-1]
        combined = p_ref.text_mask > 0
    if adj_next and next_seg is not None:
        n_ref = next_seg[1] if len(next_seg) >= 3 else next_seg[0]
        next_fg = n_ref.text_mask > 0
        combined = next_fg if combined is None else (combined | next_fg)

    if combined is None:
        return False

    threshold = 0.85 if (adj_prev and adj_next) else 0.90
    for s in seg:
        fg = s.text_mask > 0
        count = int(np.sum(fg))
        if count == 0:
            continue
        coverage = int(np.sum(fg & combined)) / count
        if coverage < threshold:
            return False
    return True


def _pick_best_frame_in_segment(cv2: Any, np: Any, seg: list[SampledMeta]) -> SampledMeta:
    if len(seg) == 1:
        return seg[0]

    ftype = seg[0].frame_type
    if ftype == "si":
        # Prefer maximum text contrast (post-fade-in and when cards reach full opacity=1.0).
        # Skip the very first/last boundary sample if segment has >=3 samples to avoid cut transitions.
        pool = seg[1:-1] if len(seg) >= 3 else seg
        return max(pool, key=lambda s: (s.content_mean, s.timestamp_sec))

    # For [H] / [H+SI] motion graphics, prefer the most settled frame in the latter half of the beat
    # (after entrance animations finish, before exit fade starts).
    n = len(seg)
    best = seg[min(n - 1, max(0, int(n * 0.7)))]
    best_score = float("inf")
    for idx, s in enumerate(seg):
        neighbors = []
        if idx > 0:
            neighbors.append(float(np.mean(cv2.absdiff(s.content_thumb, seg[idx - 1].content_thumb))))
        if idx < n - 1:
            neighbors.append(float(np.mean(cv2.absdiff(s.content_thumb, seg[idx + 1].content_thumb))))
        motion = sum(neighbors) / max(1, len(neighbors))
        # Slight preference for ~70% into the segment where text/diagrams have settled
        pos_penalty = abs((idx / max(1, n - 1)) - 0.7) * 1.5
        score = motion + pos_penalty
        if score < best_score:
            best_score = score
            best = s
    return best


def _auto_title_and_summary(ftype: str, start_sec: int, end_sec: int, excerpt: list[str]) -> tuple[str, str]:
    """Derive a clean fallback title & summary from transcript lines (zero LLM tokens)."""
    stripped = [re.sub(r"^\[\d{2}:\d{2}:\d{2}\]\s*", "", line).strip() for line in excerpt]
    joined = re.sub(r"\s+", " ", " ".join(s for s in stripped if s)).strip()
    label = f"[{ftype.upper()}] {format_timestamp(start_sec)[3:]}–{format_timestamp(end_sec)[3:]}"
    if not joined:
        return label, ""
    # First sentence or crisp snippet for title; up to ~220 chars for summary
    first_sent = re.split(r"(?<=[.!?])\s+", joined, maxsplit=1)[0].strip()
    title = first_sent[:68].rstrip(" ,;:-") + ("…" if len(first_sent) > 68 else "")
    summary = joined[:240].rstrip(" ,;:-") + ("…" if len(joined) > 240 else "")
    return (title or label), summary


def _split_long_human_run(cv2: Any, np: Any, run: list[SampledMeta], max_chapter_sec: int = 75) -> list[list[SampledMeta]]:
    """Keep [H]/[H+SI] stretches as clean chapter blocks; only split very long runs at major scene cuts."""
    if not run:
        return []
    span = run[-1].timestamp_sec - run[0].timestamp_sec
    if span <= max_chapter_sec or len(run) < 12:
        return [run]

    # Find sharpest visual cut inside middle 50% of the stretch
    lo = max(3, len(run) // 4)
    hi = min(len(run) - 3, (len(run) * 3) // 4)
    best_split = len(run) // 2
    best_jump = -1.0
    for idx in range(lo, hi):
        jump = float(np.mean(cv2.absdiff(run[idx].content_thumb, run[idx - 1].content_thumb)))
        if jump > best_jump:
            best_jump = jump
            best_split = idx
    return _split_long_human_run(cv2, np, run[:best_split], max_chapter_sec) + _split_long_human_run(
        cv2, np, run[best_split:], max_chapter_sec
    )


def _save_preview_jpeg(cv2: Any, frame: Any, filepath: Path, max_width: int = 960, quality: int = 82) -> None:
    h, w = frame.shape[:2]
    if w > max_width:
        new_h = max(1, int(round(h * (max_width / w))))
        frame = cv2.resize(frame, (max_width, new_h), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(filepath), frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])


def _build_full_timeline(
    cv2: Any,
    np: Any,
    cap: Any,
    samples: list[SampledMeta],
    saved_frames: list[dict[str, Any]],
    out_dir: Path,
    cues: list[dict[str, Any]],
    save_previews: bool,
) -> list[dict[str, Any]]:
    """Build a complete chronological [SI]/[H]/[H+SI] chapter timeline with lazy [H] previews."""
    previews_dir = out_dir / "previews"
    if save_previews:
        previews_dir.mkdir(parents=True, exist_ok=True)

    # Index already-saved Vision frames by type & interval
    si_entries = [f for f in saved_frames if f["type"] == "si"]
    timeline_raw: list[dict[str, Any]] = []

    # Add every saved [SI] frame as an exact timeline entry
    for fr in si_entries:
        title, summary = _auto_title_and_summary("si", fr["start_sec"], fr["end_sec"], fr["transcript_excerpt"])
        step_previews = list(fr.get("step_previews") or [])
        timeline_raw.append(
            {
                "type": "si",
                "start_sec": fr["start_sec"],
                "end_sec": fr["end_sec"],
                "vision_inspected": True,
                "frame": fr["file"],
                "previews": [fr["file"], *step_previews],
                "step_previews": step_previews,
                "auto_title": title,
                "auto_summary": summary,
                "transcript_excerpt": fr["transcript_excerpt"],
            }
        )

    # Group contiguous non-SI runs ([H] and [H+SI]) into clean macro chapters
    non_si_runs: list[list[SampledMeta]] = []
    for s in samples:
        if s.frame_type in ("blank", "si"):
            continue
        if (
            non_si_runs
            and non_si_runs[-1][-1].frame_type == s.frame_type
            and (s.timestamp_sec - non_si_runs[-1][-1].timestamp_sec) <= 4
        ):
            non_si_runs[-1].append(s)
        else:
            non_si_runs.append([s])

    saved_non_si_by_window = [f for f in saved_frames if f["type"] in ("h", "h+si")]

    for run in non_si_runs:
        if len(run) < 2 and (run[-1].timestamp_sec - run[0].timestamp_sec) < 1:
            continue
        for chapter in _split_long_human_run(cv2, np, run):
            ftype = chapter[0].frame_type
            start_sec = chapter[0].timestamp_sec
            end_sec = chapter[-1].timestamp_sec
            span = end_sec - start_sec
            excerpt = slice_transcript(cues, start_sec, end_sec, pad_sec=0.5)
            title, summary = _auto_title_and_summary(ftype, start_sec, end_sec, excerpt)

            # Check whether this chapter's frames were already extracted for Vision (-si+h / --include-hybrid)
            matched_vision = [
                f["file"]
                for f in saved_non_si_by_window
                if f["type"] == ftype and f["timestamp_sec"] >= start_sec and f["timestamp_sec"] <= end_sec
            ]

            preview_paths: list[str] = []
            if matched_vision:
                preview_paths = matched_vision[:2]
            elif save_previews:
                # Save 1 lightweight JPEG preview (or 2 for long chapters >= 35s) for lazy on-demand inspection
                picks = (
                    [
                        _pick_best_frame_in_segment(cv2, np, chapter[: len(chapter) // 2]),
                        _pick_best_frame_in_segment(cv2, np, chapter[len(chapter) // 2 :]),
                    ]
                    if span >= 35 and len(chapter) >= 6
                    else [_pick_best_frame_in_segment(cv2, np, chapter)]
                )
                prefix = "hsi" if ftype == "h+si" else "h"
                seen_ts: set[int] = set()
                for pick in picks:
                    if pick.timestamp_sec in seen_ts:
                        continue
                    seen_ts.add(pick.timestamp_sec)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, pick.frame_idx)
                    ok, frame = cap.read()
                    if not ok:
                        continue
                    pfile = previews_dir / f"{prefix}_{pick.timestamp_sec:04d}s.jpg"
                    _save_preview_jpeg(cv2, frame, pfile)
                    preview_paths.append(pfile.as_posix())

            timeline_raw.append(
                {
                    "type": ftype,
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                    "vision_inspected": bool(matched_vision),
                    "frame": matched_vision[0] if matched_vision else None,
                    "previews": preview_paths,
                    "auto_title": title,
                    "auto_summary": summary,
                    "transcript_excerpt": excerpt,
                }
            )

    timeline_raw.sort(key=lambda item: (item["start_sec"], item["end_sec"]))
    for idx, item in enumerate(timeline_raw, start=1):
        item["id"] = f"seg-{idx:02d}"
    return timeline_raw


def extract_keyframes(
    video_path: Path,
    out_dir: Path,
    mode: str,
    include_hybrid: bool,
    interval_sec: float,
    classifier_mode: str,
    dark_threshold: float,
    si_iou_diff: float,
    h_diff: float,
    cues: list[dict[str, Any]],
    save_previews: bool = True,
) -> dict[str, Any]:
    cv2, np = _require_cv_deps()
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for existing in frames_dir.glob("*.png"):
        existing.unlink()
    previews_dir = out_dir / "previews"
    if save_previews:
        previews_dir.mkdir(parents=True, exist_ok=True)
        for old in previews_dir.glob("*.jpg"):
            old.unlink(missing_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {video_path}")

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        if fps <= 0:
            fps = 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration_sec = round(total_frames / fps, 2) if total_frames > 0 else 0.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        frame_step = max(1, int(round(fps * interval_sec)))

        # Pass 1: fast sequential grab at 1 FPS to collect lightweight metrics & thumbnails
        samples: list[SampledMeta] = []
        frame_idx = 0
        while True:
            if not cap.grab():
                break
            if frame_idx % frame_step == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                ts_sec = int(round(frame_idx / fps))
                samples.append(_measure_sample(cv2, np, frame, frame_idx, ts_sec))
            frame_idx += 1

        if duration_sec <= 0.0 and frame_idx > 0:
            duration_sec = round(frame_idx / fps, 2)

        classifier_used = _classify_samples(samples, classifier_mode, dark_threshold)

        # Filter according to requested mode
        keep_types = {"si"}
        if mode == "si+h":
            keep_types.update({"h", "h+si"})
        elif include_hybrid:
            keep_types.add("h+si")

        skipped_human = 0
        skipped_hybrid = 0
        skipped_blank = 0
        eligible: list[SampledMeta] = []
        for s in samples:
            if s.frame_type == "blank":
                skipped_blank += 1
            elif s.frame_type in keep_types:
                eligible.append(s)
            elif s.frame_type == "h":
                skipped_human += 1
            elif s.frame_type == "h+si":
                skipped_hybrid += 1

        # Cluster contiguous identical slides into segments [start_sec..end_sec]
        segments: list[list[SampledMeta]] = []
        for s in eligible:
            if (
                segments
                and (s.timestamp_sec - segments[-1][-1].timestamp_sec) <= max(3, int(round(interval_sec * 3)))
                and _frames_are_same_slide(cv2, np, segments[-1][-1], s, si_iou_diff, h_diff)
            ):
                segments[-1].append(s)
            else:
                segments.append([s])

        # Also skip non-contiguous identical [SI] repeats only if literally identical to immediately prior saved slide
        selected_segments: list[tuple[list[SampledMeta], SampledMeta]] = []
        last_saved_by_type: dict[str, SampledMeta] = {}
        skipped_duplicates = 0

        for seg_idx, seg in enumerate(segments):
            if _is_si_transition_blip(np, segments, seg_idx, interval_sec):
                skipped_duplicates += len(seg)
                continue
            best = _pick_best_frame_in_segment(cv2, np, seg)
            skipped_duplicates += len(seg) - 1
            prev_saved = last_saved_by_type.get(best.frame_type)
            if prev_saved is not None and _frames_are_same_slide(cv2, np, prev_saved, best, si_iou_diff, h_diff):
                skipped_duplicates += 1
                continue
            selected_segments.append((seg, best))
            last_saved_by_type[best.frame_type] = best

        # Pass 2: seek directly to the exact selected best frames and save lossless PNGs
        saved_frames: list[dict[str, Any]] = []
        used_filenames: set[str] = set()
        for seg, best in selected_segments:
            cap.set(cv2.CAP_PROP_POS_FRAMES, best.frame_idx)
            ok, frame = cap.read()
            if not ok:
                continue

            prefix = "hsi" if best.frame_type == "h+si" else best.frame_type
            filename = f"{prefix}_{best.timestamp_sec:04d}s.png"
            if filename in used_filenames:
                filename = f"{prefix}_{best.timestamp_sec:04d}s_f{best.frame_idx}.png"
            used_filenames.add(filename)
            filepath = frames_dir / filename
            cv2.imwrite(str(filepath), frame)

            start_sec = seg[0].timestamp_sec
            end_sec = seg[-1].timestamp_sec
            excerpt = slice_transcript(cues, start_sec, end_sec, pad_sec=2.0)

            step_previews: list[str] = []
            if save_previews and best.frame_type == "si":
                step_previews = _extract_si_step_previews(cv2, np, cap, seg, best, previews_dir)

            saved_frames.append(
                {
                    "file": filepath.as_posix(),
                    "filename": filename,
                    "type": best.frame_type,
                    "timestamp_sec": best.timestamp_sec,
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                    "segment_samples": len(seg),
                    "brightness": round(best.mean_brightness, 2),
                    "dark_ratio": round(best.dark_ratio, 3),
                    "purple_badge_ratio": round(best.purple_ratio, 4),
                    "step_previews": step_previews,
                    "transcript_excerpt": excerpt,
                }
            )

        # Pass 2b: build complete chronological timeline[] + lazy [H]/[H+SI] previews (0 extra vision tokens!)
        timeline = _build_full_timeline(
            cv2=cv2,
            np=np,
            cap=cap,
            samples=samples,
            saved_frames=saved_frames,
            out_dir=out_dir,
            cues=cues,
            save_previews=save_previews,
        )
    finally:
        cap.release()

    sampled_total = len(samples)
    saved_si = sum(1 for f in saved_frames if f["type"] == "si")
    saved_h = sum(1 for f in saved_frames if f["type"] == "h")
    saved_hsi = sum(1 for f in saved_frames if f["type"] == "h+si")
    saved_total = len(saved_frames)
    saved_previews = sum(len(item["previews"]) for item in timeline if not item["vision_inspected"])
    saved_step_previews = sum(len(f.get("step_previews") or []) for f in saved_frames)
    reduction_pct = (
        round((1.0 - (saved_total / sampled_total)) * 100.0, 1) if sampled_total > 0 else 0.0
    )

    return {
        "schema_version": 3,
        "video_file": video_path.as_posix(),
        "resolution": f"{width}x{height}",
        "fps": round(fps, 2),
        "duration_sec": duration_sec,
        "mode": mode,
        "include_hybrid": include_hybrid or mode == "si+h",
        "classifier_used": classifier_used,
        "sample_interval_sec": interval_sec,
        "transcript_status": "available" if cues else "missing",
        "transcript_cues_count": len(cues),
        "previews_dir": (out_dir / "previews").as_posix() if save_previews else None,
        "stats": {
            "sampled_frames_total": sampled_total,
            "skipped_blank_frames": skipped_blank,
            "skipped_human_frames": skipped_human,
            "skipped_hybrid_frames": skipped_hybrid,
            "skipped_duplicate_frames": skipped_duplicates,
            "saved_si_frames": saved_si,
            "saved_h_frames": saved_h,
            "saved_hsi_frames": saved_hsi,
            "saved_total_frames": saved_total,
            "timeline_segments_total": len(timeline),
            "lazy_preview_files": saved_previews,
            "lazy_step_previews": saved_step_previews,
            "token_reduction_percent": reduction_pct,
        },
        "frames": saved_frames,
        "timeline": timeline,
    }


def write_state(out_dir: Path, source: str, mode: str, goal: str, manifest: dict[str, Any]) -> None:
    state = {
        "status": "extracted",
        "goal": goal,
        "source": source,
        "mode": mode,
        "out_dir": out_dir.as_posix(),
        "manifest_path": (out_dir / "manifest.json").as_posix(),
        "plan_path": (out_dir / "plan.md").as_posix(),
        "saved_total_frames": manifest["stats"]["saved_total_frames"],
        "blocker": None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    (out_dir / "state.json").write_text(
        json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Extract deduplicated Video Skill keyframes and aligned transcript."
    )
    parser.add_argument("source", help="YouTube/video URL or local video file path (.mp4/.mkv/.webm)")
    parser.add_argument(
        "--mode",
        choices=["si", "si+h"],
        default="si",
        help="si = dark [SI] agent frames only (default); si+h = [SI] + [H] + [H+SI] frames",
    )
    parser.add_argument(
        "--include-hybrid",
        action="store_true",
        help="Also keep [H+SI] hybrid frames when running in --mode si",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("tmp/video-skill"),
        help="Output workspace directory (default: tmp/video-skill)",
    )
    parser.add_argument(
        "--subs",
        type=Path,
        default=None,
        help="Optional explicit subtitle or HyperFrames narration.json path (works with local videos and URLs)",
    )
    parser.add_argument(
        "--langs",
        default="en,ru,zh",
        help="Comma-separated preferred subtitle language codes (default: en,ru,zh)",
    )
    parser.add_argument(
        "--max-height",
        type=int,
        default=1080,
        help="Max video height when downloading via yt-dlp (default: 1080)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Sampling interval in seconds (default: 1.0)",
    )
    parser.add_argument(
        "--classifier",
        choices=["auto", "badge", "brightness"],
        default="auto",
        help="Frame classifier strategy: auto (purple badge w/ brightness fallback), badge, or brightness",
    )
    parser.add_argument(
        "--dark-threshold",
        type=float,
        default=BRIGHTNESS_FALLBACK_THRESHOLD,
        help="Mean grayscale threshold for brightness fallback classifier (default: 90.0)",
    )
    parser.add_argument(
        "--si-diff",
        type=float,
        default=SI_FG_JACCARD_DIFF_THRESHOLD,
        help="Foreground text mask Jaccard diff threshold for [SI] deduplication (default: 0.08)",
    )
    parser.add_argument(
        "--h-diff",
        type=float,
        default=H_GRAY_ABS_DIFF_THRESHOLD,
        help="Grayscale absdiff threshold for [H]/[H+SI] deduplication (default: 6.5)",
    )
    parser.add_argument(
        "--goal",
        choices=["build", "guide", "explain", "audit"],
        default="build",
        help="Session intent: build (default), guide (co-build), explain (no project writes), audit (QA only)",
    )
    parser.add_argument(
        "--ui-lang",
        default="en",
        help="UI language for auto-generated interactive map.html (en, ru, zh; default: en)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional persistent media cache dir (defaults to $VIDEO_SKILL_CACHE_DIR or $PLUGIN_DATA/media-cache)",
    )
    parser.add_argument(
        "--no-previews",
        action="store_true",
        help="Skip saving lazy JPEG previews for skipped [H]/[H+SI] chapters",
    )
    parser.add_argument(
        "--no-map",
        action="store_true",
        help="Skip auto-generating tmp/video-skill/map.html after extraction",
    )
    parser.add_argument(
        "--reuse-video",
        action="store_true",
        help="Reuse already-downloaded video/subs in --out-dir if present",
    )
    cookie_group = parser.add_mutually_exclusive_group()
    cookie_group.add_argument(
        "--cookies-from-browser",
        default=None,
        metavar="BROWSER",
        help=(
            "Opt-in: pass browser spec to yt-dlp --cookies-from-browser "
            "(e.g., firefox, edge, chrome, brave, safari, or chrome:Default). "
            "Use only with explicit user approval."
        ),
    )
    cookie_group.add_argument(
        "--cookies",
        type=Path,
        default=None,
        metavar="FILE",
        help="Opt-in: path to a Netscape-format cookies.txt file for yt-dlp --cookies",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass persistent media cache reads and force a fresh download",
    )
    parser.add_argument(
        "--audit-only",
        action="store_true",
        help="Do not write state.json approval-gate lock (useful for auditing your own rendered MP4)",
    )
    args = parser.parse_args()

    if args.interval <= 0:
        parser.error("--interval must be > 0")

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    env_info = probe_environment(Path.cwd())
    cache_dir = _resolve_cache_dir(args.cache_dir)

    if URL_RE.match(args.source):
        video_path, sub_path = download_remote_media(
            args.source,
            out_dir,
            langs,
            args.max_height,
            args.reuse_video,
            cache_dir=cache_dir,
            cookies_from_browser=args.cookies_from_browser,
            cookies_file=args.cookies,
            use_cache=not args.no_cache,
        )
        if args.subs is not None:
            if not args.subs.exists():
                raise FileNotFoundError(f"Subtitle file not found: {args.subs}")
            sub_path = args.subs.expanduser().resolve()
    else:
        video_path = Path(args.source).expanduser().resolve()
        if not video_path.exists():
            raise FileNotFoundError(f"Local video file not found: {video_path}")
        sub_path = find_local_subtitle(video_path, args.subs, langs)

    cues = load_transcript(sub_path)
    transcript_path = out_dir / "transcript.txt"
    transcript_path.write_text(render_transcript_text(cues), encoding="utf-8")

    manifest = extract_keyframes(
        video_path=video_path,
        out_dir=out_dir,
        mode=args.mode,
        include_hybrid=args.include_hybrid,
        interval_sec=args.interval,
        classifier_mode=args.classifier,
        dark_threshold=args.dark_threshold,
        si_iou_diff=args.si_diff,
        h_diff=args.h_diff,
        cues=cues,
        save_previews=not args.no_previews,
    )
    manifest["source"] = args.source
    manifest["goal"] = "audit" if args.audit_only else args.goal
    manifest["ui_lang"] = args.ui_lang
    manifest["subtitle_file"] = sub_path.as_posix() if sub_path else None
    manifest["transcript_file"] = transcript_path.as_posix()
    manifest["environment"] = env_info

    manifest_path = out_dir / "manifest.json"
    map_path = out_dir / "map.html"
    manifest["map_file"] = None if args.no_map else map_path.as_posix()
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    skip_state = args.audit_only or args.goal in ("explain", "audit")
    if not skip_state:
        write_state(out_dir, args.source, args.mode, args.goal, manifest)

    # Auto-render zero-LLM-token standalone interactive map.html if render_map.py is present
    if not args.no_map:
        render_script = SCRIPT_DIR / "render_map.py"
        if render_script.exists():
            try:
                from render_map import render_video_skill_map  # noqa: E402

                render_video_skill_map(
                    manifest_path=manifest_path,
                    out_path=map_path,
                    plan_path=out_dir / "plan.md",
                    notes_path=out_dir / "map_notes.json",
                    state_path=out_dir / "state.json",
                    lang=args.ui_lang,
                    theme="standalone",
                )
            except Exception as exc:
                print(f"Warning: map render skipped ({exc})", file=sys.stderr)

    s = manifest["stats"]
    detected = [k for k, v in env_info["tools"].items() if v]
    missing = [k for k, v in env_info["tools"].items() if not v]
    print(f"Source: {args.source}")
    print(f"Output dir: {out_dir.as_posix()}")
    print(f"Classifier: {manifest['classifier_used']} | Mode: {manifest['mode']} | Goal: {manifest['goal']}")
    print(f"Env: {env_info['os']} (Py {env_info['python_version']}) | detected: {', '.join(detected) or 'none'} | missing: {', '.join(missing) or 'none'}")
    print(f"Resolution: {manifest['resolution']} | Duration: {manifest['duration_sec']}s")
    print(f"Transcript: {manifest['transcript_status']} ({manifest['transcript_cues_count']} cues)")
    print(f"Sampled frames ({args.interval}s step): {s['sampled_frames_total']}")
    print(f"Skipped blank / [H] / [H+SI]: {s['skipped_blank_frames']} / {s['skipped_human_frames']} / {s['skipped_hybrid_frames']}")
    print(f"Skipped duplicates: {s['skipped_duplicate_frames']}")
    print(f"Saved [SI] / [H] / [H+SI]: {s['saved_si_frames']} / {s['saved_h_frames']} / {s['saved_hsi_frames']} (total: {s['saved_total_frames']})")
    step_hint = f", lazy [SI] step previews: {s.get('lazy_step_previews', 0)}" if s.get("lazy_step_previews") else ""
    print(f"Full timeline chapters: {s['timeline_segments_total']} (lazy [H] previews: {s['lazy_preview_files']}{step_hint}, DO NOT auto-read)")
    print(f"Token/frame reduction: {s['token_reduction_percent']}%")
    print(f"Manifest: {manifest_path.as_posix()}")
    if not args.no_map and map_path.exists():
        print(f"Interactive Map: {map_path.as_posix()}")
    if manifest["frames"]:
        print("Extracted frames (read in parallel with manifest.json):")
        for fr in manifest["frames"]:
            sp = fr.get("step_previews") or []
            sp_note = f" (lazy step previews: {len(sp)} in previews/, open ONLY if replay fails)" if sp else ""
            print(f"  - {fr['file']} [{fr['type']}, {fr['start_sec']}s-{fr['end_sec']}s]{sp_note}")


if __name__ == "__main__":
    main()
