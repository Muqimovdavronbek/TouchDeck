"""Universal Linux brightness backend (GNOME D-Bus -> KDE D-Bus -> brightnessctl -> sysfs -> xrandr)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
from pathlib import Path


class BrightnessBackend:
    """Thread-safe, coalesced screen brightness controller across all Linux DEs & distros."""

    def __init__(self) -> None:
        self._sysfs_dir: Path | None = None
        self._xrandr_output: str | None = None
        self.backend = self._detect_backend()
        self._lock = threading.Lock()
        self._pending_val: int | None = None
        self._event = threading.Event()
        self._stop = False
        self._last_val = 70
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def _detect_backend(self) -> str:
        # 1. GNOME Settings Daemon Power D-Bus (works passwordless on GNOME Wayland/X11)
        try:
            import dbus  # type: ignore

            bus = dbus.SessionBus()
            obj = bus.get_object(
                "org.gnome.SettingsDaemon.Power",
                "/org/gnome/SettingsDaemon/Power",
            )
            props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
            val = int(props.Get("org.gnome.SettingsDaemon.Power.Screen", "Brightness"))
            if 0 <= val <= 100:
                self._last_val = val
                return "gnome_dbus"
        except Exception:
            pass

        # 2. KDE PowerDevil D-Bus
        try:
            import dbus  # type: ignore

            bus = dbus.SessionBus()
            obj = bus.get_object(
                "org.kde.Solid.PowerManagement",
                "/org/kde/Solid/PowerManagement/Actions/BrightnessControl",
            )
            iface = dbus.Interface(obj, "org.kde.Solid.PowerManagement.Actions.BrightnessControl")
            bmax = int(iface.brightnessMax())
            if bmax > 0:
                cur = int(iface.brightness())
                self._last_val = int(round((cur / bmax) * 100))
                return "kde_dbus"
        except Exception:
            pass

        # 3. brightnessctl CLI
        if shutil.which("brightnessctl"):
            try:
                r = subprocess.run(
                    ["brightnessctl", "info"],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                )
                if r.returncode == 0 and "%" in r.stdout:
                    return "brightnessctl"
            except Exception:
                pass

        # 4. Direct sysfs backlight (/sys/class/backlight/*)
        bl_root = Path("/sys/class/backlight")
        if bl_root.exists():
            for entry in sorted(bl_root.iterdir()):
                bfile = entry / "brightness"
                mfile = entry / "max_brightness"
                if bfile.exists() and mfile.exists() and os.access(bfile, os.W_OK):
                    self._sysfs_dir = entry
                    return "sysfs"

        # 5. xrandr software brightness fallback (X11 / desktop monitors)
        if shutil.which("xrandr") and os.environ.get("DISPLAY"):
            try:
                r = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=1.5)
                if r.returncode == 0:
                    m = re.search(r"^(\S+)\s+connected\s+primary", r.stdout, re.MULTILINE)
                    if not m:
                        m = re.search(r"^(\S+)\s+connected", r.stdout, re.MULTILINE)
                    if m:
                        self._xrandr_output = m.group(1)
                        return "xrandr"
            except Exception:
                pass

        # Read-only sysfs (for reporting only, still displays info)
        if bl_root.exists():
            for entry in sorted(bl_root.iterdir()):
                if (entry / "brightness").exists() and (entry / "max_brightness").exists():
                    self._sysfs_dir = entry
                    return "sysfs_readonly"

        return "none"

    def refresh_backend(self) -> str:
        self.backend = self._detect_backend()
        return self.backend

    def get_brightness(self) -> int:
        try:
            if self.backend == "gnome_dbus":
                import dbus  # type: ignore

                bus = dbus.SessionBus()
                obj = bus.get_object(
                    "org.gnome.SettingsDaemon.Power",
                    "/org/gnome/SettingsDaemon/Power",
                )
                props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
                val = int(props.Get("org.gnome.SettingsDaemon.Power.Screen", "Brightness"))
                self._last_val = max(0, min(100, val))
                return self._last_val

            if self.backend == "kde_dbus":
                import dbus  # type: ignore

                bus = dbus.SessionBus()
                obj = bus.get_object(
                    "org.kde.Solid.PowerManagement",
                    "/org/kde/Solid/PowerManagement/Actions/BrightnessControl",
                )
                iface = dbus.Interface(obj, "org.kde.Solid.PowerManagement.Actions.BrightnessControl")
                bmax = max(1, int(iface.brightnessMax()))
                val = int(round((int(iface.brightness()) / bmax) * 100))
                self._last_val = max(0, min(100, val))
                return self._last_val

            if self.backend == "brightnessctl":
                r = subprocess.run(
                    ["brightnessctl", "-m"],
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                )
                m = re.search(r"(\d+)%", r.stdout)
                if m:
                    self._last_val = int(m.group(1))
                    return self._last_val

            if self.backend in ("sysfs", "sysfs_readonly") and self._sysfs_dir:
                cur = int((self._sysfs_dir / "brightness").read_text().strip())
                bmax = max(1, int((self._sysfs_dir / "max_brightness").read_text().strip()))
                self._last_val = int(round((cur / bmax) * 100))
                return self._last_val
        except Exception:
            pass
        return self._last_val

    def set_brightness_async(self, percent: int, min_pct: int = 5) -> None:
        clamped = max(min_pct, min(100, int(round(percent))))
        self._last_val = clamped
        with self._lock:
            self._pending_val = clamped
        self._event.set()

    def _apply_brightness(self, percent: int) -> None:
        try:
            if self.backend == "gnome_dbus":
                import dbus  # type: ignore

                bus = dbus.SessionBus()
                obj = bus.get_object(
                    "org.gnome.SettingsDaemon.Power",
                    "/org/gnome/SettingsDaemon/Power",
                )
                props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
                props.Set(
                    "org.gnome.SettingsDaemon.Power.Screen",
                    "Brightness",
                    dbus.Int32(percent),
                )
            elif self.backend == "kde_dbus":
                import dbus  # type: ignore

                bus = dbus.SessionBus()
                obj = bus.get_object(
                    "org.kde.Solid.PowerManagement",
                    "/org/kde/Solid/PowerManagement/Actions/BrightnessControl",
                )
                iface = dbus.Interface(obj, "org.kde.Solid.PowerManagement.Actions.BrightnessControl")
                bmax = max(1, int(iface.brightnessMax()))
                iface.setBrightnessSilent(int(round((percent / 100.0) * bmax)))
            elif self.backend == "brightnessctl":
                subprocess.run(
                    ["brightnessctl", "-q", "set", f"{percent}%"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            elif self.backend == "sysfs" and self._sysfs_dir:
                bmax = max(1, int((self._sysfs_dir / "max_brightness").read_text().strip()))
                raw = max(1, int(round((percent / 100.0) * bmax)))
                (self._sysfs_dir / "brightness").write_text(str(raw))
            elif self.backend == "xrandr" and self._xrandr_output:
                lvl = max(0.15, min(1.0, percent / 100.0))
                subprocess.run(
                    ["xrandr", "--output", self._xrandr_output, "--brightness", f"{lvl:.2f}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
        except Exception:
            pass

    def _worker_loop(self) -> None:
        while not self._stop:
            self._event.wait(timeout=0.5)
            self._event.clear()
            while True:
                with self._lock:
                    req = self._pending_val
                    self._pending_val = None
                if req is None:
                    break
                self._apply_brightness(req)

    def close(self) -> None:
        self._stop = True
        self._event.set()
