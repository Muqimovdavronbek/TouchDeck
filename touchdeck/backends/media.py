"""Universal Linux media control backend (MPRIS2 D-Bus + playerctl + uinput/xdotool fallback)."""

from __future__ import annotations

import shutil
import subprocess
from typing import Callable


class MediaBackend:
    """Controls video/audio playback & scrubbing across browsers, VLC, MPV, Spotify, etc."""

    def __init__(self, emit_shortcut: Callable[[str], bool] | None = None) -> None:
        self._emit_shortcut = emit_shortcut

    def _get_mpris_players(self) -> list[tuple[str, str]]:
        """Return list of (bus_name, status) sorted with Playing players first."""
        players: list[tuple[str, str]] = []
        try:
            import dbus  # type: ignore

            bus = dbus.SessionBus()
            names = bus.list_names()
            for name in names:
                if str(name).startswith("org.mpris.MediaPlayer2."):
                    status = "Stopped"
                    try:
                        obj = bus.get_object(name, "/org/mpris/MediaPlayer2")
                        props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
                        status = str(props.Get("org.mpris.MediaPlayer2.Player", "PlaybackStatus"))
                    except Exception:
                        pass
                    players.append((str(name), status))
        except Exception:
            pass
        order = {"Playing": 0, "Paused": 1, "Stopped": 2}
        players.sort(key=lambda item: order.get(item[1], 3))
        return players

    def active_player_name(self) -> str:
        players = self._get_mpris_players()
        if not players:
            return "none"
        short = players[0][0].replace("org.mpris.MediaPlayer2.", "")
        return f"{short} ({players[0][1]})"

    def _call_mpris(self, method: str, *args: object) -> bool:
        try:
            import dbus  # type: ignore

            players = self._get_mpris_players()
            if not players:
                return False
            bus = dbus.SessionBus()
            obj = bus.get_object(players[0][0], "/org/mpris/MediaPlayer2")
            iface = dbus.Interface(obj, "org.mpris.MediaPlayer2.Player")
            getattr(iface, method)(*args)
            return True
        except Exception:
            return False

    def _send_key_fallback(self, uinput_key: str, xdo_key: str) -> bool:
        if self._emit_shortcut and self._emit_shortcut(uinput_key):
            return True
        if shutil.which("xdotool"):
            try:
                subprocess.Popen(
                    ["xdotool", "key", "--clearmodifiers", xdo_key],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            except Exception:
                pass
        return False

    def play_pause(self) -> bool:
        if self._call_mpris("PlayPause"):
            return True
        if shutil.which("playerctl"):
            try:
                r = subprocess.run(["playerctl", "play-pause"], timeout=1.0)
                if r.returncode == 0:
                    return True
            except Exception:
                pass
        return self._send_key_fallback("playpause", "XF86AudioPlay")

    def next_track(self) -> bool:
        if self._call_mpris("Next"):
            return True
        if shutil.which("playerctl"):
            try:
                if subprocess.run(["playerctl", "next"], timeout=1.0).returncode == 0:
                    return True
            except Exception:
                pass
        return self._send_key_fallback("nextsong", "XF86AudioNext")

    def prev_track(self) -> bool:
        if self._call_mpris("Previous"):
            return True
        if shutil.which("playerctl"):
            try:
                if subprocess.run(["playerctl", "previous"], timeout=1.0).returncode == 0:
                    return True
            except Exception:
                pass
        return self._send_key_fallback("previoussong", "XF86AudioPrev")

    def seek(self, delta_seconds: float, method: str = "auto") -> bool:
        """Seek forward/backward in active video or audio player."""
        if method in ("auto", "mpris"):
            try:
                import dbus  # type: ignore

                players = self._get_mpris_players()
                if players:
                    bus = dbus.SessionBus()
                    obj = bus.get_object(players[0][0], "/org/mpris/MediaPlayer2")
                    props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
                    can_seek = True
                    try:
                        can_seek = bool(props.Get("org.mpris.MediaPlayer2.Player", "CanSeek"))
                    except Exception:
                        pass
                    if can_seek:
                        iface = dbus.Interface(obj, "org.mpris.MediaPlayer2.Player")
                        iface.Seek(dbus.Int64(int(delta_seconds * 1_000_000)))
                        return True
            except Exception:
                pass
            if method == "mpris":
                return False

        # Fallback to arrow keys (works on YouTube, browser players, VLC, MPV, etc.)
        if delta_seconds >= 0:
            return self._send_key_fallback("right", "Right")
        return self._send_key_fallback("left", "Left")
