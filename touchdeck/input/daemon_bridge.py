"""Bridge between the native C touchdeck-inputd binary and the Qt main loop."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable

# Linux evdev keycodes (from <linux/input-event-codes.h>)
TRIGGER_KEYCODES: dict[str, int] = {
    "left_ctrl": 29,
    "right_ctrl": 97,
    "left_alt": 56,
    "right_alt": 100,
    "left_super": 125,
    "right_super": 126,
    "caps_lock": 58,
    "right_shift": 54,
}

# Common uinput keycodes for emitting shortcuts
KEY_NAME_TO_CODE: dict[str, int] = {
    "esc": 1, "tab": 15, "enter": 28, "space": 57,
    "ctrl": 29, "left_ctrl": 29, "right_ctrl": 97,
    "shift": 42, "left_shift": 42, "right_shift": 54,
    "alt": 56, "left_alt": 56, "right_alt": 100,
    "super": 125, "meta": 125, "win": 125,
    "up": 103, "down": 108, "left": 105, "right": 106,
    "pageup": 104, "pagedown": 109,
    "playpause": 164, "nextsong": 163, "previoussong": 165,
    "mute": 113, "volumedown": 114, "volumeup": 115,
    "print": 99, "sysrq": 99,
    "a": 30, "b": 48, "c": 46, "d": 32, "e": 18, "f": 33, "g": 34,
    "h": 35, "i": 23, "j": 36, "k": 37, "l": 38, "m": 50, "n": 49,
    "o": 24, "p": 25, "q": 16, "r": 19, "s": 31, "t": 20, "u": 22,
    "v": 47, "w": 17, "x": 45, "y": 21, "z": 44,
    "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63, "f6": 64,
    "f7": 65, "f8": 66, "f9": 67, "f10": 68, "f11": 87, "f12": 88,
}


def find_daemon_binary() -> Path | None:
    """Locate touchdeck-inputd binary across repo, installed paths, or PATH."""
    here = Path(__file__).resolve().parents[2]
    candidates = [
        here / "native" / "touchdeck-inputd",
        Path("/usr/lib/touchdeck/touchdeck-inputd"),
        Path("/usr/local/lib/touchdeck/touchdeck-inputd"),
        Path("/usr/bin/touchdeck-inputd"),
        Path("/usr/local/bin/touchdeck-inputd"),
    ]
    for p in candidates:
        if p.exists() and os.access(p, os.X_OK):
            return p
    found = shutil.which("touchdeck-inputd")
    return Path(found) if found else None


class InputDaemonBridge:
    """Manages the touchdeck-inputd child process and parses JSON-line events."""

    def __init__(
        self,
        on_active: Callable[[bool], None] | None = None,
        on_touch: Callable[[float, float, bool, int], None] | None = None,
        on_devices: Callable[[dict[str, Any]], None] | None = None,
        on_combo_cancel: Callable[[], None] | None = None,
    ) -> None:
        self.on_active = on_active
        self.on_touch = on_touch
        self.on_devices = on_devices
        self.on_combo_cancel = on_combo_cancel

        self._proc: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._running = False

        self.status: dict[str, Any] = {
            "running": False,
            "binary": "",
            "touchpads": [],
            "keyboards": [],
            "uinput": False,
            "permission_denied": 0,
            "error": "",
        }

    def start(self, general_cfg: dict[str, Any]) -> bool:
        binary = find_daemon_binary()
        if not binary:
            self.status["error"] = "touchdeck-inputd binary not found"
            self.status["running"] = False
            return False

        self.stop()
        try:
            self._proc = subprocess.Popen(
                [str(binary)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except OSError as exc:
            self.status["error"] = str(exc)
            self.status["running"] = False
            return False

        self._running = True
        self.status["binary"] = str(binary)
        self.status["running"] = True
        self.status["error"] = ""

        self.apply_config(general_cfg)

        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._running = False
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.write("QUIT\n")
                    proc.stdin.flush()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self.status["running"] = False

    def _send(self, line: str) -> None:
        with self._lock:
            if self._proc and self._proc.stdin and self._proc.poll() is None:
                try:
                    self._proc.stdin.write(line.strip() + "\n")
                    self._proc.stdin.flush()
                except Exception:
                    pass

    def apply_config(self, general_cfg: dict[str, Any]) -> None:
        key_name = str(general_cfg.get("trigger_key", "left_ctrl"))
        keycode = TRIGGER_KEYCODES.get(key_name, 29)
        mode = str(general_cfg.get("trigger_mode", "hold"))
        grab = 1 if general_cfg.get("grab_touchpad", True) else 0
        enabled = 1 if general_cfg.get("enabled", True) else 0

        self._send(f"KEY {keycode}")
        self._send(f"MODE {mode}")
        self._send(f"GRAB {grab}")
        self._send(f"ENABLED {enabled}")

    def rescan(self) -> None:
        self._send("RESCAN")

    def emit_shortcut(self, combo: str) -> bool:
        """Emit a keyboard shortcut via uinput (e.g. 'super+d', 'left', 'playpause')."""
        if not self.status.get("uinput"):
            return False
        parts = [p.strip().lower() for p in combo.replace("-", "+").split("+") if p.strip()]
        codes = [str(KEY_NAME_TO_CODE[p]) for p in parts if p in KEY_NAME_TO_CODE]
        if not codes:
            return False
        self._send("EMIT " + "+".join(codes))
        return True

    def emit_scroll(self, delta: int) -> bool:
        if not self.status.get("uinput") or delta == 0:
            return False
        self._send(f"SCROLL {int(delta)}")
        return True

    def _read_loop(self) -> None:
        proc = self._proc
        if not proc or not proc.stdout:
            return
        try:
            for raw_line in proc.stdout:
                if not self._running:
                    break
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                mtype = msg.get("type")
                if mtype == "active" and self.on_active:
                    self.on_active(bool(msg.get("value", False)))
                elif mtype == "touch" and self.on_touch:
                    self.on_touch(
                        float(msg.get("x", 0.5)),
                        float(msg.get("y", 0.5)),
                        bool(msg.get("down", False)),
                        int(msg.get("fingers", 0)),
                    )
                elif mtype == "devices":
                    self.status["touchpads"] = msg.get("touchpads", [])
                    self.status["keyboards"] = msg.get("keyboards", [])
                    self.status["uinput"] = bool(msg.get("uinput", False))
                    self.status["permission_denied"] = int(msg.get("permission_denied", 0))
                    if self.on_devices:
                        self.on_devices(dict(self.status))
                elif mtype == "combo_cancel" and self.on_combo_cancel:
                    self.on_combo_cancel()
        except Exception:
            pass
        finally:
            self.status["running"] = False
