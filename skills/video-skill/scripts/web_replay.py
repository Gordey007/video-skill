#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "patchright>=1.50.0",
#   "pyyaml>=6.0.2",
# ]
# ///
"""Minimalist deterministic Web Replay runner for Video Skill [SI] recipes.

Executes pre-recorded Playwright/Patchright selector recipes from [SI] frames
in a single CLI call using the viewer's already-installed Chrome/Edge browser
(persistent profile, real user-agent, zero anti-bot CDP flags) and immediately
hands control to the human (HITL) upon login, 2FA, CAPTCHA, or placeholder inputs.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

import yaml

PLACEHOLDER_RE = re.compile(r"^(?:<([A-Z0-9_]+)>|\$\{([A-Z0-9_]+)\})$")

CAPTCHA_IFRAME_SUBSTRINGS = (
    "challenges.cloudflare.com",
    "google.com/recaptcha",
    "recaptcha.net/recaptcha",
    "hcaptcha.com",
    "arkoselabs.com",
    "funcaptcha.com",
    "geetest.com",
)

CAPTCHA_SELECTORS = (
    ".cf-turnstile",
    "#turnstile-wrapper",
    ".g-recaptcha",
    ".h-captcha",
    "[data-sitekey]",
    "#challenge-running",
    "#challenge-stage",
)

AUTH_URL_HINTS = ("/login", "/signin", "/sign-in", "/oauth", "/authorize", "/auth/", "passport.")


def _parse_vars(items: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in items:
        if "=" not in raw:
            raise ValueError(f"--var expects KEY=VALUE, got: {raw!r}")
        k, v = raw.split("=", 1)
        out[k.strip()] = v
    return out


def _resolve_value(raw: str, vars_map: dict[str, str]) -> tuple[str | None, str | None]:
    """Resolves <PLACEHOLDER> or ${PLACEHOLDER} tokens from --var or env; returns (value, missing_key)."""
    text = str(raw)
    m = PLACEHOLDER_RE.match(text.strip())
    if m:
        key = m.group(1) or m.group(2)
        if key in vars_map:
            return vars_map[key], None
        env_val = os.environ.get(key)
        if env_val:
            return env_val, None
        return None, key
    return text, None


def _locator_from_spec(page: Any, spec: str) -> Any:
    """Supports Playwright role=..., text=..., and standard CSS selectors (single or double quotes)."""
    s = spec.strip()
    m_role = re.match(r'''^role=([a-zA-Z0-9_-]+)(?:\[name=(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)')\])?$''', s)
    if m_role:
        role = m_role.group(1)
        name = m_role.group(2) if m_role.group(2) is not None else m_role.group(3)
        if name is not None:
            name = name.replace('\\"', '"').replace("\\'", "'").replace("\\\\", "\\")
            return page.get_by_role(role, name=name).first
        return page.get_by_role(role).first
    m_text = re.match(r'''^text=(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)')$''', s)
    if m_text:
        raw_t = m_text.group(1) if m_text.group(1) is not None else m_text.group(2)
        txt = raw_t.replace('\\"', '"').replace("\\'", "'").replace("\\\\", "\\")
        return page.get_by_text(txt, exact=False).first
    return page.locator(s).first


def _detect_blocker(page: Any, allow_auth: bool = False, expected_url: str = "") -> tuple[str, str] | None:
    """Detects visible CAPTCHA challenges or unexpected authentication walls without attempting bypass."""
    try:
        for frame in page.frames:
            furl = (frame.url or "").lower()
            for needle in CAPTCHA_IFRAME_SUBSTRINGS:
                if needle in furl:
                    return ("captcha", f"Detected anti-bot/CAPTCHA challenge iframe ({needle}).")
    except Exception:
        pass

    try:
        for sel in CAPTCHA_SELECTORS:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible():
                return ("captcha", f"Detected CAPTCHA element ({sel}) on page.")
    except Exception:
        pass

    try:
        title = (page.title() or "").lower()
        if "just a moment" in title or "verify you are human" in title or "attention required" in title:
            return ("captcha", f"Detected human-verification gate ({page.title()!r}).")
    except Exception:
        pass

    if not allow_auth:
        url_low = (page.url or "").lower()
        exp_low = (expected_url or "").lower()
        in_auth_url = any(h in url_low for h in AUTH_URL_HINTS)
        expected_auth_url = any(h in exp_low for h in AUTH_URL_HINTS)
        if in_auth_url and not expected_auth_url:
            return ("auth", f"Authentication / login wall detected at {page.url}.")
        try:
            has_pw = page.locator('input[type="password"]').first.is_visible()
        except Exception:
            has_pw = False
        if has_pw and in_auth_url:
            return ("auth", f"Authentication / login wall detected at {page.url}.")
    return None


def _pick_locator(page: Any, step: dict[str, Any], timeout_ms: int) -> tuple[Any, str]:
    candidates: list[str] = []
    if step.get("selector"):
        candidates.append(str(step["selector"]))
    for fb in step.get("fallback") or []:
        s = str(fb).strip()
        if s and s not in candidates:
            candidates.append(s)
    if not candidates:
        raise ValueError(f"Step {step.get('action')!r} has no selector or fallback")

    per_timeout = max(1500, timeout_ms // max(1, len(candidates)))
    last_err = ""
    for sel in candidates:
        loc = _locator_from_spec(page, sel)
        try:
            loc.wait_for(state="visible", timeout=per_timeout)
            return loc, sel
        except Exception as exc:
            last_err = f"{sel}: {exc}"
    raise TimeoutError(f"None of the selectors became visible: {last_err}")


def _launch_persistent(playwright: Any, profile_dir: Path, channel: str, headless: bool) -> Any:
    profile_dir.mkdir(parents=True, exist_ok=True)
    args = [
        "--disable-blink-features=AutomationControlled",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    channels = [channel] if channel else ["chrome", "msedge", ""]
    last_exc: Exception | None = None
    for ch in channels:
        kwargs: dict[str, Any] = {
            "headless": headless,
            "args": args,
            "viewport": {"width": 1366, "height": 860},
        }
        if ch:
            kwargs["channel"] = ch
        try:
            return playwright.chromium.launch_persistent_context(str(profile_dir), **kwargs)
        except Exception as exc:
            last_exc = exc
    raise RuntimeError(f"Failed to launch Patchright browser ({channels}): {last_exc}")


def run_recipe(args: argparse.Namespace) -> dict[str, Any]:
    plan_path = Path(args.plan).resolve()
    recipe = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    if not isinstance(recipe, dict) or not isinstance(recipe.get("steps"), list):
        raise ValueError("Recipe YAML must be a mapping containing a 'steps' list")

    steps: list[dict[str, Any]] = list(recipe["steps"])
    vars_map = _parse_vars(args.var or [])
    start_step = max(1, int(args.start_step))

    if args.dry_run:
        return {
            "ok": True,
            "status": "dry_run",
            "mode": "web",
            "plan": str(plan_path),
            "url": recipe.get("url", ""),
            "steps_total": len(steps),
            "start_step": start_step,
            "steps": [{"step": i, "action": s.get("action"), "selector": s.get("selector", "")} for i, s in enumerate(steps, 1)],
        }

    from patchright.sync_api import sync_playwright

    profile_dir = Path(args.profile_dir).resolve()
    hitl_shot = Path(args.hitl_screenshot).resolve()
    executed: list[dict[str, Any]] = []

    with sync_playwright() as pw:
        ctx = _launch_persistent(pw, profile_dir, args.channel, bool(args.headless))
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(int(args.timeout_ms))

            if start_step == 1 and recipe.get("url"):
                first_act = str((steps[0] if steps else {}).get("action") or "").lower()
                if first_act != "goto":
                    page.goto(str(recipe["url"]), wait_until="domcontentloaded")

            for idx, step in enumerate(steps, start=1):
                if idx < start_step:
                    continue
                action = str(step.get("action") or "").strip().lower()
                label = str(step.get("label") or action)

                if action == "hitl":
                    reason = str(step.get("reason") or label or "Complete authentication/action in browser.")
                    hitl_shot.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        page.screenshot(path=str(hitl_shot))
                    except Exception:
                        pass
                    if args.wait_hitl:
                        wait_url = str(step.get("wait_url") or "")
                        wait_sel = str(step.get("wait_selector") or "")
                        print(f"[HITL Step {idx}] {reason}", file=sys.stderr, flush=True)
                        deadline = time.monotonic() + float(args.hitl_timeout_s)
                        if wait_url or wait_sel:
                            while time.monotonic() < deadline:
                                url_ok = (not wait_url) or (wait_url in (page.url or ""))
                                sel_ok = True
                                if wait_sel:
                                    try:
                                        sel_ok = _locator_from_spec(page, wait_sel).is_visible()
                                    except Exception:
                                        sel_ok = False
                                if url_ok and sel_ok:
                                    break
                                time.sleep(1.0)
                            else:
                                return {
                                    "ok": True,
                                    "status": "hitl",
                                    "blocker": "hitl_timeout",
                                    "step": idx,
                                    "reason": reason,
                                    "url": page.url,
                                    "screenshot": str(hitl_shot),
                                    "resume_step": idx + 1,
                                    "executed": executed,
                                }
                            executed.append({"step": idx, "action": "hitl", "ok": True, "resumed": True})
                            continue
                        if sys.stdin.isatty():
                            input("Press Enter after completing the human step in the browser...")
                            executed.append({"step": idx, "action": "hitl", "ok": True, "resumed": True})
                            continue
                    return {
                        "ok": True,
                        "status": "hitl",
                        "blocker": "planned_hitl",
                        "step": idx,
                        "reason": reason,
                        "url": page.url,
                        "screenshot": str(hitl_shot),
                        "resume_step": idx + 1,
                        "executed": executed,
                    }

                if action == "goto":
                    target_url = str(step.get("url") or recipe.get("url") or "")
                    page.goto(target_url, wait_until="domcontentloaded")
                    try:
                        page.wait_for_load_state("networkidle", timeout=2500)
                    except Exception:
                        pass
                    time.sleep(random.uniform(0.35, 0.7))
                    blocker = _detect_blocker(page, allow_auth=bool(step.get("allow_auth")), expected_url=target_url)
                    if blocker:
                        hitl_shot.parent.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=str(hitl_shot))
                        return {
                            "ok": True,
                            "status": "hitl",
                            "blocker": blocker[0],
                            "step": idx,
                            "reason": blocker[1],
                            "url": page.url,
                            "screenshot": str(hitl_shot),
                            "resume_step": idx + 1,
                            "executed": executed,
                        }
                    executed.append({"step": idx, "action": "goto", "url": page.url, "ok": True})
                    continue

                if action in {"wait", "sleep"}:
                    ms = int(step.get("ms") or 500)
                    time.sleep(max(0.05, ms / 1000.0))
                    executed.append({"step": idx, "action": action, "ok": True})
                    continue

                # Check for CAPTCHA / auth wall before interacting with selectors
                blocker = _detect_blocker(page, allow_auth=bool(step.get("allow_auth")))
                if blocker:
                    hitl_shot.parent.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(hitl_shot))
                    return {
                        "ok": True,
                        "status": "hitl",
                        "blocker": blocker[0],
                        "step": idx,
                        "reason": blocker[1],
                        "url": page.url,
                        "screenshot": str(hitl_shot),
                        "resume_step": idx,
                        "executed": executed,
                    }

                try:
                    if action == "press" and not step.get("selector"):
                        page.keyboard.press(str(step.get("key") or "Enter"))
                        executed.append({"step": idx, "action": "press", "key": step.get("key"), "ok": True})
                        continue

                    loc, used_sel = _pick_locator(page, step, int(args.timeout_ms))
                    loc.scroll_into_view_if_needed(timeout=5000)
                    time.sleep(random.uniform(0.12, 0.28))

                    if action == "click":
                        loc.click(timeout=int(args.timeout_ms))
                        time.sleep(random.uniform(0.25, 0.55))
                    elif action == "hover":
                        loc.hover(timeout=int(args.timeout_ms))
                        time.sleep(random.uniform(0.15, 0.3))
                    elif action == "fill":
                        resolved, missing_key = _resolve_value(str(step.get("value") or ""), vars_map)
                        if missing_key is not None:
                            hitl_shot.parent.mkdir(parents=True, exist_ok=True)
                            page.screenshot(path=str(hitl_shot))
                            return {
                                "ok": True,
                                "status": "hitl",
                                "blocker": "missing_var",
                                "step": idx,
                                "reason": f"Provide value for <{missing_key}> via --var {missing_key}=... or fill it manually ({label}).",
                                "url": page.url,
                                "screenshot": str(hitl_shot),
                                "resume_step": idx,
                                "executed": executed,
                            }
                        loc.click(timeout=int(args.timeout_ms))
                        loc.fill(resolved or "", timeout=int(args.timeout_ms))
                    elif action == "select":
                        loc.select_option(str(step.get("value") or ""), timeout=int(args.timeout_ms))
                    elif action == "press":
                        loc.press(str(step.get("key") or "Enter"), timeout=int(args.timeout_ms))
                    elif action == "verify":
                        txt = ""
                        try:
                            txt = (loc.inner_text(timeout=2000) or loc.input_value(timeout=1000) or "").strip()
                        except Exception:
                            txt = ""
                        executed.append({"step": idx, "action": "verify", "selector": used_sel, "visible": True, "sample": txt[:120], "ok": True})
                        continue
                    else:
                        raise ValueError(f"Unsupported web replay action: {action!r}")

                    executed.append({"step": idx, "action": action, "selector": used_sel, "url": page.url, "ok": True})
                except Exception as exc:
                    # Re-check if a CAPTCHA/login appeared mid-step before reporting failure
                    post_blocker = _detect_blocker(page, allow_auth=False)
                    hitl_shot.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        page.screenshot(path=str(hitl_shot))
                    except Exception:
                        pass
                    return {
                        "ok": True,
                        "status": "hitl",
                        "blocker": post_blocker[0] if post_blocker else "selector_mismatch",
                        "step": idx,
                        "reason": post_blocker[1] if post_blocker else f"Step {idx} ({label}) did not match live UI: {exc}",
                        "url": page.url,
                        "screenshot": str(hitl_shot),
                        "resume_step": idx,
                        "executed": executed,
                    }

            return {
                "ok": True,
                "status": "completed",
                "mode": "web",
                "url": page.url,
                "steps_executed": len(executed),
                "executed": executed,
            }
        finally:
            if args.keep_open_s > 0:
                time.sleep(float(args.keep_open_s))
            ctx.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic Web Replay runner (Patchright + CAPTCHA/Auth HITL)")
    parser.add_argument("plan", help="Path to si-recipe.yaml (mode: web)")
    parser.add_argument("--profile-dir", default="tmp/video-skill/browser-profile", help="Persistent browser profile dir")
    parser.add_argument("--channel", default="", help="Browser channel override (default: chrome -> msedge -> bundled)")
    parser.add_argument("--headless", action="store_true", help="Run headless (headed is default to avoid anti-bot triggers)")
    parser.add_argument("--timeout-ms", type=int, default=12000)
    parser.add_argument("--start-step", type=int, default=1, help="1-based step index to start/resume from")
    parser.add_argument("--var", action="append", default=[], help="Substitute <KEY> placeholder via KEY=VALUE")
    parser.add_argument("--wait-hitl", action="store_true", help="Keep browser open and wait for HITL completion")
    parser.add_argument("--hitl-timeout-s", type=float, default=300.0)
    parser.add_argument("--hitl-screenshot", default="tmp/video-skill/replay-hitl.png")
    parser.add_argument("--keep-open-s", type=float, default=0.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        res = run_recipe(args)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
