#!/usr/bin/env python3
"""Deterministic interactive Video Skill Map & Live Plan Graph renderer (0 LLM tokens).

Generates two Apple Space-Black Titanium & Frosted Glass HTML outputs from
manifest.json + plan.md + optional map_notes.json + state.json:
1. Standalone offline explorer (`tmp/video-skill/map.html`) — zero external CDNs,
   with expandable local frame previews, transcript drawer, and Dark/Light glass toggle.
2. Compact Antigravity inline widget (`--inline-out`) — <= 435px height, flush layout,
   semantic host theme tokens + allowlisted Tailwind for `<agent-embed>`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

I18N: dict[str, dict[str, str]] = {
    "ru": {
        "tab_map": "Карта видео",
        "tab_plan": "Живой план",
        "saved_badge": "−{pct}% · {used}/{total} Vision",
        "filter_all": "Все",
        "filter_si": "[SI] Код",
        "filter_h": "[H] Теория",
        "filter_hsi": "[H+SI]",
        "timeline_hint": "Кликни на сегмент таймлайна",
        "vision_yes": "Vision ✓",
        "vision_no": "Только транскрипт · 0 vision",
        "btn_discuss_text": "Обсудить по тексту (0 vision)",
        "btn_peek_frame": "Посмотреть 1 кадр",
        "btn_explain_code": "Разобрать этот код",
        "btn_edit_step": "Изменить шаг",
        "btn_discuss_node": "Обсудить узел",
        "btn_hitl_done": "Готово, продолжай",
        "btn_approve_offline": "Одобрить (офлайн)",
        "btn_approve_live": "Одобрить план",
        "btn_guide": "Co-build (guide)",
        "btn_preview_show": "Показать кадр",
        "btn_preview_hide": "Скрыть кадр",
        "btn_transcript": "Транскрипт",
        "copied": "Скопировано — вставь в чат (Ctrl+V) ✓",
        "copy_manual": "Выделено — нажми Ctrl+C и вставь в чат",
        "copy_btn": "Копировать",
        "prompt_label": "Промпт",
        "prep_label": "Подготовка",
        "prep_none": "Не требуется ✓",
        "prep_pending": "{n} п. (есть офлайн)",
        "prep_done": "Выполнено ✓",
        "node_env": "Среда",
        "node_prep": "Подготовка",
        "node_verify": "Проверка",
        "status_extracted": "Анализ",
        "status_awaiting_approval": "Ждёт аппрува",
        "status_executing": "В работе",
        "status_approved": "В работе",
        "status_blocked_hitl": "Пауза HITL",
        "status_completed": "Готово",
        "status_explain": "Разбор",
        "status_audit": "Аудит QA",
        "st_done": "Выполнено",
        "st_pending": "Ожидает",
        "st_blocked": "Пауза HITL",
        "st_skipped": "Пропущено",
        "empty_plan": "План ещё не записан — после первичного анализа здесь появится интерактивный граф шагов и подготовки.",
        "amendments_title": "Правки плана",
        "log_title": "Журнал выполнения",
        "prompt_discuss_text": "Обсуди со мной [{type}] {time} («{title}») по транскрипту, без просмотра кадров (0 vision).",
        "prompt_peek_frame": "Посмотри 1 кадр {preview} ([{type}] {time} — «{title}») и подробно объясни схему.",
        "prompt_explain_code": "Разбери подробно код и команды из [{type}] {time} («{title}»).",
        "prompt_discuss_node": "Давай обсудим шаг плана «{title}» — объясни детали и возможные нюансы.",
        "prompt_edit_node": "Хочу изменить шаг плана «{title}»: ",
        "prompt_hitl_done": "Готово, выполнил подготовку / снял блокер по «{title}». Проверь и продолжай выполнение плана.",
        "prompt_approve_offline": "Одобряю план в офлайн-режиме (placeholder в .env), собирай проект и веди лог.",
        "prompt_guide": "Давай в режиме guide (co-build) пошагово соберём и разберём проект по плану.",
    },
    "en": {
        "tab_map": "Video Map",
        "tab_plan": "Live Plan",
        "saved_badge": "−{pct}% · {used}/{total} Vision",
        "filter_all": "All",
        "filter_si": "[SI] Code",
        "filter_h": "[H] Theory",
        "filter_hsi": "[H+SI]",
        "timeline_hint": "Click any timeline segment",
        "vision_yes": "Vision ✓",
        "vision_no": "Transcript only · 0 vision",
        "btn_discuss_text": "Discuss by text (0 vision)",
        "btn_peek_frame": "Inspect 1 frame",
        "btn_explain_code": "Explain this code",
        "btn_edit_step": "Revise step",
        "btn_discuss_node": "Discuss node",
        "btn_hitl_done": "Done, resume",
        "btn_approve_offline": "Approve (offline)",
        "btn_approve_live": "Approve plan",
        "btn_guide": "Co-build (guide)",
        "btn_preview_show": "Show frame",
        "btn_preview_hide": "Hide frame",
        "btn_transcript": "Transcript",
        "copied": "Copied — paste in chat (Ctrl+V) ✓",
        "copy_manual": "Selected — press Ctrl+C, then paste in chat",
        "copy_btn": "Copy",
        "prompt_label": "Prompt",
        "prep_label": "Human Prep",
        "prep_none": "None required ✓",
        "prep_pending": "{n} item(s) · offline ok",
        "prep_done": "Ready ✓",
        "node_env": "Preflight",
        "node_prep": "Human Prep",
        "node_verify": "Verify",
        "status_extracted": "Analyzed",
        "status_awaiting_approval": "Awaiting Approval",
        "status_executing": "Executing",
        "status_approved": "Executing",
        "status_blocked_hitl": "HITL Paused",
        "status_completed": "Completed",
        "status_explain": "Explain",
        "status_audit": "QA Audit",
        "st_done": "Done",
        "st_pending": "Pending",
        "st_blocked": "HITL Blocked",
        "st_skipped": "Skipped",
        "empty_plan": "Plan not drafted yet — after primary analysis, the interactive step & HITL graph will appear here.",
        "amendments_title": "Plan Amendments",
        "log_title": "Execution Log",
        "prompt_discuss_text": "Discuss [{type}] {time} ({title}) using transcript only (0 vision tokens).",
        "prompt_peek_frame": "Inspect 1 frame {preview} ([{type}] {time} — {title}) and explain the visual.",
        "prompt_explain_code": "Walk me through the code and commands in [{type}] {time} ({title}).",
        "prompt_discuss_node": "Let's discuss plan step '{title}' — explain how it works and trade-offs.",
        "prompt_edit_node": "Please revise plan step '{title}': ",
        "prompt_hitl_done": "Done with human action for '{title}'. Please verify and resume the plan.",
        "prompt_approve_offline": "Approve plan in offline/placeholder mode and start logged execution.",
        "prompt_guide": "Let's co-build this step-by-step in guide mode.",
    },
    "zh": {
        "tab_map": "视频地图",
        "tab_plan": "动态计划",
        "saved_badge": "−{pct}% · {used}/{total} Vision",
        "filter_all": "全部",
        "filter_si": "[SI] 代码",
        "filter_h": "[H] 理论",
        "filter_hsi": "[H+SI]",
        "timeline_hint": "点击时间轴上的任意片段",
        "vision_yes": "已视觉解析 ✓",
        "vision_no": "仅字幕摘要 · 0 视觉 Token",
        "btn_discuss_text": "按字幕讨论 (0 vision)",
        "btn_peek_frame": "查看 1 帧画面",
        "btn_explain_code": "讲解此段代码",
        "btn_edit_step": "修改此步骤",
        "btn_discuss_node": "讨论此节点",
        "btn_hitl_done": "已完成，继续",
        "btn_approve_offline": "批准（离线模式）",
        "btn_approve_live": "批准计划",
        "btn_guide": "结对教学 (guide)",
        "btn_preview_show": "查看截图",
        "btn_preview_hide": "收起截图",
        "btn_transcript": "字幕摘录",
        "copied": "已复制 — 请在聊天中粘贴 (Ctrl+V) ✓",
        "copy_manual": "已选中 — 按 Ctrl+C 复制后粘贴到聊天",
        "copy_btn": "复制",
        "prompt_label": "提示词",
        "prep_label": "人工准备",
        "prep_none": "无需准备 ✓",
        "prep_pending": "{n} 项（可离线）",
        "prep_done": "已就绪 ✓",
        "node_env": "环境检查",
        "node_prep": "人工准备",
        "node_verify": "验证",
        "status_extracted": "已分析",
        "status_awaiting_approval": "待批准",
        "status_executing": "执行中",
        "status_approved": "执行中",
        "status_blocked_hitl": "HITL 暂停",
        "status_completed": "已完成",
        "status_explain": "讲解模式",
        "status_audit": "质检",
        "st_done": "已完成",
        "st_pending": "待执行",
        "st_blocked": "等待人工",
        "st_skipped": "已跳过",
        "empty_plan": "计划尚未生成 — 完成初步分析后，这里将显示交互式步骤与 HITL 流程图。",
        "amendments_title": "计划变更",
        "log_title": "执行日志",
        "prompt_discuss_text": "请仅根据字幕与我讨论 [{type}] {time}（{title}），不要消耗视觉 Token。",
        "prompt_peek_frame": "请查看 1 帧 {preview}（[{type}] {time} — {title}）并讲解画面架构。",
        "prompt_explain_code": "请详细讲解 [{type}] {time}（{title}）中的代码和命令。",
        "prompt_discuss_node": "请讲解计划步骤「{title}」的实现细节。",
        "prompt_edit_node": "我想修改计划步骤「{title}」：",
        "prompt_hitl_done": "我已完成「{title}」所需的人工准备，请验证并继续执行计划。",
        "prompt_approve_offline": "批准计划（使用离线占位符 .env），开始按日志执行。",
        "prompt_guide": "请进入 guide 结对模式，分步骤带我一起实现。",
    },
}


def _fmt_mmss(sec: float) -> str:
    total = max(0, int(round(sec)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def _rel_asset_path(raw_path: str | None, out_dir: Path) -> str | None:
    if not raw_path:
        return None
    p = Path(raw_path)
    try:
        return p.resolve().relative_to(out_dir.resolve()).as_posix()
    except ValueError:
        # Fallback: extract relative tail starting at frames/ or previews/
        norm = raw_path.replace("\\", "/")
        for marker in ("frames/", "previews/"):
            idx = norm.rfind(marker)
            if idx != -1:
                return norm[idx:]
        return norm


def parse_plan_markdown(plan_path: Path | None) -> dict[str, Any]:
    """Parse Living Plan sections (Human Prerequisites, Checkboxed Steps, Amendments, Log)."""
    parsed: dict[str, Any] = {
        "exists": False,
        "human_prep": [],
        "steps": [],
        "amendments": [],
        "log": [],
    }
    if not plan_path or not plan_path.exists():
        return parsed

    raw = plan_path.read_text(encoding="utf-8", errors="ignore")
    parsed["exists"] = True

    sections: dict[str, list[str]] = {}
    current = "_top"
    for line in raw.splitlines():
        m = re.match(r"^##\s+(?:\d+\.\s*)?(.+?)\s*$", line)
        if m:
            current = m.group(1).strip().lower()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)

    def _find_sec(*keywords: str) -> list[str]:
        for name, lines in sections.items():
            if any(k in name for k in keywords):
                return lines
        return []

    # Parse Human Prerequisites markdown table
    for line in _find_sec("human prereq", "подготов"):
        s = line.strip()
        if not s.startswith("|") or ":---" in s or "Prerequisite" in s or "Why Needed" in s:
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if len(cols) >= 4:
            st_raw = cols[3].lower()
            if "[x]" in st_raw or "done" in st_raw or "готов" in st_raw:
                st = "done"
            elif "skip" in st_raw or "пропущ" in st_raw:
                st = "skipped"
            elif "[!]" in st_raw or "block" in st_raw:
                st = "blocked"
            else:
                st = "pending"
            parsed["human_prep"].append(
                {
                    "id": cols[0],
                    "task": re.sub(r"`([^`]+)`", r"\1", cols[1]),
                    "why": cols[2],
                    "status": st,
                    "fallback": cols[4] if len(cols) >= 5 else "",
                }
            )

    # Parse checkboxed Living Execution Plan steps (or numbered steps fallback)
    step_lines = _find_sec("living execution", "execution steps", "ordered execution", "план выполнения")
    has_checkboxes = any(re.match(r"^\s*-\s+\[[ xX!]\]\s+", l) for l in step_lines)
    step_idx = 0
    for line in step_lines:
        cb = re.match(r"^\s*-\s+\[([ xX!])\]\s+(.+)$", line)
        if cb:
            step_idx += 1
            mark = cb.group(1).lower()
            body = cb.group(2).strip()
            status = "done" if mark == "x" else ("blocked" if mark == "!" else "pending")
            clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", body)
            parts = re.split(r"(?::\s+|\s+[—–-]\s+|\s*[—–]\s*)", clean, maxsplit=1)
            title = parts[0].strip()[:60]
            detail = parts[1].strip() if len(parts) > 1 else clean
            parsed["steps"].append(
                {"id": f"step-{step_idx}", "title": title, "detail": detail, "status": status}
            )
        elif not has_checkboxes:
            num = re.match(r"^\s*(\d+)\.\s+(.+)$", line)
            if num:
                step_idx += 1
                clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", num.group(2).strip())
                parts = re.split(r"(?::\s+|\s+[—–-]\s+|\s*[—–]\s*)", clean, maxsplit=1)
                parsed["steps"].append(
                    {
                        "id": f"step-{step_idx}",
                        "title": parts[0].strip()[:60],
                        "detail": parts[1].strip() if len(parts) > 1 else clean,
                        "status": "pending",
                    }
                )

    # Parse Amendments & Execution Log bullets
    for target_key, kws in (("amendments", ("amendment", "правк")), ("log", ("execution log", "журнал", "лог"))):
        for line in _find_sec(*kws):
            m = re.match(r"^\s*-\s+(.+)$", line)
            if m:
                txt = m.group(1).strip()
                if txt.startswith("*(") and txt.endswith(")*"):
                    continue
                parsed[target_key].append(re.sub(r"\*\*([^*]+)\*\*", r"\1", txt))

    return parsed


def build_view_model(
    manifest_path: Path,
    out_dir: Path,
    plan_path: Path | None,
    notes_path: Path | None,
    state_path: Path | None,
    lang: str,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    notes: dict[str, Any] = {}
    if notes_path and notes_path.exists():
        try:
            notes = json.loads(notes_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            notes = {}

    state: dict[str, Any] = {}
    if state_path and state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            state = {}

    effective_lang = (notes.get("lang") or lang or manifest.get("ui_lang") or "en").lower()[:2]
    if effective_lang not in I18N:
        effective_lang = "en"
    tr = I18N[effective_lang]

    plan = parse_plan_markdown(plan_path)
    note_segs = notes.get("segments") if isinstance(notes.get("segments"), dict) else {}

    # Support both v3 timeline[] and v2 frames[] fallback
    raw_timeline = manifest.get("timeline")
    if not raw_timeline:
        raw_timeline = [
            {
                "id": f"seg-{idx:02d}",
                "type": fr.get("type", "si"),
                "start_sec": fr.get("start_sec", fr.get("timestamp_sec", 0)),
                "end_sec": fr.get("end_sec", fr.get("timestamp_sec", 0) + 1),
                "vision_inspected": True,
                "frame": fr.get("file"),
                "previews": [fr.get("file")] if fr.get("file") else [],
                "auto_title": fr.get("filename", f"Frame {idx}"),
                "auto_summary": " ".join(fr.get("transcript_excerpt", [])[:2]),
                "transcript_excerpt": fr.get("transcript_excerpt", []),
            }
            for idx, fr in enumerate(manifest.get("frames", []), start=1)
        ]

    segments: list[dict[str, Any]] = []
    for seg in raw_timeline:
        sid = seg.get("id", f"seg-{len(segments) + 1:02d}")
        override = note_segs.get(sid) or {}
        ftype = seg.get("type", "h")
        start_s = int(seg.get("start_sec", 0))
        end_s = max(start_s + 1, int(seg.get("end_sec", start_s + 1)))
        time_str = f"{_fmt_mmss(start_s)} – {_fmt_mmss(end_s)}"

        title = override.get("title") or seg.get("auto_title") or f"[{ftype.upper()}] {time_str}"
        short = override.get("short") or (title[:18].rstrip(" ,;:-") + ("…" if len(title) > 18 else ""))
        summary = override.get("summary") or seg.get("auto_summary") or ""
        tags = override.get("tags") or ([f"[{ftype.upper()}]"] if not seg.get("frame") else [Path(seg["frame"]).name])

        previews_rel = [_rel_asset_path(p, out_dir) for p in (seg.get("previews") or []) if p]
        frame_rel = _rel_asset_path(seg.get("frame"), out_dir)

        segments.append(
            {
                "id": sid,
                "type": ftype,
                "start": start_s,
                "end": end_s,
                "time": time_str,
                "short": short,
                "title": title,
                "summary": summary,
                "tags": tags[:5],
                "vision": bool(seg.get("vision_inspected")),
                "frame": frame_rel,
                "previews": [p for p in previews_rel if p],
                "transcript": (seg.get("transcript_excerpt") or [])[:12],
            }
        )

    stats = manifest.get("stats") or {}
    env = manifest.get("environment") or {}
    tools = env.get("tools") or {}
    detected_tools = [k for k, v in tools.items() if v]
    goal = state.get("goal") or manifest.get("goal") or "build"
    status = state.get("status") or ("explain" if goal == "explain" else ("audit" if goal == "audit" else "extracted"))
    blocker = state.get("blocker")

    # Build Live Plan Graph nodes: Env -> Human Prep -> Plan Steps -> Verify
    graph_nodes: list[dict[str, Any]] = []
    graph_nodes.append(
        {
            "id": "node-env",
            "kind": "env",
            "label": tr["node_env"],
            "title": f"{env.get('os', 'OS')} · Py {env.get('python_version', '?')}",
            "status": "done",
            "detail": f"Detected: {', '.join(detected_tools) or 'none'}",
        }
    )

    prep_items = plan["human_prep"]
    pending_prep = [p for p in prep_items if p["status"] in ("pending", "blocked")]
    if prep_items:
        prep_status = "blocked" if any(p["status"] == "blocked" for p in prep_items) else (
            "pending" if pending_prep else "done"
        )
        prep_detail = " | ".join(f"{p['id']}: {p['task']}" for p in prep_items[:3])
    else:
        prep_status = "done"
        prep_detail = tr["prep_none"]

    graph_nodes.append(
        {
            "id": "node-prep",
            "kind": "human",
            "label": tr["node_prep"],
            "title": tr["prep_pending"].format(n=len(pending_prep)) if pending_prep else (
                tr["prep_done"] if prep_items else tr["prep_none"]
            ),
            "status": prep_status,
            "detail": prep_detail,
            "items": prep_items,
        }
    )

    for st in plan["steps"]:
        graph_nodes.append(
            {
                "id": st["id"],
                "kind": "step",
                "label": st["title"],
                "title": st["title"],
                "status": st["status"],
                "detail": st["detail"],
            }
        )

    if plan["steps"] and not any("verif" in s["title"].lower() or "провер" in s["title"].lower() for s in plan["steps"]):
        graph_nodes.append(
            {
                "id": "node-verify",
                "kind": "verify",
                "label": tr["node_verify"],
                "title": tr["node_verify"],
                "status": "done" if status == "completed" else "pending",
                "detail": "py_compile / imports / mocked pipeline checks",
            }
        )

    src_name = notes.get("title") or Path(str(manifest.get("source", "Video Skill"))).name
    if str(manifest.get("source", "")).startswith("http") and not notes.get("title"):
        src_name = f"Video Skill ({_fmt_mmss(manifest.get('duration_sec', 0))})"

    return {
        "lang": effective_lang,
        "i18n": tr,
        "title": src_name,
        "subtitle": notes.get("subtitle") or str(manifest.get("source", "")),
        "duration": max(1, int(round(float(manifest.get("duration_sec") or 1)))),
        "durationLabel": _fmt_mmss(manifest.get("duration_sec", 0)),
        "mode": manifest.get("mode", "si"),
        "goal": goal,
        "status": status,
        "statusLabel": tr.get(f"status_{status}", status),
        "blocker": blocker,
        "stats": {
            "sampled": int(stats.get("sampled_frames_total", 0)),
            "saved": int(stats.get("saved_total_frames", 0)),
            "reduction": stats.get("token_reduction_percent", 0),
        },
        "envSummary": f"{env.get('os', '')} · " + " ".join(f"{t} ✓" for t in detected_tools[:4]),
        "segments": segments,
        "planExists": plan["exists"],
        "humanPrep": prep_items,
        "graphNodes": graph_nodes,
        "amendments": plan["amendments"][-6:],
        "log": plan["log"][-8:],
    }


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _render_standalone_html(vm: dict[str, Any]) -> str:
    data_json = _safe_json_for_script(vm)
    title_esc = vm["title"].replace("<", "&lt;").replace(">", "&gt;")
    lang = vm["lang"]
    return f"""<!DOCTYPE html>
<html lang="{lang}" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc} — Video Skill Map</title>
  <style>
    :root {{
      --bg: #07080B;
      --bg-glow-1: rgba(139, 92, 246, 0.14);
      --bg-glow-2: rgba(56, 189, 248, 0.08);
      --glass: rgba(20, 22, 29, 0.72);
      --glass-strong: rgba(27, 30, 39, 0.86);
      --glass-hover: rgba(38, 42, 54, 0.82);
      --hairline: rgba(255, 255, 255, 0.09);
      --hairline-hi: rgba(255, 255, 255, 0.18);
      --specular: inset 0 1px 0 rgba(255, 255, 255, 0.09);
      --shadow: 0 20px 50px rgba(0, 0, 0, 0.52);
      --fg: #F5F5F7;
      --muted: #A1A1AA;
      --subtle: #71717A;
      --si: #A78BFA;
      --si-bg: rgba(139, 92, 246, 0.20);
      --si-border: rgba(167, 139, 250, 0.45);
      --hsi: #38BDF8;
      --hsi-bg: rgba(56, 189, 248, 0.14);
      --ok: #34D399;
      --ok-bg: rgba(52, 211, 153, 0.14);
      --warn: #FBBF24;
      --warn-bg: rgba(251, 191, 36, 0.14);
      --accent-btn: #F5F5F7;
      --accent-btn-fg: #090A0D;
      --font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", sans-serif;
      --mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }}
    [data-theme="light"] {{
      --bg: #F2F3F7;
      --bg-glow-1: rgba(124, 58, 237, 0.09);
      --bg-glow-2: rgba(14, 165, 233, 0.08);
      --glass: rgba(255, 255, 255, 0.76);
      --glass-strong: rgba(255, 255, 255, 0.92);
      --glass-hover: rgba(244, 245, 249, 0.96);
      --hairline: rgba(15, 23, 42, 0.09);
      --hairline-hi: rgba(15, 23, 42, 0.22);
      --specular: inset 0 1px 0 rgba(255, 255, 255, 0.9);
      --shadow: 0 16px 40px rgba(15, 23, 42, 0.08);
      --fg: #111827;
      --muted: #4B5563;
      --subtle: #6B7280;
      --si: #7C3AED;
      --si-bg: rgba(124, 58, 237, 0.12);
      --si-border: rgba(124, 58, 237, 0.35);
      --hsi: #0284C7;
      --hsi-bg: rgba(2, 132, 199, 0.12);
      --ok: #059669;
      --ok-bg: rgba(5, 150, 105, 0.11);
      --warn: #D97706;
      --warn-bg: rgba(217, 119, 6, 0.12);
      --accent-btn: #111827;
      --accent-btn-fg: #FFFFFF;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0; min-height: 100%;
      background:
        radial-gradient(900px 460px at 14% -8%, var(--bg-glow-1), transparent 60%),
        radial-gradient(760px 420px at 90% 4%, var(--bg-glow-2), transparent 58%),
        var(--bg);
      color: var(--fg);
      font-family: var(--font);
      font-size: 13px;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }}
    .wrap {{ max-width: 1040px; margin: 0 auto; padding: 24px 20px 40px; display: flex; flex-direction: column; gap: 16px; }}
    .glass {{
      background: var(--glass);
      backdrop-filter: blur(22px) saturate(140%);
      -webkit-backdrop-filter: blur(22px) saturate(140%);
      border: 1px solid var(--hairline);
      box-shadow: var(--specular), var(--shadow);
      border-radius: 18px;
    }}
    .topbar {{ padding: 14px 18px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }}
    .brand {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; }}
    .title-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
    .title {{ font-size: 16px; font-weight: 600; letter-spacing: -0.02em; margin: 0; }}
    .sub {{ font-size: 12px; color: var(--muted); font-family: var(--mono); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 520px; }}
    .pill {{
      display: inline-flex; align-items: center; gap: 5px;
      padding: 3px 10px; border-radius: 999px; font-size: 11.5px; font-family: var(--mono);
      border: 1px solid var(--hairline); background: var(--glass-strong); color: var(--muted);
    }}
    .pill-ok {{ border-color: rgba(52,211,153,0.35); background: var(--ok-bg); color: var(--ok); }}
    .pill-si {{ border-color: var(--si-border); background: var(--si-bg); color: var(--si); }}
    .pill-warn {{ border-color: rgba(251,191,36,0.38); background: var(--warn-bg); color: var(--warn); }}
    .seg-ctrl {{
      display: inline-flex; padding: 3px; border-radius: 12px;
      background: rgba(127, 127, 138, 0.14); border: 1px solid var(--hairline); gap: 2px;
    }}
    .seg-tab {{
      border: 0; background: transparent; color: var(--muted); font: inherit; font-size: 12px; font-weight: 500;
      padding: 6px 14px; border-radius: 9px; cursor: pointer; transition: all 140ms ease;
    }}
    .seg-tab.active {{ background: var(--glass-strong); color: var(--fg); box-shadow: var(--specular), 0 2px 8px rgba(0,0,0,0.22); }}
    .controls-right {{ display: flex; align-items: center; gap: 8px; }}
    .icon-btn {{
      width: 32px; height: 32px; border-radius: 10px; border: 1px solid var(--hairline);
      background: var(--glass-strong); color: var(--muted); cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
      transition: border-color 140ms, color 140ms;
    }}
    .icon-btn:hover {{ border-color: var(--hairline-hi); color: var(--fg); }}
    .panel {{ padding: 18px; display: flex; flex-direction: column; gap: 14px; }}
    .row-between {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
    .filters {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border-radius: 10px;
      border: 1px solid var(--hairline); background: var(--glass-strong); color: var(--fg);
      font: inherit; font-size: 12px; font-weight: 500; cursor: pointer; transition: all 130ms ease;
    }}
    .btn:hover {{ border-color: var(--hairline-hi); background: var(--glass-hover); }}
    .btn-primary {{ background: var(--accent-btn); color: var(--accent-btn-fg); border-color: transparent; font-weight: 600; }}
    .btn-primary:hover {{ opacity: 0.9; background: var(--accent-btn); }}
    .btn-warn {{ border-color: rgba(251,191,36,0.42); background: var(--warn-bg); color: var(--warn); }}
    .btn-sm {{ padding: 4px 10px; border-radius: 8px; font-size: 12px; }}
    .btn.active-flt {{ border-color: var(--si-border); background: var(--si-bg); color: var(--fg); }}
    .timeline-bar {{
      display: flex; width: 100%; height: 34px; padding: 3px; gap: 2px; border-radius: 12px;
      border: 1px solid var(--hairline); background: rgba(0, 0, 0, 0.24);
    }}
    [data-theme="light"] .timeline-bar {{ background: rgba(15, 23, 42, 0.05); }}
    .tl-seg {{
      border: 0; border-radius: 8px; height: 100%; cursor: pointer; transition: all 150ms ease; min-width: 6px;
    }}
    .tl-si {{ background: linear-gradient(180deg, rgba(167,139,250,0.88), rgba(139,92,246,0.68)); }}
    .tl-hsi {{ background: linear-gradient(180deg, rgba(56,189,248,0.62), rgba(56,189,248,0.36)); }}
    .tl-h {{ background: rgba(148, 163, 184, 0.26); }}
    .tl-seg:hover {{ filter: brightness(1.18); transform: scaleY(1.04); }}
    .tl-seg.active {{ box-shadow: 0 0 0 1.5px var(--fg); filter: brightness(1.22); }}
    .tl-seg.dim {{ opacity: 0.18; }}
    .strip {{ display: flex; gap: 6px; overflow-x: auto; padding-bottom: 4px; }}
    .chip {{
      flex: 0 0 auto; display: inline-flex; align-items: center; gap: 6px; padding: 6px 10px;
      border-radius: 10px; border: 1px solid var(--hairline); background: var(--glass-strong);
      color: var(--muted); font: inherit; font-size: 12px; cursor: pointer; transition: all 130ms ease;
    }}
    .chip:hover {{ color: var(--fg); border-color: var(--hairline-hi); }}
    .chip.active {{ color: var(--fg); border-color: var(--si-border); background: var(--si-bg); }}
    .dot {{ width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }}
    .inspector {{
      padding: 16px; border-radius: 14px; border: 1px solid var(--hairline);
      background: var(--glass-strong); box-shadow: var(--specular); display: flex; flex-direction: column; gap: 10px;
    }}
    .tags {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .tag {{ padding: 2px 8px; border-radius: 7px; font-family: var(--mono); font-size: 11.5px; background: rgba(127,127,140,0.14); border: 1px solid var(--hairline); }}
    .preview-box {{ display: none; gap: 10px; flex-wrap: wrap; padding-top: 6px; }}
    .preview-box.open {{ display: flex; }}
    .preview-box img {{ max-width: 100%; max-height: 360px; border-radius: 12px; border: 1px solid var(--hairline); box-shadow: 0 10px 28px rgba(0,0,0,0.4); }}
    .transcript-box {{
      display: none; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--hairline);
      background: rgba(0,0,0,0.22); font-family: var(--mono); font-size: 11.5px; color: var(--muted); white-space: pre-wrap;
    }}
    .transcript-box.open {{ display: block; }}
    .graph-row {{ display: flex; align-items: stretch; gap: 8px; overflow-x: auto; padding: 4px 2px 8px; }}
    .g-node {{
      min-width: 150px; max-width: 210px; flex: 0 0 auto; text-align: left; padding: 11px 12px;
      border-radius: 14px; border: 1px solid var(--hairline); background: var(--glass-strong);
      box-shadow: var(--specular); cursor: pointer; display: flex; flex-direction: column; gap: 5px; transition: all 140ms ease;
    }}
    .g-node:hover {{ border-color: var(--hairline-hi); transform: translateY(-1px); }}
    .g-node.active {{ border-color: var(--fg); background: var(--glass-hover); }}
    .g-node.st-done {{ border-color: rgba(52,211,153,0.4); }}
    .g-node.st-blocked {{ border-color: rgba(251,191,36,0.65); background: var(--warn-bg); }}
    .g-arrow {{ display: flex; align-items: center; color: var(--subtle); flex-shrink: 0; }}
    .two-col {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; }}
    .mini-list {{ margin: 0; padding-left: 16px; color: var(--muted); font-size: 12px; display: flex; flex-direction: column; gap: 4px; }}
    .toast {{ color: var(--ok); font-weight: 500; font-size: 12px; opacity: 0; transition: opacity 180ms; }}
    .toast.warn {{ color: var(--warn); }}
    .toast.show {{ opacity: 1; }}
    .prompt-bar {{
      display: flex; align-items: center; gap: 6px; padding-top: 6px;
    }}
    .prompt-lbl {{ font-size: 11px; font-family: var(--mono); color: var(--subtle); flex-shrink: 0; }}
    .prompt-input {{
      flex: 1; min-width: 0; padding: 5px 9px; border-radius: 8px;
      border: 1px solid var(--hairline); background: rgba(0, 0, 0, 0.22);
      color: var(--fg); font-family: var(--mono); font-size: 11.5px; outline: none;
    }}
    [data-theme="light"] .prompt-input {{ background: rgba(15, 23, 42, 0.05); }}
    .prompt-input:focus {{ border-color: var(--si-border); }}
    .footer {{ padding: 12px 18px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; color: var(--muted); font-size: 12px; }}
    .hidden {{ display: none !important; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="glass topbar">
      <div class="brand">
        <div class="title-row">
          <h1 class="title" id="h-title"></h1>
          <span class="pill pill-ok" id="h-saved"></span>
          <span class="pill" id="h-status"></span>
        </div>
        <div class="sub" id="h-sub"></div>
      </div>
      <div class="controls-right">
        <div class="seg-ctrl" role="tablist">
          <button id="tab-map" class="seg-tab active" role="tab"></button>
          <button id="tab-plan" class="seg-tab" role="tab"></button>
        </div>
        <button id="theme-btn" class="icon-btn" title="Toggle Dark / Light Glass" aria-label="Toggle theme">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>
        </button>
      </div>
    </header>

    <!-- VIEW 1: VIDEO MAP -->
    <section id="view-map" class="glass panel">
      <div class="row-between">
        <div class="filters" id="filters"></div>
        <span style="font-family:var(--mono);font-size:11.5px;color:var(--subtle);" id="tl-hint"></span>
      </div>
      <div>
        <div class="timeline-bar" id="timeline"></div>
        <div class="row-between" style="margin-top:4px;font-family:var(--mono);font-size:11px;color:var(--subtle);">
          <span>00:00</span><span id="tl-end"></span>
        </div>
      </div>
      <div class="strip" id="pills"></div>
      <div class="inspector">
        <div class="row-between">
          <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
            <span class="pill" id="ins-badge"></span>
            <span style="font-family:var(--mono);color:var(--muted);" id="ins-time"></span>
            <strong style="font-size:14px;" id="ins-title"></strong>
          </div>
          <span class="pill" id="ins-vision"></span>
        </div>
        <p style="margin:0;color:var(--muted);" id="ins-summary"></p>
        <div class="tags" id="ins-tags"></div>
        <div class="row-between" style="padding-top:8px;border-top:1px solid var(--hairline);">
          <div style="display:flex;flex-wrap:wrap;gap:8px;" id="ins-actions"></div>
          <span class="toast" id="toast-map"></span>
        </div>
        <div class="prompt-bar hidden" id="prompt-bar-map">
          <span class="prompt-lbl" id="prompt-lbl-map"></span>
          <input type="text" readonly class="prompt-input" id="prompt-in-map" aria-label="Prompt for chat" />
          <button type="button" class="btn btn-sm" id="prompt-copy-map"></button>
          <button type="button" class="btn btn-sm" id="prompt-close-map" aria-label="Close">×</button>
        </div>
        <div class="preview-box" id="ins-previews"></div>
        <pre class="transcript-box" id="ins-transcript"></pre>
      </div>
    </section>

    <!-- VIEW 2: LIVE PLAN GRAPH -->
    <section id="view-plan" class="glass panel hidden">
      <div id="plan-empty" class="hidden" style="color:var(--muted);padding:12px 4px;"></div>
      <div id="plan-body" style="display:flex;flex-direction:column;gap:14px;">
        <div class="graph-row" id="graph-row"></div>
        <div class="inspector" id="node-inspector">
          <div class="row-between">
            <div style="display:flex;align-items:center;gap:8px;">
              <span class="pill" id="ni-kind"></span>
              <strong style="font-size:14px;" id="ni-title"></strong>
            </div>
            <span class="pill" id="ni-status"></span>
          </div>
          <p style="margin:0;color:var(--muted);" id="ni-detail"></p>
          <div id="ni-prep-list" class="hidden"></div>
          <div class="row-between" style="padding-top:8px;border-top:1px solid var(--hairline);">
            <div style="display:flex;flex-wrap:wrap;gap:8px;" id="ni-actions"></div>
            <span class="toast" id="toast-plan"></span>
          </div>
          <div class="prompt-bar hidden" id="prompt-bar-plan">
            <span class="prompt-lbl" id="prompt-lbl-plan"></span>
            <input type="text" readonly class="prompt-input" id="prompt-in-plan" aria-label="Prompt for chat" />
            <button type="button" class="btn btn-sm" id="prompt-copy-plan"></button>
            <button type="button" class="btn btn-sm" id="prompt-close-plan" aria-label="Close">×</button>
          </div>
        </div>
        <div class="two-col" id="plan-logs"></div>
      </div>
    </section>

    <footer class="glass footer">
      <div style="display:flex;flex-wrap:wrap;gap:14px;align-items:center;">
        <span id="f-prep"></span>
        <span style="font-family:var(--mono);" id="f-env"></span>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px;" id="f-actions"></div>
    </footer>
  </div>

  <script>
    const DATA = {data_json};
    const T = DATA.i18n;
    let activeTab = "map";
    let activeFilter = "all";
    let activeSegId = (DATA.segments.find(s => !s.vision) || DATA.segments[0] || {{}}).id || "";
    let activeNodeId = (DATA.graphNodes.find(n => n.status === "blocked") || DATA.graphNodes.find(n => n.status === "pending") || DATA.graphNodes[0] || {{}}).id || "";
    let showPreview = false;
    let showTranscript = false;

    function fmt(tpl, vars) {{
      return tpl.replace(/\\{{(\\w+)\\}}/g, (_, k) => vars[k] ?? "");
    }}
    function esc(s) {{
      return String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
    }}
    const isMac = /Mac|iPhone|iPad/i.test(navigator.platform || navigator.userAgent || "");
    const toastTimers = {{}};
    function keyHint(msg) {{
      return isMac ? msg.replace(/Ctrl\\+/g, "⌘") : msg;
    }}
    function hidePromptBar(scope) {{
      const bar = document.getElementById("prompt-bar-" + scope);
      if (bar) bar.classList.add("hidden");
    }}
    function showToast(toastId, ok) {{
      const el = document.getElementById(toastId);
      if (!el) return;
      clearTimeout(toastTimers[toastId]);
      el.textContent = keyHint(ok ? T.copied : T.copy_manual);
      el.classList.toggle("warn", !ok);
      el.classList.add("show");
      toastTimers[toastId] = setTimeout(() => el.classList.remove("show"), ok ? 2600 : 6000);
    }}
    function copyPrompt(text, toastId) {{
      const scope = toastId === "toast-plan" ? "plan" : "map";
      const bar = document.getElementById("prompt-bar-" + scope);
      const inp = document.getElementById("prompt-in-" + scope);
      if (bar && inp) {{
        inp.value = text;
        bar.classList.remove("hidden");
        inp.focus({{ preventScroll: true }});
        inp.select();
        try {{ inp.setSelectionRange(0, text.length); }} catch (_) {{}}
      }}
      let legacyOk = false;
      try {{ legacyOk = document.execCommand("copy") === true; }} catch (_) {{ legacyOk = false; }}
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {{
        navigator.clipboard.writeText(text).then(
          () => showToast(toastId, true),
          () => showToast(toastId, legacyOk)
        );
      }} else {{
        showToast(toastId, legacyOk);
      }}
    }}
    function initPromptBars() {{
      ["map", "plan"].forEach(scope => {{
        const lbl = document.getElementById("prompt-lbl-" + scope);
        const inp = document.getElementById("prompt-in-" + scope);
        const copyBtn = document.getElementById("prompt-copy-" + scope);
        const closeBtn = document.getElementById("prompt-close-" + scope);
        if (lbl) lbl.textContent = T.prompt_label + ":";
        if (copyBtn) {{
          copyBtn.textContent = T.copy_btn;
          copyBtn.onclick = () => inp && copyPrompt(inp.value, "toast-" + scope);
        }}
        if (closeBtn) closeBtn.onclick = () => hidePromptBar(scope);
        if (inp) {{
          inp.onclick = () => {{ inp.select(); try {{ inp.setSelectionRange(0, inp.value.length); }} catch (_) {{}} }};
        }}
      }});
    }}
    function setTab(tab) {{
      activeTab = tab;
      document.getElementById("tab-map").classList.toggle("active", tab === "map");
      document.getElementById("tab-plan").classList.toggle("active", tab === "plan");
      document.getElementById("view-map").classList.toggle("hidden", tab !== "map");
      document.getElementById("view-plan").classList.toggle("hidden", tab !== "plan");
    }}

    function renderHeaderAndFooter() {{
      document.getElementById("h-title").textContent = DATA.title;
      document.getElementById("h-sub").textContent = DATA.subtitle;
      document.getElementById("h-saved").textContent = fmt(T.saved_badge, {{
        pct: DATA.stats.reduction, used: DATA.stats.saved, total: DATA.stats.sampled
      }});
      const stEl = document.getElementById("h-status");
      stEl.textContent = DATA.statusLabel;
      stEl.className = "pill " + (DATA.status === "blocked_hitl" ? "pill-warn" : DATA.status === "completed" ? "pill-ok" : "pill-si");
      document.getElementById("tab-map").textContent = `${{T.tab_map}} (${{DATA.segments.length}})`;
      document.getElementById("tab-plan").textContent = `${{T.tab_plan}} (${{DATA.graphNodes.length}})`;
      document.getElementById("tl-hint").textContent = T.timeline_hint;
      document.getElementById("tl-end").textContent = DATA.durationLabel;

      const pendingPrep = (DATA.humanPrep || []).filter(p => p.status === "pending" || p.status === "blocked").length;
      const prepText = pendingPrep > 0 ? fmt(T.prep_pending, {{ n: pendingPrep }}) : (DATA.humanPrep.length ? T.prep_done : T.prep_none);
      document.getElementById("f-prep").innerHTML = `<strong style="color:var(--fg)">${{esc(T.prep_label)}}:</strong> <span style="color:${{pendingPrep ? 'var(--warn)' : 'var(--ok)'}}">${{esc(prepText)}}</span>`;
      document.getElementById("f-env").textContent = DATA.envSummary;

      const fa = document.getElementById("f-actions");
      fa.innerHTML = "";
      [
        [T.btn_approve_offline, T.prompt_approve_offline],
        [T.btn_guide, T.prompt_guide]
      ].forEach(([label, prompt]) => {{
        const b = document.createElement("button");
        b.className = "btn btn-sm";
        b.textContent = label;
        b.onclick = () => copyPrompt(prompt, activeTab === "map" ? "toast-map" : "toast-plan");
        fa.appendChild(b);
      }});
    }}

    function renderMap() {{
      const counts = {{
        all: DATA.segments.length,
        si: DATA.segments.filter(s => s.type === "si").length,
        h: DATA.segments.filter(s => s.type === "h").length,
        "h+si": DATA.segments.filter(s => s.type === "h+si").length
      }};
      const fltEl = document.getElementById("filters");
      fltEl.innerHTML = "";
      [["all", T.filter_all], ["si", T.filter_si], ["h", T.filter_h], ["h+si", T.filter_hsi]].forEach(([k, lbl]) => {{
        if (k !== "all" && counts[k] === 0) return;
        const b = document.createElement("button");
        b.className = "btn btn-sm" + (activeFilter === k ? " active-flt" : "");
        b.textContent = `${{lbl}} (${{counts[k]}})`;
        b.onclick = () => {{ activeFilter = k; hidePromptBar("map"); renderMap(); }};
        fltEl.appendChild(b);
      }});

      const vis = activeFilter === "all" ? DATA.segments : DATA.segments.filter(s => s.type === activeFilter);
      if (vis.length && !vis.some(s => s.id === activeSegId)) activeSegId = vis[0].id;

      const tl = document.getElementById("timeline");
      tl.innerHTML = "";
      DATA.segments.forEach(s => {{
        const b = document.createElement("button");
        const pct = Math.max(3, ((s.end - s.start) / DATA.duration) * 100);
        const cls = s.type === "si" ? "tl-si" : s.type === "h+si" ? "tl-hsi" : "tl-h";
        b.className = `tl-seg ${{cls}}` + (s.id === activeSegId ? " active" : "") + (activeFilter !== "all" && s.type !== activeFilter ? " dim" : "");
        b.style.width = `${{pct.toFixed(2)}}%`;
        b.title = `[${{s.type.toUpperCase()}}] ${{s.time}} — ${{s.title}}`;
        b.onclick = () => {{ activeSegId = s.id; showPreview = false; showTranscript = false; hidePromptBar("map"); renderMap(); }};
        tl.appendChild(b);
      }});

      const pills = document.getElementById("pills");
      pills.innerHTML = "";
      vis.forEach(s => {{
        const b = document.createElement("button");
        b.className = "chip" + (s.id === activeSegId ? " active" : "");
        const dotColor = s.type === "si" ? "var(--si)" : s.type === "h+si" ? "var(--hsi)" : "var(--subtle)";
        b.innerHTML = `<span class="dot" style="background:${{dotColor}}"></span><span style="font-family:var(--mono)">${{esc(s.time.split(" ")[0])}}</span><span>${{esc(s.short)}}</span>`;
        b.onclick = () => {{ activeSegId = s.id; showPreview = false; showTranscript = false; hidePromptBar("map"); renderMap(); }};
        pills.appendChild(b);
      }});

      const seg = DATA.segments.find(s => s.id === activeSegId) || DATA.segments[0];
      if (!seg) return;
      const badge = document.getElementById("ins-badge");
      badge.textContent = `[${{seg.type.toUpperCase()}}]`;
      badge.className = "pill " + (seg.type === "si" ? "pill-si" : "");
      document.getElementById("ins-time").textContent = seg.time;
      document.getElementById("ins-title").textContent = seg.title;
      document.getElementById("ins-summary").textContent = seg.summary || "—";

      const vEl = document.getElementById("ins-vision");
      vEl.textContent = seg.vision ? `${{T.vision_yes}}${{seg.frame ? " · " + seg.frame : ""}}` : T.vision_no;
      vEl.className = "pill " + (seg.vision ? "pill-ok" : "");

      const tagsEl = document.getElementById("ins-tags");
      tagsEl.innerHTML = (seg.tags || []).map(t => `<span class="tag">${{esc(t)}}</span>`).join("");

      const acts = document.getElementById("ins-actions");
      acts.innerHTML = "";
      if (seg.vision) {{
        const b1 = document.createElement("button");
        b1.className = "btn btn-primary";
        b1.textContent = T.btn_explain_code;
        b1.onclick = () => copyPrompt(fmt(T.prompt_explain_code, {{ type: seg.type.toUpperCase(), time: seg.time, title: seg.title }}), "toast-map");
        acts.appendChild(b1);
      }} else {{
        const b1 = document.createElement("button");
        b1.className = "btn btn-primary";
        b1.textContent = T.btn_discuss_text;
        b1.onclick = () => copyPrompt(fmt(T.prompt_discuss_text, {{ type: seg.type.toUpperCase(), time: seg.time, title: seg.title }}), "toast-map");
        acts.appendChild(b1);
        if (seg.previews && seg.previews.length) {{
          const b2 = document.createElement("button");
          b2.className = "btn btn-warn";
          b2.textContent = `${{T.btn_peek_frame}} (${{seg.previews[0]}})`;
          b2.onclick = () => copyPrompt(fmt(T.prompt_peek_frame, {{ preview: seg.previews[0], type: seg.type.toUpperCase(), time: seg.time, title: seg.title }}), "toast-map");
          acts.appendChild(b2);
        }}
      }}
      if (seg.previews && seg.previews.length) {{
        const bp = document.createElement("button");
        bp.className = "btn";
        bp.textContent = showPreview ? T.btn_preview_hide : T.btn_preview_show;
        bp.onclick = () => {{ showPreview = !showPreview; renderMap(); }};
        acts.appendChild(bp);
      }}
      if (seg.transcript && seg.transcript.length) {{
        const bt = document.createElement("button");
        bt.className = "btn";
        bt.textContent = T.btn_transcript;
        bt.onclick = () => {{ showTranscript = !showTranscript; renderMap(); }};
        acts.appendChild(bt);
      }}

      const pBox = document.getElementById("ins-previews");
      pBox.className = "preview-box" + (showPreview ? " open" : "");
      pBox.innerHTML = showPreview ? (seg.previews || []).map(src => `<img src="${{esc(src)}}" alt="${{esc(seg.title)}}" loading="lazy" />`).join("") : "";

      const tBox = document.getElementById("ins-transcript");
      tBox.className = "transcript-box" + (showTranscript ? " open" : "");
      tBox.textContent = showTranscript ? (seg.transcript || []).join("\\n") : "";
    }}

    function renderPlan() {{
      const emptyEl = document.getElementById("plan-empty");
      const bodyEl = document.getElementById("plan-body");
      if (!DATA.planExists && DATA.graphNodes.length <= 2) {{
        emptyEl.textContent = T.empty_plan;
        emptyEl.classList.remove("hidden");
      }} else {{
        emptyEl.classList.add("hidden");
      }}

      const row = document.getElementById("graph-row");
      row.innerHTML = "";
      DATA.graphNodes.forEach((n, idx) => {{
        const card = document.createElement("button");
        card.className = `g-node st-${{n.status}}` + (n.id === activeNodeId ? " active" : "");
        const dotColor = n.status === "done" ? "var(--ok)" : n.status === "blocked" ? "var(--warn)" : "var(--subtle)";
        card.innerHTML = `
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
            <span style="font-family:var(--mono);font-size:10.5px;text-transform:uppercase;color:var(--subtle);">${{esc(n.kind)}}</span>
            <span class="dot" style="background:${{dotColor}}"></span>
          </div>
          <div style="font-weight:600;font-size:12.5px;color:var(--fg);">${{esc(n.label)}}</div>
          <div style="font-size:11.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${{esc(T["st_" + n.status] || n.status)}}</div>
        `;
        card.onclick = () => {{ activeNodeId = n.id; hidePromptBar("plan"); renderPlan(); }};
        row.appendChild(card);
        if (idx < DATA.graphNodes.length - 1) {{
          const arr = document.createElement("div");
          arr.className = "g-arrow";
          arr.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M5 12h14m-5-5 5 5-5 5"/></svg>`;
          row.appendChild(arr);
        }}
      }});

      const node = DATA.graphNodes.find(n => n.id === activeNodeId) || DATA.graphNodes[0];
      if (!node) return;
      document.getElementById("ni-kind").textContent = node.kind.toUpperCase();
      document.getElementById("ni-title").textContent = node.title;
      const ns = document.getElementById("ni-status");
      ns.textContent = T["st_" + node.status] || node.status;
      ns.className = "pill " + (node.status === "done" ? "pill-ok" : node.status === "blocked" ? "pill-warn" : "");
      document.getElementById("ni-detail").textContent = node.detail || "";

      const prepBox = document.getElementById("ni-prep-list");
      if (node.kind === "human" && node.items && node.items.length) {{
        prepBox.classList.remove("hidden");
        prepBox.innerHTML = `<ul class="mini-list">` + node.items.map(p =>
          `<li><strong>${{esc(p.id)}}</strong> (${{esc(T["st_" + p.status] || p.status)}}): ${{esc(p.task)}}${{p.fallback ? " — <em>" + esc(p.fallback) + "</em>" : ""}}</li>`
        ).join("") + `</ul>`;
      }} else {{
        prepBox.classList.add("hidden");
      }}

      const acts = document.getElementById("ni-actions");
      acts.innerHTML = "";
      if (node.status === "blocked" || (node.kind === "human" && node.status === "pending")) {{
        const bh = document.createElement("button");
        bh.className = "btn btn-primary";
        bh.textContent = T.btn_hitl_done;
        bh.onclick = () => copyPrompt(fmt(T.prompt_hitl_done, {{ title: node.title }}), "toast-plan");
        acts.appendChild(bh);
      }}
      const bd = document.createElement("button");
      bd.className = "btn";
      bd.textContent = T.btn_discuss_node;
      bd.onclick = () => copyPrompt(fmt(T.prompt_discuss_node, {{ title: node.title }}), "toast-plan");
      acts.appendChild(bd);

      const be = document.createElement("button");
      be.className = "btn";
      be.textContent = T.btn_edit_step;
      be.onclick = () => copyPrompt(fmt(T.prompt_edit_node, {{ title: node.title }}), "toast-plan");
      acts.appendChild(be);

      const logs = document.getElementById("plan-logs");
      logs.innerHTML = "";
      if (DATA.amendments.length) {{
        logs.innerHTML += `<div class="inspector"><strong style="font-size:12.5px;">${{esc(T.amendments_title)}}</strong><ul class="mini-list">${{DATA.amendments.map(x => `<li>${{esc(x)}}</li>`).join("")}}</ul></div>`;
      }}
      if (DATA.log.length) {{
        logs.innerHTML += `<div class="inspector"><strong style="font-size:12.5px;">${{esc(T.log_title)}}</strong><ul class="mini-list">${{DATA.log.map(x => `<li>${{esc(x)}}</li>`).join("")}}</ul></div>`;
      }}
    }}

    document.getElementById("tab-map").onclick = () => setTab("map");
    document.getElementById("tab-plan").onclick = () => setTab("plan");
    document.getElementById("theme-btn").onclick = () => {{
      const root = document.documentElement;
      root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    }};

    initPromptBars();
    renderHeaderAndFooter();
    renderMap();
    renderPlan();
  </script>
</body>
</html>
"""


def _render_antigravity_inline_html(vm: dict[str, Any]) -> str:
    """Compact Apple-glass inline widget (<= 435px) strictly following Antigravity generative_ui rules."""
    inline_i18n_keys = (
        "tab_map", "tab_plan", "saved_badge", "filter_all", "filter_si", "filter_h", "filter_hsi",
        "vision_yes", "vision_no", "btn_discuss_text", "btn_peek_frame", "btn_explain_code",
        "btn_edit_step", "btn_discuss_node", "btn_hitl_done", "btn_approve_offline", "btn_guide",
        "copied", "copy_manual", "copy_btn", "prompt_label", "prep_label", "prep_none", "prep_pending", "prep_done", "empty_plan",
        "st_done", "st_pending", "st_blocked", "st_skipped",
        "prompt_discuss_text", "prompt_peek_frame", "prompt_explain_code",
        "prompt_discuss_node", "prompt_edit_node", "prompt_hitl_done",
        "prompt_approve_offline", "prompt_guide",
    )
    compact_vm = {
        "title": vm["title"],
        "duration": vm["duration"],
        "durationLabel": vm["durationLabel"],
        "stats": vm["stats"],
        "envSummary": vm["envSummary"],
        "i18n": {k: vm["i18n"][k] for k in inline_i18n_keys if k in vm["i18n"]},
        "humanPrep": [{"status": p["status"]} for p in vm["humanPrep"]],
        "segments": [
            {
                "id": s["id"], "type": s["type"], "start": s["start"], "end": s["end"],
                "time": s["time"], "short": s["short"], "title": s["title"], "summary": s["summary"],
                "tags": s["tags"], "vision": s["vision"], "frame": s["frame"], "previews": s["previews"][:1],
            }
            for s in vm["segments"]
        ],
        "graphNodes": [
            {k: n[k] for k in ("id", "kind", "label", "title", "status", "detail") if k in n}
            for n in vm["graphNodes"]
        ],
    }
    data_json = json.dumps(compact_vm, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    lang = vm["lang"]
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
</head>
<body class="bg-transparent text-[var(--foreground)] antialiased p-0 m-0">
  <div class="py-1.5 space-y-2.5 min-w-0 text-xs">
    <!-- Top bar: title + glass segmented switcher -->
    <div class="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-[var(--card-border)]">
      <div class="flex flex-wrap items-center gap-2 min-w-0">
        <span id="h-title" class="font-semibold text-sm tracking-tight text-[var(--foreground)] truncate"></span>
        <span id="h-saved" class="px-2 py-0.5 rounded-full font-mono border border-[var(--success)]/45 bg-[var(--success)]/10 text-[var(--success)]"></span>
      </div>
      <div class="inline-flex p-0.5 rounded-xl bg-[var(--secondary)]/80 border border-[var(--border)] backdrop-blur-md">
        <button id="tab-map" class="px-2.5 py-1 rounded-lg font-medium cursor-pointer transition-all"></button>
        <button id="tab-plan" class="px-2.5 py-1 rounded-lg font-medium cursor-pointer transition-all"></button>
      </div>
    </div>

    <!-- VIEW 1: VIDEO MAP -->
    <div id="view-map" class="space-y-2.5">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div id="filters" class="flex items-center gap-1 overflow-x-auto whitespace-nowrap"></div>
        <span id="tl-time-span" class="font-mono text-[var(--muted-foreground)]"></span>
      </div>
      <div id="timeline" class="flex w-full h-7 p-0.5 gap-0.5 rounded-xl border border-[var(--border)] bg-[var(--card)]/70 backdrop-blur-md shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]"></div>
      <div id="pills" class="flex items-center gap-1.5 overflow-x-auto whitespace-nowrap"></div>
      <div class="p-3 rounded-2xl border border-[var(--border)] bg-[var(--card)]/80 backdrop-blur-md shadow-[inset_0_1px_0_rgba(255,255,255,0.08)] space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2 min-w-0">
            <span id="ins-badge" class="px-2 py-0.5 rounded-md font-mono font-semibold"></span>
            <span id="ins-time" class="font-mono text-[var(--muted-foreground)]"></span>
            <span id="ins-title" class="font-semibold text-sm text-[var(--foreground)]"></span>
          </div>
          <span id="ins-vision" class="px-2 py-0.5 rounded-full font-mono border"></span>
        </div>
        <p id="ins-summary" class="text-[var(--muted-foreground)] leading-relaxed"></p>
        <div id="ins-tags" class="flex flex-wrap gap-1.5"></div>
        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--card-border)]">
          <div id="ins-actions" class="flex flex-wrap gap-1.5"></div>
          <span id="toast-map" class="text-[var(--success)] font-medium opacity-0 transition-opacity"></span>
        </div>
        <div id="prompt-bar-map" class="hidden items-center gap-1.5 pt-1">
          <input id="prompt-in-map" type="text" readonly aria-label="Prompt for chat" class="flex-1 min-w-0 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)]/80 text-[var(--foreground)] font-mono text-xs focus:outline-none focus:border-[var(--primary)]" />
          <button id="prompt-copy-map" type="button" class="px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] hover:border-[var(--primary)] cursor-pointer shrink-0"></button>
          <button id="prompt-close-map" type="button" class="px-1.5 py-1 rounded-lg text-[var(--muted-foreground)] hover:text-[var(--foreground)] cursor-pointer shrink-0" aria-label="Close">×</button>
        </div>
      </div>
    </div>

    <!-- VIEW 2: LIVE PLAN GRAPH -->
    <div id="view-plan" class="hidden space-y-2.5">
      <div id="graph-row" class="flex items-stretch gap-1.5 overflow-x-auto pb-1"></div>
      <div class="p-3 rounded-2xl border border-[var(--border)] bg-[var(--card)]/80 backdrop-blur-md shadow-[inset_0_1px_0_rgba(255,255,255,0.08)] space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2 min-w-0">
            <span id="ni-kind" class="px-2 py-0.5 rounded-md font-mono bg-[var(--secondary)] text-[var(--muted-foreground)]"></span>
            <span id="ni-title" class="font-semibold text-sm text-[var(--foreground)]"></span>
          </div>
          <span id="ni-status" class="px-2 py-0.5 rounded-full font-mono border"></span>
        </div>
        <p id="ni-detail" class="text-[var(--muted-foreground)] leading-relaxed"></p>
        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--card-border)]">
          <div id="ni-actions" class="flex flex-wrap gap-1.5"></div>
          <span id="toast-plan" class="text-[var(--success)] font-medium opacity-0 transition-opacity"></span>
        </div>
        <div id="prompt-bar-plan" class="hidden items-center gap-1.5 pt-1">
          <input id="prompt-in-plan" type="text" readonly aria-label="Prompt for chat" class="flex-1 min-w-0 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)]/80 text-[var(--foreground)] font-mono text-xs focus:outline-none focus:border-[var(--primary)]" />
          <button id="prompt-copy-plan" type="button" class="px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] hover:border-[var(--primary)] cursor-pointer shrink-0"></button>
          <button id="prompt-close-plan" type="button" class="px-1.5 py-1 rounded-lg text-[var(--muted-foreground)] hover:text-[var(--foreground)] cursor-pointer shrink-0" aria-label="Close">×</button>
        </div>
      </div>
    </div>

    <!-- Compact footer -->
    <div class="flex flex-wrap items-center justify-between gap-2 pt-1 text-[var(--muted-foreground)]">
      <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span id="f-prep"></span>
        <span id="f-env" class="font-mono"></span>
      </div>
      <div id="f-actions" class="flex items-center gap-1.5"></div>
    </div>
  </div>
  <script>
    const DATA = {data_json};
    const T = DATA.i18n;
    let tab = "map", flt = "all";
    let segId = (DATA.segments.find(s => !s.vision) || DATA.segments[0] || {{}}).id || "";
    let nodeId = (DATA.graphNodes.find(n => n.status === "blocked") || DATA.graphNodes.find(n => n.status === "pending") || DATA.graphNodes[0] || {{}}).id || "";
    const fmt = (s, v) => s.replace(/\\{{(\\w+)\\}}/g, (_, k) => v[k] ?? "");
    const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
    const isMac = /Mac|iPhone|iPad/i.test(navigator.platform || navigator.userAgent || "");
    const tTimers = {{}};
    const keyHint = m => isMac ? m.replace(/Ctrl\\+/g, "⌘") : m;
    const hideBar = sc => {{ const b = document.getElementById("prompt-bar-" + sc); if (b) {{ b.classList.add("hidden"); b.classList.remove("flex"); }} }};
    function showSt(tid, ok) {{
      const el = document.getElementById(tid); if (!el) return;
      clearTimeout(tTimers[tid]);
      el.textContent = keyHint(ok ? T.copied : T.copy_manual);
      el.className = (ok ? "text-[var(--success)]" : "text-[var(--warning)]") + " font-medium transition-opacity";
      tTimers[tid] = setTimeout(() => el.classList.add("opacity-0"), ok ? 2600 : 6000);
    }}
    function cp(txt, tid) {{
      const sc = tid === "toast-plan" ? "plan" : "map";
      const bar = document.getElementById("prompt-bar-" + sc);
      const inp = document.getElementById("prompt-in-" + sc);
      if (bar && inp) {{
        inp.value = txt; bar.classList.remove("hidden"); bar.classList.add("flex");
        inp.focus({{ preventScroll: true }}); inp.select();
        try {{ inp.setSelectionRange(0, txt.length); }} catch (_) {{}}
      }}
      let legacyOk = false;
      try {{ legacyOk = document.execCommand("copy") === true; }} catch (_) {{ legacyOk = false; }}
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {{
        navigator.clipboard.writeText(txt).then(() => showSt(tid, true), () => showSt(tid, legacyOk));
      }} else {{
        showSt(tid, legacyOk);
      }}
    }}
    function initBars() {{
      ["map", "plan"].forEach(sc => {{
        const inp = document.getElementById("prompt-in-" + sc);
        const cb = document.getElementById("prompt-copy-" + sc);
        const xb = document.getElementById("prompt-close-" + sc);
        if (cb) {{ cb.textContent = T.copy_btn; cb.onclick = () => inp && cp(inp.value, "toast-" + sc); }}
        if (xb) xb.onclick = () => hideBar(sc);
        if (inp) inp.onclick = () => {{ inp.select(); try {{ inp.setSelectionRange(0, inp.value.length); }} catch (_) {{}} }};
      }});
    }}
    function setTab(next) {{
      tab = next;
      const m = document.getElementById("tab-map"), p = document.getElementById("tab-plan");
      m.className = "px-2.5 py-1 rounded-lg font-medium cursor-pointer transition-all " + (tab === "map" ? "bg-[var(--card)] text-[var(--foreground)] shadow-sm" : "text-[var(--muted-foreground)]");
      p.className = "px-2.5 py-1 rounded-lg font-medium cursor-pointer transition-all " + (tab === "plan" ? "bg-[var(--card)] text-[var(--foreground)] shadow-sm" : "text-[var(--muted-foreground)]");
      document.getElementById("view-map").classList.toggle("hidden", tab !== "map");
      document.getElementById("view-plan").classList.toggle("hidden", tab !== "plan");
    }}
    function renderChrome() {{
      document.getElementById("h-title").textContent = DATA.title;
      document.getElementById("h-saved").textContent = fmt(T.saved_badge, {{ pct: DATA.stats.reduction, used: DATA.stats.saved, total: DATA.stats.sampled }});
      document.getElementById("tab-map").textContent = `${{T.tab_map}} (${{DATA.segments.length}})`;
      document.getElementById("tab-plan").textContent = `${{T.tab_plan}} (${{DATA.graphNodes.length}})`;
      document.getElementById("tl-time-span").textContent = `00:00 → ${{DATA.durationLabel}}`;
      const pend = (DATA.humanPrep || []).filter(p => p.status === "pending" || p.status === "blocked").length;
      const pTxt = pend ? fmt(T.prep_pending, {{ n: pend }}) : (DATA.humanPrep.length ? T.prep_done : T.prep_none);
      document.getElementById("f-prep").innerHTML = `<strong class="text-[var(--foreground)]">${{esc(T.prep_label)}}:</strong> <span class="${{pend ? 'text-[var(--warning)]' : 'text-[var(--success)]'}}">${{esc(pTxt)}}</span>`;
      document.getElementById("f-env").textContent = DATA.envSummary;
      const fa = document.getElementById("f-actions"); fa.innerHTML = "";
      [[T.btn_approve_offline, T.prompt_approve_offline], [T.btn_guide, T.prompt_guide]].forEach(([l, pr]) => {{
        const b = document.createElement("button");
        b.className = "px-2 py-0.5 rounded-lg border border-[var(--border)] bg-[var(--card)]/80 text-[var(--foreground)] hover:border-[var(--primary)] cursor-pointer transition-colors";
        b.textContent = l; b.onclick = () => cp(pr, tab === "map" ? "toast-map" : "toast-plan"); fa.appendChild(b);
      }});
    }}
    function renderMap() {{
      const c = {{ all: DATA.segments.length, si: DATA.segments.filter(s=>s.type==="si").length, h: DATA.segments.filter(s=>s.type==="h").length, "h+si": DATA.segments.filter(s=>s.type==="h+si").length }};
      const fEl = document.getElementById("filters"); fEl.innerHTML = "";
      [["all", T.filter_all], ["si", T.filter_si], ["h", T.filter_h], ["h+si", T.filter_hsi]].forEach(([k, l]) => {{
        if (k !== "all" && !c[k]) return;
        const b = document.createElement("button");
        b.className = "px-2 py-0.5 rounded-lg border cursor-pointer transition-colors " + (flt===k ? "border-[var(--primary)] bg-[var(--secondary)] text-[var(--foreground)] font-medium" : "border-[var(--border)] text-[var(--muted-foreground)] hover:text-[var(--foreground)]");
        b.textContent = `${{l}} (${{c[k]}})`; b.onclick = () => {{ flt = k; hideBar("map"); renderMap(); }}; fEl.appendChild(b);
      }});
      const vis = flt === "all" ? DATA.segments : DATA.segments.filter(s => s.type === flt);
      if (vis.length && !vis.some(s => s.id === segId)) segId = vis[0].id;
      const tl = document.getElementById("timeline"); tl.innerHTML = "";
      DATA.segments.forEach(s => {{
        const b = document.createElement("button");
        const w = Math.max(3, ((s.end - s.start) / DATA.duration) * 100);
        const on = s.id === segId, dim = flt !== "all" && s.type !== flt ? "opacity-20" : "";
        const bg = s.type === "si" ? (on ? "bg-[var(--primary)]" : "bg-[var(--primary)]/55 hover:bg-[var(--primary)]/80") : s.type === "h+si" ? (on ? "bg-[var(--chart-2)]" : "bg-[var(--chart-2)]/45") : (on ? "bg-[var(--foreground)]/75" : "bg-[var(--secondary)] hover:bg-[var(--accent)]");
        b.style.width = `${{w.toFixed(2)}}%`;
        b.className = `h-full rounded-lg cursor-pointer transition-all ${{bg}} ${{dim}} ${{on ? "ring-1 ring-[var(--foreground)]" : ""}}`;
        b.title = `[${{s.type.toUpperCase()}}] ${{s.time}} — ${{s.title}}`;
        b.onclick = () => {{ segId = s.id; hideBar("map"); renderMap(); }}; tl.appendChild(b);
      }});
      const pills = document.getElementById("pills"); pills.innerHTML = "";
      vis.forEach(s => {{
        const b = document.createElement("button");
        const dot = s.type === "si" ? "bg-[var(--primary)]" : s.type === "h+si" ? "bg-[var(--chart-2)]" : "bg-[var(--muted-foreground)]";
        b.className = "inline-flex items-center gap-1.5 px-2 py-1 rounded-lg border cursor-pointer transition-colors " + (s.id===segId ? "border-[var(--primary)] bg-[var(--secondary)] text-[var(--foreground)] font-medium" : "border-[var(--border)] bg-[var(--card)]/70 text-[var(--muted-foreground)] hover:text-[var(--foreground)]");
        b.innerHTML = `<span class="w-1.5 h-1.5 rounded-full ${{dot}}"></span><span class="font-mono">${{esc(s.time.split(" ")[0])}}</span><span>${{esc(s.short)}}</span>`;
        b.onclick = () => {{ segId = s.id; hideBar("map"); renderMap(); }}; pills.appendChild(b);
      }});
      const s = DATA.segments.find(x => x.id === segId) || DATA.segments[0]; if (!s) return;
      const bd = document.getElementById("ins-badge"); bd.textContent = `[${{s.type.toUpperCase()}}]`;
      bd.className = "px-2 py-0.5 rounded-md font-mono font-semibold " + (s.type === "si" ? "bg-[var(--primary)] text-[var(--primary-foreground)]" : "bg-[var(--secondary)] text-[var(--foreground)] border border-[var(--border)]");
      document.getElementById("ins-time").textContent = s.time;
      document.getElementById("ins-title").textContent = s.title;
      document.getElementById("ins-summary").textContent = s.summary || "—";
      const vs = document.getElementById("ins-vision");
      vs.textContent = s.vision ? `${{T.vision_yes}}${{s.frame ? " · " + s.frame : ""}}` : T.vision_no;
      vs.className = "px-2 py-0.5 rounded-full font-mono border " + (s.vision ? "border-[var(--success)]/50 text-[var(--success)]" : "border-[var(--border)] text-[var(--muted-foreground)]");
      document.getElementById("ins-tags").innerHTML = (s.tags || []).map(t => `<span class="px-2 py-0.5 rounded-md bg-[var(--secondary)] font-mono">${{esc(t)}}</span>`).join("");
      const ac = document.getElementById("ins-actions"); ac.innerHTML = "";
      if (s.vision) {{
        const b = document.createElement("button");
        b.className = "px-2.5 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium cursor-pointer hover:opacity-90";
        b.textContent = T.btn_explain_code; b.onclick = () => cp(fmt(T.prompt_explain_code, {{ type: s.type.toUpperCase(), time: s.time, title: s.title }}), "toast-map"); ac.appendChild(b);
      }} else {{
        const b1 = document.createElement("button");
        b1.className = "px-2.5 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium cursor-pointer hover:opacity-90";
        b1.textContent = T.btn_discuss_text; b1.onclick = () => cp(fmt(T.prompt_discuss_text, {{ type: s.type.toUpperCase(), time: s.time, title: s.title }}), "toast-map"); ac.appendChild(b1);
        if (s.previews && s.previews.length) {{
          const b2 = document.createElement("button");
          b2.className = "px-2.5 py-1 rounded-lg border border-[var(--warning)]/60 text-[var(--warning)] font-medium cursor-pointer hover:bg-[var(--secondary)]";
          b2.textContent = `${{T.btn_peek_frame}} (${{s.previews[0]}})`;
          b2.onclick = () => cp(fmt(T.prompt_peek_frame, {{ preview: s.previews[0], type: s.type.toUpperCase(), time: s.time, title: s.title }}), "toast-map"); ac.appendChild(b2);
        }}
      }}
    }}
    function renderPlan() {{
      const row = document.getElementById("graph-row"); row.innerHTML = "";
      DATA.graphNodes.forEach((n, idx) => {{
        const b = document.createElement("button");
        const on = n.id === nodeId;
        const dot = n.status === "done" ? "bg-[var(--success)]" : n.status === "blocked" ? "bg-[var(--warning)]" : "bg-[var(--muted-foreground)]";
        const br = on ? "border-[var(--primary)] ring-1 ring-[var(--primary)] bg-[var(--secondary)]" : n.status === "blocked" ? "border-[var(--warning)]/70 bg-[var(--warning)]/10" : "border-[var(--border)] bg-[var(--card)]/80 hover:border-[var(--primary)]/60";
        b.className = `min-w-[122px] max-w-[168px] shrink-0 text-left px-2.5 py-2 rounded-xl border backdrop-blur-md cursor-pointer transition-all ${{br}}`;
        b.innerHTML = `<div class="flex items-center justify-between gap-1"><span class="font-mono uppercase text-[var(--muted-foreground)]">${{esc(n.kind)}}</span><span class="w-2 h-2 rounded-full ${{dot}}"></span></div><div class="font-semibold text-[var(--foreground)] truncate mt-0.5">${{esc(n.label)}}</div><div class="text-[var(--muted-foreground)] truncate">${{esc(T["st_" + n.status] || n.status)}}</div>`;
        b.onclick = () => {{ nodeId = n.id; hideBar("plan"); renderPlan(); }}; row.appendChild(b);
        if (idx < DATA.graphNodes.length - 1) {{
          const a = document.createElement("span"); a.className = "self-center text-[var(--muted-foreground)] shrink-0"; a.textContent = "→"; row.appendChild(a);
        }}
      }});
      const n = DATA.graphNodes.find(x => x.id === nodeId) || DATA.graphNodes[0]; if (!n) return;
      document.getElementById("ni-kind").textContent = n.kind.toUpperCase();
      document.getElementById("ni-title").textContent = n.title;
      const st = document.getElementById("ni-status"); st.textContent = T["st_" + n.status] || n.status;
      st.className = "px-2 py-0.5 rounded-full font-mono border " + (n.status === "done" ? "border-[var(--success)]/50 text-[var(--success)]" : n.status === "blocked" ? "border-[var(--warning)]/60 text-[var(--warning)]" : "border-[var(--border)] text-[var(--muted-foreground)]");
      document.getElementById("ni-detail").textContent = n.detail || T.empty_plan;
      const ac = document.getElementById("ni-actions"); ac.innerHTML = "";
      if (n.status === "blocked" || (n.kind === "human" && n.status === "pending")) {{
        const bh = document.createElement("button"); bh.className = "px-2.5 py-1 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] font-medium cursor-pointer";
        bh.textContent = T.btn_hitl_done; bh.onclick = () => cp(fmt(T.prompt_hitl_done, {{ title: n.title }}), "toast-plan"); ac.appendChild(bh);
      }}
      [[T.btn_discuss_node, T.prompt_discuss_node], [T.btn_edit_step, T.prompt_edit_node]].forEach(([l, pr]) => {{
        const b = document.createElement("button"); b.className = "px-2.5 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)]/60 text-[var(--foreground)] cursor-pointer hover:border-[var(--primary)]";
        b.textContent = l; b.onclick = () => cp(fmt(pr, {{ title: n.title }}), "toast-plan"); ac.appendChild(b);
      }});
    }}
    document.getElementById("tab-map").onclick = () => setTab("map");
    document.getElementById("tab-plan").onclick = () => setTab("plan");
    initBars(); renderChrome(); renderMap(); renderPlan(); setTab("map");
  </script>
</body>
</html>
"""


def render_video_skill_map(
    manifest_path: Path,
    out_path: Path,
    plan_path: Path | None = None,
    notes_path: Path | None = None,
    state_path: Path | None = None,
    lang: str = "en",
    theme: str = "standalone",
    inline_out_path: Path | None = None,
) -> dict[str, str]:
    out_dir = out_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    vm = build_view_model(
        manifest_path=manifest_path,
        out_dir=out_dir,
        plan_path=plan_path,
        notes_path=notes_path,
        state_path=state_path,
        lang=lang,
    )
    written: dict[str, str] = {}
    if theme in ("standalone", "both"):
        out_path.write_text(_render_standalone_html(vm), encoding="utf-8")
        written["standalone"] = out_path.as_posix()
    elif theme == "antigravity":
        out_path.write_text(_render_antigravity_inline_html(vm), encoding="utf-8")
        written["inline"] = out_path.as_posix()

    if inline_out_path is not None:
        inline_out_path.parent.mkdir(parents=True, exist_ok=True)
        inline_out_path.write_text(_render_antigravity_inline_html(vm), encoding="utf-8")
        written["inline"] = inline_out_path.as_posix()
    return written


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Render deterministic Apple-glass Video Skill Map & Live Plan Graph HTML."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("tmp/video-skill/manifest.json"),
        help="Path to manifest.json (default: tmp/video-skill/manifest.json)",
    )
    parser.add_argument(
        "--plan",
        type=Path,
        default=None,
        help="Optional path to plan.md (defaults to sibling of manifest.json)",
    )
    parser.add_argument(
        "--notes",
        type=Path,
        default=None,
        help="Optional path to map_notes.json (defaults to sibling of manifest.json)",
    )
    parser.add_argument(
        "--state",
        type=Path,
        default=None,
        help="Optional path to state.json (defaults to sibling of manifest.json)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output standalone map.html path (defaults to sibling of manifest.json)",
    )
    parser.add_argument(
        "--inline-out",
        type=Path,
        default=None,
        help="Optional compact Antigravity inline widget HTML path (e.g. tmp/video-skill/embed_inline.html)",
    )
    parser.add_argument(
        "--lang",
        default="en",
        help="UI localization language: en, ru, zh (default: en)",
    )
    parser.add_argument(
        "--theme",
        choices=["standalone", "antigravity"],
        default="standalone",
        help="Primary output theme for --out (default: standalone)",
    )
    args = parser.parse_args()

    base = args.manifest.parent
    out_path = args.out or (base / "map.html")
    plan_path = args.plan or (base / "plan.md")
    notes_path = args.notes or (base / "map_notes.json")
    state_path = args.state or (base / "state.json")

    written = render_video_skill_map(
        manifest_path=args.manifest,
        out_path=out_path,
        plan_path=plan_path,
        notes_path=notes_path,
        state_path=state_path,
        lang=args.lang,
        theme=args.theme,
        inline_out_path=args.inline_out,
    )
    for k, v in written.items():
        print(f"Rendered {k}: {v}")


if __name__ == "__main__":
    main()
