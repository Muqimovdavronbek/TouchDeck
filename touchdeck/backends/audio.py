"""Universal Linux audio backend (PipeWire wpctl -> PulseAudio pactl -> ALSA amixer)."""

from __future__ import annotations

import re
import shutil
import subprocess
import threading


class AudioBackend:
    """Thread-safe, coalesced volume and mute controller supporting all major Linux audio stacks."""

    def __init__(self) -> None:
        self.backend = self._detect_backend()
        self._lock = threading.Lock()
        self._pending_vol: tuple[int, int] | None = None
        self._event = threading.Event()
        self._stop = False
        self._last_vol = 50
        self._last_muted = False
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    @staticmethod
    def _detect_backend() -> str:
        if shutil.which("wpctl"):
            try:
                r = subprocess.run(
                    ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                )
                if r.returncode == 0 and "Volume:" in r.stdout:
                    return "wpctl"
            except Exception:
                pass
        if shutil.which("pactl"):
            try:
                r = subprocess.run(
                    ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                )
                if r.returncode == 0:
                    return "pactl"
            except Exception:
                pass
        if shutil.which("amixer"):
            return "amixer"
        return "none"

    def refresh_backend(self) -> str:
        self.backend = self._detect_backend()
        return self.backend

    def get_state(self) -> tuple[int, bool]:
        """Return (volume_percent, is_muted)."""
        try:
            if self.backend == "wpctl":
                r = subprocess.run(
                    ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                )
                if r.returncode == 0:
                    m = re.search(r"Volume:\s*([0-9.]+)", r.stdout)
                    muted = "[MUTED]" in r.stdout
                    if m:
                        vol = int(round(float(m.group(1)) * 100))
                        self._last_vol, self._last_muted = vol, muted
                        return vol, muted
            elif self.backend == "pactl":
                r1 = subprocess.run(
                    ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                )
                r2 = subprocess.run(
                    ["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                )
                m = re.search(r"(\d+)%", r1.stdout)
                muted = "yes" in r2.stdout.lower()
                if m:
                    vol = int(m.group(1))
                    self._last_vol, self._last_muted = vol, muted
                    return vol, muted
            elif self.backend == "amixer":
                r = subprocess.run(
                    ["amixer", "sget", "Master"],
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                )
                m = re.search(r"\[(\d+)%\]", r.stdout)
                muted = "[off]" in r.stdout.lower()
                if m:
                    vol = int(m.group(1))
                    self._last_vol, self._last_muted = vol, muted
                    return vol, muted
        except Exception:
            pass
        return self._last_vol, self._last_muted

    def set_volume_async(self, percent: int, max_vol: int = 100) -> None:
        clamped = max(0, min(max_vol, int(round(percent))))
        self._last_vol = clamped
        with self._lock:
            self._pending_vol = (clamped, max_vol)
        self._event.set()

    def _apply_volume(self, percent: int, max_vol: int) -> None:
        try:
            if self.backend == "wpctl":
                lim = f"{max_vol / 100.0:.2f}"
                val = f"{percent / 100.0:.2f}"
                subprocess.run(
                    ["wpctl", "set-volume", "-l", lim, "@DEFAULT_AUDIO_SINK@", val],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            elif self.backend == "pactl":
                subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            elif self.backend == "amixer":
                subprocess.run(
                    ["amixer", "-q", "sset", "Master", f"{min(100, percent)}%"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
        except Exception:
            pass

    def toggle_mute(self) -> bool:
        try:
            if self.backend == "wpctl":
                subprocess.run(
                    ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            elif self.backend == "pactl":
                subprocess.run(
                    ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            elif self.backend == "amixer":
                subprocess.run(
                    ["amixer", "-q", "sset", "Master", "toggle"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            _, muted = self.get_state()
            return muted
        except Exception:
            self._last_muted = not self._last_muted
            return self._last_muted

    def _worker_loop(self) -> None:
        while not self._stop:
            self._event.wait(timeout=0.5)
            self._event.clear()
            while True:
                with self._lock:
                    req = self._pending_vol
                    self._pending_vol = None
                if req is None:
                    break
                self._apply_volume(req[0], req[1])

    def close(self) -> None:
        self._stop = True
        self._event.set()
