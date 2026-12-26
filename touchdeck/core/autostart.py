"""XDG Autostart (.config/autostart/touchdeck.desktop) manager for all Linux desktops."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

AUTOSTART_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / "touchdeck.desktop"


def _resolve_exec() -> str:
    installed = shutil.which("touchdeck")
    if installed:
        return f"{installed} --background"
    root = Path(__file__).resolve().parents[2]
    return f"{sys.executable} -m touchdeck --background"


def set_autostart(enabled: bool) -> bool:
    try:
        if enabled:
            AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=TouchDeck\n"
                "Comment=Universal Linux Touchpad Control Panel\n"
                f"Exec={_resolve_exec()}\n"
                "Icon=touchdeck\n"
                "Terminal=false\n"
                "Categories=Utility;Settings;\n"
                "X-GNOME-Autostart-enabled=true\n"
            )
            AUTOSTART_FILE.write_text(content, encoding="utf-8")
        else:
            if AUTOSTART_FILE.exists():
                AUTOSTART_FILE.unlink()
        return True
    except OSError:
        return False


def is_autostart_enabled() -> bool:
    return AUTOSTART_FILE.exists()
