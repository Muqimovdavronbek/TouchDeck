"""Universal Linux action runner (apps, screenshots, show desktop, workspaces, custom commands)."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from typing import Callable

from touchdeck.backends.audio import AudioBackend
from touchdeck.backends.media import MediaBackend


class ActionRunner:
    """Dispatches button taps and bottom-bar actions cleanly on any Linux desktop environment."""

    def __init__(
        self,
        audio: AudioBackend,
        media: MediaBackend,
        emit_shortcut: Callable[[str], bool] | None = None,
        emit_scroll: Callable[[int], bool] | None = None,
    ) -> None:
        self.audio = audio
        self.media = media
        self._emit_shortcut = emit_shortcut
        self._emit_scroll = emit_scroll

    @staticmethod
    def _spawn(cmd: list[str]) -> bool:
        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except Exception:
            return False

    @staticmethod
    def _spawn_first(candidates: list[list[str]]) -> bool:
        for cmd in candidates:
            if shutil.which(cmd[0]):
                if ActionRunner._spawn(cmd):
                    return True
        return False

    def send_shortcut(self, combo: str) -> bool:
        if self._emit_shortcut and self._emit_shortcut(combo):
            return True
        if shutil.which("xdotool"):
            xdo = combo.replace("super", "Super_L").replace("meta", "Super_L")
            return self._spawn(["xdotool", "key", "--clearmodifiers", xdo])
        return False

    def scroll(self, delta: int) -> None:
        if delta == 0:
            return
        if self._emit_scroll and self._emit_scroll(delta):
            return
        if shutil.which("xdotool"):
            btn = "4" if delta > 0 else "5"
            self._spawn(["xdotool", "click", "--repeat", str(abs(delta)), btn])

    def switch_workspace(self, direction: int) -> None:
        key = "ctrl+alt+right" if direction > 0 else "ctrl+alt+left"
        self.send_shortcut(key)

    def switch_window(self, direction: int) -> None:
        key = "alt+tab" if direction > 0 else "alt+shift+tab"
        self.send_shortcut(key)

    def execute_button(self, btn_cfg: dict[str, object]) -> bool:
        action = str(btn_cfg.get("action", ""))
        command = str(btn_cfg.get("command", "")).strip()

        if action == "text_editor":
            return self._spawn_first([
                ["gnome-text-editor"],
                ["gedit"],
                ["kate"],
                ["mousepad"],
                ["xed"],
                ["pluma"],
                ["leafpad"],
                ["code"],
            ])

        if action == "screenshot":
            desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
            if "gnome" in desktop:
                if self._spawn_first([["gnome-screenshot", "-i"]]):
                    return True
                # GNOME 42+ built-in interactive screenshot UI via Print key
                if self.send_shortcut("print"):
                    return True
            if "kde" in desktop and shutil.which("spectacle"):
                return self._spawn(["spectacle"])
            return self._spawn_first([
                ["flameshot", "gui"],
                ["gnome-screenshot", "-i"],
                ["spectacle"],
                ["xfce4-screenshooter"],
                ["mate-screenshot", "-i"],
                ["grim"],
                ["scrot"],
            ]) or self.send_shortcut("print")

        if action == "show_desktop":
            if shutil.which("wmctrl"):
                try:
                    cur = subprocess.run(["wmctrl", "-m"], capture_output=True, text=True, timeout=1.0)
                    state = "off" if "mode: ON" in cur.stdout else "on"
                    return self._spawn(["wmctrl", "-k", state])
                except Exception:
                    pass
            return self.send_shortcut("super+d")

        if action == "play_pause":
            return self.media.play_pause()

        if action == "toggle_mute":
            self.audio.toggle_mute()
            return True

        if action == "next_track":
            return self.media.next_track()

        if action == "prev_track":
            return self.media.prev_track()

        if action == "terminal":
            return self._spawn_first([
                ["kgx"],
                ["gnome-terminal"],
                ["konsole"],
                ["xfce4-terminal"],
                ["kitty"],
                ["alacritty"],
                ["wezterm"],
                ["qterminal"],
                ["x-terminal-emulator"],
                ["xterm"],
            ])

        if action == "browser":
            return self._spawn(["xdg-open", "https://"])

        if action == "file_manager":
            return self._spawn(["xdg-open", str(os.path.expanduser("~"))])

        if action == "lock_screen":
            return self._spawn_first([
                ["loginctl", "lock-session"],
                ["xdg-screensaver", "lock"],
                ["dm-tool", "lock"],
            ])

        if action == "custom_command" and command:
            try:
                subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return True
            except Exception:
                return False

        if action == "shortcut" and command:
            return self.send_shortcut(command)

        if command:
            try:
                return self._spawn(shlex.split(command))
            except Exception:
                return False

        return False
