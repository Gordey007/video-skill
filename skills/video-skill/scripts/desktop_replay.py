#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pyyaml>=6.0.2",
#   "pillow>=10.0.0",
# ]
# ///
"""Deterministic Desktop Replay runner for Video Skill [SI] recipes (zero 1.5GB ML bloat).

Executes pre-recorded Teacher->Student desktop recipes in one CLI call:
  Tier 0: config_json (safe backed-up JSON config patch, 0 GUI clicks, cross-OS)
  Tier 1: Windows UI Automation (built-in .NET UIAutomationClient: uia_id -> role+name -> menu_index -> hotkey)
  Tier 2: Built-in offline Windows.Media.Ocr + Maximize + Edge-Anchor/rel_xy (Unity/DirectX)
  Tier 3: Fast HITL handoff with annotated A1..H6 coordinate-grid PNG on any mismatch or boundary

Security: hard-blocks terminals (cmd/powershell/WindowsTerminal), UAC, Win-chords, Ctrl+Alt+Del;
aborts immediately on physical Escape key; restricts clicks strictly to target application HWND.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

BLOCKED_EXES = {
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "windowsterminal.exe",
    "conhost.exe",
    "openconsole.exe",
    "taskmgr.exe",
    "consent.exe",
    "credentialuibroker.exe",
    "lockapp.exe",
    "logonui.exe",
    "regedit.exe",
}

BLOCKED_HOTKEY_PARTS = {"win", "lwin", "rwin", "meta", "super"}

_PS_UIA_HELPER = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$targetApp = $env:VS_TARGET_APP.ToLowerInvariant()
$wantId = $env:VS_UIA_ID
$wantRole = $env:VS_UIA_ROLE
$wantNamesJson = $env:VS_NAMES_JSON
$wantMenuIdx = if ($env:VS_MENU_INDEX -ne '') { [int]$env:VS_MENU_INDEX } else { -1 }
$wantAction = $env:VS_ACTION
$wantNames = @()
if ($wantNamesJson) {
    $parsed = ConvertFrom-Json $wantNamesJson
    if ($parsed -is [System.Array]) { $wantNames = @($parsed | ForEach-Object { [string]$_ }) }
    elseif ($parsed) { $wantNames = @([string]$parsed) }
}

$hwndListRaw = $env:VS_HWNDS
$scanOrder = @()
if ($hwndListRaw) {
    foreach ($tok in ($hwndListRaw -split ',')) {
        $t = $tok.Trim()
        if (-not $t) { continue }
        try {
            $el = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr][int64]$t)
            if ($el) { $scanOrder += $el }
        } catch {}
    }
}
if ($scanOrder.Count -eq 0) {
    @{ ok = $false; error = "No visible UIA window handles for $targetApp" } | ConvertTo-Json -Compress
    exit 0
}

function Resolve-ControlType($roleName) {
    if (-not $roleName) { return $null }
    $prop = [System.Windows.Automation.ControlType].GetField($roleName, [System.Reflection.BindingFlags]'Public,Static,IgnoreCase')
    if ($prop) { return $prop.GetValue($null) }
    return $null
}

$ctObj = Resolve-ControlType $wantRole
$ctCond = if ($ctObj) { New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, $ctObj) } else { $null }
$offCond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::IsOffscreenProperty, $false)

$hintX = if ($env:VS_HINT_X -ne '') { [double]$env:VS_HINT_X } else { -1.0 }
$hintY = if ($env:VS_HINT_Y -ne '') { [double]$env:VS_HINT_Y } else { -1.0 }

function Pick-Closest($col) {
    if (-not $col -or $col.Count -eq 0) { return $null }
    if ($col.Count -eq 1 -or $hintX -lt 0 -or $hintY -lt 0) { return $col.Item(0) }
    $best = $col.Item(0)
    $bestDist = [double]::MaxValue
    for ($i = 0; $i -lt $col.Count; $i++) {
        $el = $col.Item($i)
        try {
            $r = $el.Current.BoundingRectangle
            $cx = $r.Left + ($r.Width * 0.5)
            $cy = $r.Top + ($r.Height * 0.5)
            $d = [math]::Pow($cx - $hintX, 2) + [math]::Pow($cy - $hintY, 2)
            if ($d -lt $bestDist) { $bestDist = $d; $best = $el }
        } catch {}
    }
    return $best
}

function Match-Element($win) {
    # Pass 1: exact AutomationId (language-independent, native PropertyCondition -> ~20ms!)
    if ($wantId) {
        $idCond = New-Object System.Windows.Automation.AndCondition(
            (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::AutomationIdProperty, $wantId)),
            $offCond
        )
        $matches = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $idCond)
        if ($matches.Count -eq 1) {
            return $matches.Item(0)
        }
        if ($matches.Count -gt 1) {
            if ($wantNames.Count -gt 0) {
                for ($i = 0; $i -lt $matches.Count; $i++) {
                    $el = $matches.Item($i)
                    try {
                        $nm = [string]$el.Current.Name
                        foreach ($wn in $wantNames) {
                            if ($nm.Equals($wn, [System.StringComparison]::OrdinalIgnoreCase)) { return $el }
                        }
                    } catch {}
                }
            }
            return (Pick-Closest $matches)
        }
    }
    # Pass 2: Role + localized Name candidates (exact PropertyCondition first, proximity tie-break if duplicates)
    if ($wantNames.Count -gt 0) {
        foreach ($wn in $wantNames) {
            $nameCond = New-Object System.Windows.Automation.PropertyCondition(
                [System.Windows.Automation.AutomationElement]::NameProperty,
                $wn,
                [System.Windows.Automation.PropertyConditionFlags]::IgnoreCase
            )
            $condParts = @($nameCond, $offCond)
            if ($ctCond) { $condParts += $ctCond }
            $exactCond = New-Object System.Windows.Automation.AndCondition($condParts)
            $hits = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $exactCond)
            if ($hits.Count -gt 0) { return (Pick-Closest $hits) }
        }
        if ($ctCond) {
            $roleAll = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, (New-Object System.Windows.Automation.AndCondition($ctCond, $offCond)))
            $subHits = New-Object System.Collections.ArrayList
            for ($i = 0; $i -lt $roleAll.Count; $i++) {
                $el = $roleAll.Item($i)
                try {
                    $nm = [string]$el.Current.Name
                    foreach ($wn in $wantNames) {
                        if ($nm.ToLowerInvariant().Contains($wn.ToLowerInvariant())) { $null = $subHits.Add($el); break }
                    }
                } catch {}
            }
            if ($subHits.Count -eq 1) { return $subHits[0] }
            if ($subHits.Count -gt 1) {
                $best = $subHits[0]; $bestDist = [double]::MaxValue
                foreach ($el in $subHits) {
                    try {
                        $r = $el.Current.BoundingRectangle
                        $d = if ($hintX -ge 0 -and $hintY -ge 0) { [math]::Pow(($r.Left + $r.Width*0.5) - $hintX, 2) + [math]::Pow(($r.Top + $r.Height*0.5) - $hintY, 2) } else { 0.0 }
                        if ($d -lt $bestDist) { $bestDist = $d; $best = $el }
                    } catch {}
                }
                return $best
            }
        }
    }
    # Pass 3: Language-independent menu_index among visible MenuItems
    if ($wantMenuIdx -ge 0) {
        $mCond = New-Object System.Windows.Automation.AndCondition(
            (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::MenuItem)),
            $offCond
        )
        $mAll = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $mCond)
        $menus = @()
        for ($i = 0; $i -lt $mAll.Count; $i++) {
            $el = $mAll.Item($i)
            try {
                if ($el.Current.Name -ne 'System') { $menus += $el }
            } catch {}
        }
        if ($wantMenuIdx -lt $menus.Count) { return $menus[$wantMenuIdx] }
    }
    return $null
}

$found = $null
foreach ($w in $scanOrder) {
    $found = Match-Element $w
    if ($found) { break }
}
if (-not $found) {
    @{ ok = $false; error = "UIA element not found (id=$wantId, role=$wantRole, names=$($wantNames -join '|'), menu_idx=$wantMenuIdx)" } | ConvertTo-Json -Compress
    exit 0
}

$rect = $found.Current.BoundingRectangle
$isPw = [bool]$found.Current.IsPassword
$val = ''
try {
    $vp = $null
    if ($found.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$vp)) {
        $val = if ($isPw) { '<PASSWORD>' } else { [string]$vp.Current.Value }
    }
} catch {}
$toggleState = ''
try {
    $tp = $null
    if ($found.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$tp)) {
        $toggleState = [string]$tp.Current.ToggleState
    }
} catch {}

$invoked = $false
if ($wantAction -eq 'uia_invoke') {
    try {
        $ip = $null
        if ($found.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$ip)) {
            $ip.Invoke()
            $invoked = $true
        }
    } catch {}
}

@{
    ok = $true
    name = [string]$found.Current.Name
    automation_id = [string]$found.Current.AutomationId
    control_type = ($found.Current.ControlType.ProgrammaticName -replace '^ControlType\.','')
    is_password = $isPw
    value = $val
    toggle_state = $toggleState
    invoked = $invoked
    hwnd = [int64]$found.Current.NativeWindowHandle
    rect = @{
        x = [math]::Round($rect.Left, 1)
        y = [math]::Round($rect.Top, 1)
        w = [math]::Round($rect.Width, 1)
        h = [math]::Round($rect.Height, 1)
    }
} | ConvertTo-Json -Compress
"""

_PS_WINRT_OCR_HELPER = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await-Op($op, $type) {
    $t = $asTaskGeneric.MakeGenericMethod($type).Invoke($null, @($op))
    $t.Wait()
    return $t.Result
}

$imgPath = $env:VS_OCR_IMAGE
$file = Await-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($imgPath)) ([Windows.Storage.StorageFile])
$stream = Await-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Await-Op ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) {
    $lang = [Windows.Globalization.Language]::new('en-US')
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
}
$res = Await-Op ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
$lines = @()
foreach ($line in $res.Lines) {
    $minX = 999999; $minY = 999999; $maxX = 0; $maxY = 0
    foreach ($w in $line.Words) {
        $b = $w.BoundingRect
        if ($b.X -lt $minX) { $minX = $b.X }
        if ($b.Y -lt $minY) { $minY = $b.Y }
        if (($b.X + $b.Width) -gt $maxX) { $maxX = $b.X + $b.Width }
        if (($b.Y + $b.Height) -gt $maxY) { $maxY = $b.Y + $b.Height }
    }
    if ($maxX -gt $minX) {
        $lines += @{
            text = $line.Text
            x = [math]::Round($minX, 1)
            y = [math]::Round($minY, 1)
            w = [math]::Round($maxX - $minX, 1)
            h = [math]::Round($maxY - $minY, 1)
        }
    }
}
@{ ok = $true; lines = $lines } | ConvertTo-Json -Depth 4 -Compress
"""


def _check_windows_escape_abort() -> None:
    if platform.system() != "Windows":
        return
    vk_escape = 0x1B
    state = ctypes.windll.user32.GetAsyncKeyState(vk_escape)
    if state & 0x8000:
        raise InterruptedError("Desktop replay aborted by user (physical Escape key pressed)")


def _assert_safe_app(app: str) -> str:
    base = Path(app.strip().strip('"')).name.lower()
    if base in BLOCKED_EXES:
        raise PermissionError(f"Blocked protected executable: {base}")
    return base


def _apply_config_json(step: dict[str, Any]) -> dict[str, Any]:
    """Tier 0: idempotent JSON config patch with automatic .bak backup (0 GUI clicks, cross-OS)."""
    raw_path = os.path.expandvars(os.path.expanduser(str(step.get("path") or "")))
    if not raw_path:
        raise ValueError("config_json step requires 'path'")
    cfg_path = Path(raw_path).resolve()
    patch = step.get("set") or {}
    if not isinstance(patch, dict) or not patch:
        raise ValueError("config_json step requires non-empty 'set' mapping")

    existing: dict[str, Any] = {}
    backup_path = ""
    if cfg_path.is_file():
        existing = dict(json.loads(cfg_path.read_text(encoding="utf-8-sig")))
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        bak = cfg_path.with_suffix(cfg_path.suffix + f".{ts}.bak")
        shutil.copy2(cfg_path, bak)
        backup_path = str(bak)
    else:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)

    changed: dict[str, Any] = {}
    for k, v in patch.items():
        if step.get("preserve_existing") and k in existing and existing[k] not in ("", None):
            continue
        existing[k] = v
        changed[k] = "<REDACTED>" if "password" in k.lower() or "secret" in k.lower() or "token" in k.lower() else v

    cfg_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"path": str(cfg_path), "backup": backup_path, "updated_keys": list(changed.keys())}


def _win32_find_and_focus_window(app_exe: str, maximize: bool = False) -> dict[str, Any]:
    """Finds main visible window of app_exe on Windows, brings to foreground, and optionally maximizes."""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        pass

    want = app_exe.lower()
    want_stem = want[:-4] if want.endswith(".exe") else want
    matches: list[tuple[int, int, str, int]] = []

    enum_proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == 0:
            return True
        hproc = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not hproc:
            return True
        try:
            buf = ctypes.create_unicode_buffer(512)
            sz = wt.DWORD(512)
            if not kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(sz)):
                return True
            exe_name = Path(buf.value).name.lower()
            if exe_name != want and exe_name[:-4] != want_stem:
                return True
        finally:
            kernel32.CloseHandle(hproc)

        rect = wt.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(rect))
        area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
        if area < 120 * 80 and not user32.IsIconic(hwnd):
            return True
        tbuf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, tbuf, 256)
        matches.append((area, hwnd, tbuf.value, pid.value))
        return True

    user32.EnumWindows(enum_proc(_cb), 0)
    if not matches:
        raise RuntimeError(f"Window not found for {app_exe!r}")
    matches.sort(reverse=True)
    _, hwnd, title, pid = matches[0]

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        time.sleep(0.12)
    if maximize:
        user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
        time.sleep(0.18)

    cur_tid = kernel32.GetCurrentThreadId()
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, fg_tid, True)
    if tgt_tid and tgt_tid != cur_tid and tgt_tid != fg_tid:
        user32.AttachThreadInput(cur_tid, tgt_tid, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    if tgt_tid and tgt_tid != cur_tid and tgt_tid != fg_tid:
        user32.AttachThreadInput(cur_tid, tgt_tid, False)
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, fg_tid, False)
    # TOPMOST pulse fallback if foreground lock resisted
    fg_pid = wt.DWORD(0)
    now_fg = user32.GetForegroundWindow()
    if now_fg:
        user32.GetWindowThreadProcessId(now_fg, ctypes.byref(fg_pid))
    if fg_pid.value != pid:
        user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0043)  # HWND_TOPMOST | NOMOVE | NOSIZE | SHOWWINDOW
        user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0043)  # HWND_NOTOPMOST
        user32.SetForegroundWindow(hwnd)
    time.sleep(0.08)

    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    crect = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(crect))
    return {
        "hwnd": hwnd,
        "pid": pid,
        "title": title,
        "origin_x": pt.x,
        "origin_y": pt.y,
        "width": max(1, crect.right - crect.left),
        "height": max(1, crect.bottom - crect.top),
    }


def _win32_click_abs(px: int, py: int, button: str = "left", clicks: int = 1) -> None:
    _check_windows_escape_abort()
    user32 = ctypes.windll.user32
    vx = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
    vy = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
    vw = max(1, user32.GetSystemMetrics(78))  # SM_CXVIRTUALSCREEN
    vh = max(1, user32.GetSystemMetrics(79))  # SM_CYVIRTUALSCREEN
    dx = max(0, min(65535, int(((px - vx) * 65535 + vw // 2) // vw)))
    dy = max(0, min(65535, int(((py - vy) * 65535 + vh // 2) // vh)))

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wt.LONG),
            ("dy", wt.LONG),
            ("mouseData", wt.DWORD),
            ("dwFlags", wt.DWORD),
            ("time", wt.DWORD),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", INPUT_UNION)]

    def _send(flags: int) -> None:
        inp = INPUT(0, INPUT_UNION(mi=MOUSEINPUT(dx, dy, 0, flags, 0, None)))
        if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
            raise RuntimeError("SendInput(mouse) failed")

    base = 0x0001 | 0x8000 | 0x4000  # MOVE | ABSOLUTE | VIRTUALDESK
    down, up = (0x0008, 0x0010) if button == "right" else (0x0002, 0x0004)
    _send(base)
    time.sleep(0.04)
    for i in range(max(1, min(3, clicks))):
        _check_windows_escape_abort()
        _send(base | down)
        time.sleep(0.025)
        _send(base | up)
        if i + 1 < clicks:
            time.sleep(0.06)
    time.sleep(0.06)


def _win32_send_key_chord(chord: str) -> None:
    _check_windows_escape_abort()
    parts = [p.strip().lower() for p in chord.split("+") if p.strip()]
    if any(p in BLOCKED_HOTKEY_PARTS for p in parts):
        raise PermissionError(f"Blocked Win/Meta hotkey: {chord!r}")
    if set(parts) >= {"ctrl", "alt", "delete"}:
        raise PermissionError("Blocked Ctrl+Alt+Del hotkey")

    vk_map = {
        "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10,
        "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
        "tab": 0x09, "space": 0x20, "backspace": 0x08, "delete": 0x2E,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    }
    vks: list[int] = []
    for p in parts:
        if p in vk_map:
            vks.append(vk_map[p])
        elif len(p) == 1 and p.isalnum():
            vks.append(ord(p.upper()))
        else:
            raise ValueError(f"Unsupported key token {p!r} in {chord!r}")

    user32 = ctypes.windll.user32
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.015)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, 0x0002, 0)
        time.sleep(0.015)


def _win32_list_app_hwnds(app_exe: str) -> list[int]:
    """Lists visible HWNDs belonging to app_exe (popups/dialogs first, main window last) without touching other processes."""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    want = app_exe.lower()
    want_stem = want[:-4] if want.endswith(".exe") else want
    found: list[tuple[int, int]] = []
    enum_proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == 0:
            return True
        hproc = kernel32.OpenProcess(0x1000, False, pid.value)
        if not hproc:
            return True
        try:
            buf = ctypes.create_unicode_buffer(512)
            sz = wt.DWORD(512)
            if not kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(sz)):
                return True
            exe_name = Path(buf.value).name.lower()
            if exe_name != want and exe_name[:-4] != want_stem:
                return True
        finally:
            kernel32.CloseHandle(hproc)

        cls = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls, 128)
        if cls.value == "SysShadow":
            return True
        rect = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = max(0, rect.right - rect.left)
        h = max(0, rect.bottom - rect.top)
        if w >= 30 and h >= 24:
            found.append((w * h, hwnd))
        return True

    user32.EnumWindows(enum_proc(_cb), 0)
    # Smallest first = menus/popups/dialogs scanned before the main window!
    found.sort(key=lambda item: item[0])
    return [hwnd for _, hwnd in found]


def _run_ps_uia(app_exe: str, step: dict[str, Any], win_info: dict[str, Any] | None = None) -> dict[str, Any]:
    hwnds = _win32_list_app_hwnds(app_exe)
    if not hwnds:
        return {"ok": False, "error": f"No visible window found for {app_exe}"}
    env = os.environ.copy()
    names = step.get("name")
    if isinstance(names, str):
        names_list = [names]
    elif isinstance(names, list):
        names_list = [str(n) for n in names if str(n).strip()]
    else:
        names_list = []
    env["VS_TARGET_APP"] = app_exe
    env["VS_HWNDS"] = ",".join(str(h) for h in hwnds)
    env["VS_UIA_ID"] = str(step.get("uia_id") or "")
    env["VS_UIA_ROLE"] = str(step.get("uia_role") or "")
    env["VS_NAMES_JSON"] = json.dumps(names_list, ensure_ascii=False)
    env["VS_MENU_INDEX"] = str(step["menu_index"]) if step.get("menu_index") is not None else ""
    env["VS_ACTION"] = str(step.get("action") or "")
    rel_xy = step.get("rel_xy")
    if win_info and isinstance(rel_xy, (list, tuple)) and len(rel_xy) == 2:
        env["VS_HINT_X"] = str(round(win_info["origin_x"] + float(rel_xy[0]) * win_info["width"], 1))
        env["VS_HINT_Y"] = str(round(win_info["origin_y"] + float(rel_xy[1]) * win_info["height"], 1))
    else:
        env["VS_HINT_X"] = ""
        env["VS_HINT_Y"] = ""
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_UIA_HELPER],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
    )
    out = (proc.stdout or "").strip()
    if not out:
        return {"ok": False, "error": (proc.stderr or "empty UIA response").strip()}
    return dict(json.loads(out))


def _capture_window_png(win: dict[str, Any], out_path: Path, draw_grid: bool = False) -> Path:
    from PIL import ImageDraw, ImageGrab

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bbox = (win["origin_x"], win["origin_y"], win["origin_x"] + win["width"], win["origin_y"] + win["height"])
    img = ImageGrab.grab(bbox=bbox)
    if draw_grid:
        draw = ImageDraw.Draw(img)
        w, h = img.size
        cols, rows = 8, 6
        for c in range(1, cols):
            x = int(w * c / cols)
            draw.line([(x, 0), (x, h)], fill=(167, 139, 250), width=1)
        for r in range(1, rows):
            y = int(h * r / rows)
            draw.line([(0, y), (w, y)], fill=(167, 139, 250), width=1)
        for r in range(rows):
            for c in range(cols):
                label = f"{chr(65 + c)}{r + 1}"
                x = int(w * c / cols) + 6
                y = int(h * r / rows) + 4
                draw.rectangle([x - 2, y - 1, x + 24, y + 14], fill=(13, 11, 11))
                draw.text((x, y), label, fill=(167, 139, 250))
    img.save(out_path)
    return out_path


def _find_ocr_target(win: dict[str, Any], needles: list[str], tmp_png: Path) -> dict[str, Any] | None:
    _capture_window_png(win, tmp_png, draw_grid=False)
    env = os.environ.copy()
    env["VS_OCR_IMAGE"] = str(tmp_png.resolve())
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_WINRT_OCR_HELPER],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
    )
    raw = (proc.stdout or "").strip()
    if not raw:
        return None
    data = json.loads(raw)
    if not data.get("ok"):
        return None
    low_needles = [n.strip().lower() for n in needles if n.strip()]
    for line in data.get("lines") or []:
        txt = str(line.get("text") or "").lower()
        if any(n in txt for n in low_needles):
            return {
                "text": line["text"],
                "screen_x": int(win["origin_x"] + float(line["x"]) + float(line["w"]) * 0.5),
                "screen_y": int(win["origin_y"] + float(line["y"]) + float(line["h"]) * 0.5),
            }
    return None


def run_recipe(args: argparse.Namespace) -> dict[str, Any]:
    plan_path = Path(args.plan).resolve()
    recipe = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    if not isinstance(recipe, dict) or not isinstance(recipe.get("steps"), list):
        raise ValueError("Recipe YAML must contain a 'steps' list")

    app_raw = str(recipe.get("app") or "").strip()
    app_exe = _assert_safe_app(app_raw) if app_raw else ""
    steps: list[dict[str, Any]] = list(recipe["steps"])
    start_step = max(1, int(args.start_step))

    if args.dry_run:
        return {
            "ok": True,
            "status": "dry_run",
            "mode": "desktop",
            "os": platform.system(),
            "plan": str(plan_path),
            "app": app_exe,
            "steps_total": len(steps),
            "start_step": start_step,
        }

    is_win = platform.system() == "Windows"
    grid_path = Path(args.hitl_grid).resolve()
    ocr_tmp = grid_path.parent / "_ocr_probe.png"
    win_info: dict[str, Any] | None = None
    executed: list[dict[str, Any]] = []

    for idx, step in enumerate(steps, start=1):
        if idx < start_step:
            continue
        _check_windows_escape_abort()
        action = str(step.get("action") or "").strip().lower()
        label = str(step.get("label") or action)

        if action == "config_json":
            res = _apply_config_json(step)
            executed.append({"step": idx, "action": "config_json", "ok": True, **res})
            continue

        if action == "hitl":
            reason = str(step.get("reason") or label)
            if is_win and app_exe:
                try:
                    win_info = _win32_find_and_focus_window(app_exe, maximize=False)
                except Exception:
                    pass
            return {
                "ok": True,
                "status": "hitl",
                "blocker": "planned_hitl",
                "step": idx,
                "reason": reason,
                "app": app_exe,
                "resume_step": idx + 1,
                "executed": executed,
            }

        if not is_win:
            return {
                "ok": True,
                "status": "hitl",
                "blocker": "non_windows_gui",
                "step": idx,
                "reason": f"Desktop GUI step {idx} ({label}) requires manual confirmation on {platform.system()}.",
                "app": app_exe,
                "resume_step": idx + 1,
                "executed": executed,
            }

        if action == "sleep":
            time.sleep(max(0.05, int(step.get("ms") or 300) / 1000.0))
            executed.append({"step": idx, "action": "sleep", "ok": True})
            continue

        step_app = _assert_safe_app(str(step.get("app") or app_exe))
        if action == "focus":
            try:
                win_info = _win32_find_and_focus_window(step_app, maximize=bool(step.get("maximize", True)))
            except Exception as exc:
                return {
                    "ok": True,
                    "status": "hitl",
                    "blocker": "app_not_open",
                    "step": idx,
                    "reason": f"Open {step_app} first ({exc}).",
                    "app": step_app,
                    "resume_step": idx,
                    "executed": executed,
                }
            executed.append({"step": idx, "action": "focus", "ok": True, "hwnd": win_info["hwnd"], "title": win_info["title"]})
            continue

        if win_info is None:
            win_info = _win32_find_and_focus_window(step_app, maximize=False)

        if action == "press":
            _win32_send_key_chord(str(step.get("key") or ""))
            time.sleep(0.2)
            executed.append({"step": idx, "action": "press", "key": step.get("key"), "ok": True})
            continue

        if action in {"click", "verify", "uia_invoke"}:
            # Tier 1: Native Windows UI Automation (automation_id -> role+name -> menu_index)
            used_method = ""
            target_xy: tuple[int, int] | None = None
            uia_meta: dict[str, Any] | None = None

            if any(step.get(k) is not None for k in ("uia_id", "uia_role", "name", "menu_index")):
                uia_res = _run_ps_uia(step_app, step, win_info)
                if uia_res.get("ok"):
                    uia_meta = uia_res
                    r = uia_res["rect"]
                    target_xy = (int(round(r["x"] + r["w"] * 0.5)), int(round(r["y"] + r["h"] * 0.5)))
                    used_method = "uia"

            # Tier 2a: Offline Windows.Media.Ocr (resolution/DPI/language resilient for Unity/DirectX)
            if target_xy is None and step.get("ocr"):
                needles = step["ocr"] if isinstance(step["ocr"], list) else [str(step["ocr"])]
                hit = _find_ocr_target(win_info, [str(n) for n in needles], ocr_tmp)
                if hit:
                    target_xy = (hit["screen_x"], hit["screen_y"])
                    used_method = "winrt_ocr"

            # Tier 2b: Maximize + rel_xy fallback (when allowed by recipe uses_vision or explicit rel_xy)
            if target_xy is None and isinstance(step.get("rel_xy"), list) and len(step["rel_xy"]) == 2 and (recipe.get("uses_vision") or step.get("allow_rel_xy")):
                rx, ry = float(step["rel_xy"][0]), float(step["rel_xy"][1])
                target_xy = (
                    int(round(win_info["origin_x"] + rx * win_info["width"])),
                    int(round(win_info["origin_y"] + ry * win_info["height"])),
                )
                used_method = "rel_xy"

            if target_xy is None:
                _capture_window_png(win_info, grid_path, draw_grid=True)
                return {
                    "ok": True,
                    "status": "hitl",
                    "blocker": "control_not_found",
                    "step": idx,
                    "reason": f"Could not deterministically locate step {idx} ({label}) in {step_app}. Saved grid screenshot for fast human or agent follow-up.",
                    "app": step_app,
                    "grid_screenshot": str(grid_path),
                    "resume_step": idx + 1,
                    "executed": executed,
                }

            if action == "verify":
                executed.append({
                    "step": idx,
                    "action": "verify",
                    "method": used_method,
                    "value": (uia_meta or {}).get("value", ""),
                    "toggle_state": (uia_meta or {}).get("toggle_state", ""),
                    "ok": True,
                })
                continue

            if action == "uia_invoke" and uia_meta and uia_meta.get("invoked"):
                time.sleep(0.25)
                executed.append({"step": idx, "action": "uia_invoke", "method": "uia_pattern", "ok": True})
                continue

            _win32_click_abs(target_xy[0], target_xy[1], button=str(step.get("button") or "left"), clicks=int(step.get("clicks") or 1))
            time.sleep(float(step.get("wait_s") or 0.35))

            if step.get("expect_ocr"):
                needles = step["expect_ocr"] if isinstance(step["expect_ocr"], list) else [str(step["expect_ocr"])]
                if _find_ocr_target(win_info, [str(n) for n in needles], ocr_tmp) is None:
                    _capture_window_png(win_info, grid_path, draw_grid=True)
                    return {
                        "ok": True,
                        "status": "hitl",
                        "blocker": "expect_ocr_failed",
                        "step": idx,
                        "reason": f"Clicked step {idx} ({label}), but expected UI text {needles} did not appear.",
                        "app": step_app,
                        "grid_screenshot": str(grid_path),
                        "resume_step": idx + 1,
                        "executed": executed,
                    }

            executed.append({"step": idx, "action": action, "method": used_method, "xy": list(target_xy), "ok": True})
            continue

        raise ValueError(f"Unsupported desktop replay action: {action!r}")

    if ocr_tmp.exists():
        ocr_tmp.unlink(missing_ok=True)
    return {
        "ok": True,
        "status": "completed",
        "mode": "desktop",
        "app": app_exe,
        "steps_executed": len(executed),
        "executed": executed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic Desktop Replay runner (Config -> UIA -> WinRT OCR -> HITL)")
    parser.add_argument("plan", help="Path to si-recipe.yaml (mode: desktop)")
    parser.add_argument("--start-step", type=int, default=1)
    parser.add_argument("--hitl-grid", default="tmp/video-skill/desktop-hitl-grid.png")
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
