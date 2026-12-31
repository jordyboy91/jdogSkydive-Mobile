"""Local MCP bridge for speech-capable AI clients.

The server uses stdio only: it opens no network listener and never runs a shell.
Read-only status/screenshot tools work by default. Input tools require
--enable-control on the command line and an unlocked interactive Windows session.
"""
from __future__ import annotations

import argparse
import io
import os
import platform
import subprocess
import time
from typing import Any

from mcp.server.fastmcp import FastMCP, Image
import pyautogui

APP = "Skydive Renfield Agent Bridge"
MAX_TEXT = 2000
ALLOWED_APPS = {
    "calculator": "calc.exe",
    "notepad": "notepad.exe",
    "file explorer": "explorer.exe",
    "explorer": "explorer.exe",
    "settings": "ms-settings:",
    "edge": "msedge.exe",
    "chrome": "chrome.exe",
    "vscode": "code.exe",
}
ALLOWED_HOTKEYS = {
    ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"), ("ctrl", "a"),
    ("ctrl", "f"), ("ctrl", "l"), ("ctrl", "s"),
    ("alt", "tab"), ("win", "d"), ("win", "e"),
    ("ctrl", "shift", "esc"),
}

mcp = FastMCP(APP)
CONTROL_ENABLED = False


def _windows_unlocked() -> bool:
    if os.name != "nt":
        return False
    import ctypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.OpenInputDesktop.restype = ctypes.c_void_p
    user32.OpenInputDesktop.argtypes = [ctypes.c_uint, ctypes.c_bool, ctypes.c_uint]
    desktop = user32.OpenInputDesktop(0, False, 0x0001)
    if not desktop:
        return False
    user32.CloseDesktop.argtypes = [ctypes.c_void_p]
    user32.CloseDesktop.restype = ctypes.c_bool
    user32.CloseDesktop(desktop)
    return True


def _require_control() -> None:
    if not CONTROL_ENABLED:
        raise PermissionError("PC control is disabled. Restart this bridge with --enable-control after reviewing the requested actions.")
    if not _windows_unlocked():
        raise PermissionError("Windows is locked or no interactive desktop is available.")


@mcp.tool()
def pc_status() -> dict[str, Any]:
    """Return basic host status without changing the PC."""
    return {
        "app": APP,
        "platform": platform.platform(),
        "control_enabled": CONTROL_ENABLED,
        "desktop_unlocked": _windows_unlocked(),
        "screen_size": list(pyautogui.size()) if os.name == "nt" else None,
        "timestamp": int(time.time()),
    }


@mcp.tool()
def capture_screen() -> Image:
    """Capture the current Windows desktop and return it as a PNG image."""
    if os.name != "nt" or not _windows_unlocked():
        raise PermissionError("An unlocked Windows desktop is required.")
    output = io.BytesIO()
    pyautogui.screenshot().save(output, format="PNG")
    return Image(data=output.getvalue(), mimeType="image/png")


@mcp.tool()
def click_screen(x: float, y: float) -> str:
    """Click a normalized screen position (0.0 to 1.0). Requires --enable-control."""
    _require_control()
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError("x and y must be between 0 and 1.")
    width, height = pyautogui.size()
    pyautogui.click(round(x * (width - 1)), round(y * (height - 1)))
    return f"Clicked normalized position ({x:.3f}, {y:.3f})."


@mcp.tool()
def type_text(text: str) -> str:
    """Type literal text into the focused app. Requires --enable-control."""
    _require_control()
    if not isinstance(text, str) or not text or len(text) > MAX_TEXT:
        raise ValueError(f"Text must contain 1 to {MAX_TEXT} characters.")
    pyautogui.write(text, interval=0.005)
    return f"Typed {len(text)} characters into the focused application."


@mcp.tool()
def press_allowed_hotkey(keys: list[str]) -> str:
    """Press one of a small, documented safe hotkey allowlist. Requires --enable-control."""
    _require_control()
    combo = tuple(k.strip().lower() for k in keys)
    if combo not in ALLOWED_HOTKEYS:
        raise ValueError("That hotkey is not on the allowlist.")
    pyautogui.hotkey(*combo)
    return "Pressed " + " + ".join(combo) + "."


@mcp.tool()
def open_allowed_app(name: str) -> str:
    """Open a known application by friendly name; arbitrary commands are never accepted."""
    _require_control()
    key = name.strip().lower()
    if key not in ALLOWED_APPS:
        raise ValueError("App is not allowlisted. Available: " + ", ".join(sorted(ALLOWED_APPS)))
    target = ALLOWED_APPS[key]
    if target.startswith("ms-settings:"):
        os.startfile(target)  # Windows URI handler, fixed allowlisted target
    else:
        subprocess.Popen([target], shell=False, close_fds=True)
    return f"Requested launch of {key}."


@mcp.tool()
def run_voice_intent(transcript: str) -> str:
    """Execute a small deterministic set of spoken commands transcribed by the AI client."""
    if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 500:
        raise ValueError("Transcript must contain 1 to 500 characters.")
    phrase = transcript.strip().lower()
    if phrase in {"status", "pc status", "computer status"}:
        state = pc_status()
        return f"Windows desktop unlocked: {state['desktop_unlocked']}. Control enabled: {state['control_enabled']}."
    if phrase in {"screenshot", "take a screenshot", "capture screen"}:
        capture_screen()
        return "Screenshot captured and returned by the capture_screen tool. Call capture_screen to view it."
    prefixes = ("open ", "launch ", "start ")
    for prefix in prefixes:
        if phrase.startswith(prefix):
            return open_allowed_app(phrase[len(prefix):])
    if phrase in {"show desktop", "minimize all windows"}:
        return press_allowed_hotkey(["win", "d"])
    if phrase == "switch window":
        return press_allowed_hotkey(["alt", "tab"])
    if phrase.startswith("type:"):
        return type_text(transcript.split(":", 1)[1].strip())
    raise ValueError("Command not recognized. Try: status, screenshot, open calculator, open notepad, show desktop, switch window, or type: your text.")


def main() -> None:
    global CONTROL_ENABLED
    parser = argparse.ArgumentParser(description=APP)
    parser.add_argument("--enable-control", action="store_true",
                        help="Enable allowlisted mouse/keyboard/app actions. Omit for read-only mode.")
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("This bridge currently supports Windows 10/11 only.")
    CONTROL_ENABLED = bool(args.enable_control)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
