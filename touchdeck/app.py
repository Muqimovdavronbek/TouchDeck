"""Main TouchDeck application controller, tray integration, and Qt event loop orchestration."""

from __future__ import annotations

import os
import signal
import sys
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from touchdeck import __app_name__, __version__
from touchdeck.backends.actions import ActionRunner
from touchdeck.backends.audio import AudioBackend
from touchdeck.backends.brightness import BrightnessBackend
from touchdeck.backends.media import MediaBackend
from touchdeck.core.autostart import set_autostart
from touchdeck.core.config import ConfigManager
from touchdeck.core.i18n import tr
from touchdeck.core.permissions import install_input_permissions_gui
from touchdeck.input.daemon_bridge import InputDaemonBridge
from touchdeck.input.gesture_engine import GestureEngine, GestureOutput
from touchdeck.ui.hud_overlay import TouchDeckHUD
from touchdeck.ui.settings_window import SettingsWindow

IPC_SERVER_NAME = f"touchdeck-ipc-{os.getuid()}"


class DaemonSignals(QObject):
    """Thread-safe Qt signal bridge from InputDaemonBridge to the UI thread."""

    activeChanged = pyqtSignal(bool)
    touchEvent = pyqtSignal(float, float, bool, int)
    devicesChanged = pyqtSignal(dict)
    comboCancelled = pyqtSignal()


class TouchDeckApp(QObject):
    """Coordinates config, input daemon, gesture engine, system backends, HUD, Settings, and Tray."""

    def __init__(self, qt_app: QApplication, start_background: bool = False) -> None:
        super().__init__()
        self.qt_app = qt_app
        self.start_background = start_background
        self._test_hud_mode = False
        self._panel_active = False

        self.cfg = ConfigManager()
        self.signals = DaemonSignals()

        self.daemon = InputDaemonBridge(
            on_active=self.signals.activeChanged.emit,
            on_touch=self.signals.touchEvent.emit,
            on_devices=self.signals.devicesChanged.emit,
            on_combo_cancel=self.signals.comboCancelled.emit,
        )

        self.audio = AudioBackend()
        self.brightness = BrightnessBackend()
        self.media = MediaBackend(emit_shortcut=self.daemon.emit_shortcut)
        self.actions = ActionRunner(
            audio=self.audio,
            media=self.media,
            emit_shortcut=self.daemon.emit_shortcut,
            emit_scroll=self.daemon.emit_scroll,
        )
        self.gestures = GestureEngine(self.cfg.data)

        self.hud = TouchDeckHUD(self.cfg.data, on_interactive_touch=self._handle_interactive_touch)
        self.settings = SettingsWindow(
            config_mgr=self.cfg,
            on_toggle_test_hud=self.toggle_test_hud,
            on_preview_touch=self._handle_interactive_touch,
            on_autostart_change=set_autostart,
            get_diagnostics=self.get_diagnostics,
            on_rescan_devices=self.daemon.rescan,
            on_fix_permissions=install_input_permissions_gui,
        )

        # Short hold debounce so quick Ctrl+C shortcuts never flicker the HUD
        self._show_delay_timer = QTimer(self)
        self._show_delay_timer.setSingleShot(True)
        self._show_delay_timer.setInterval(110)
        self._show_delay_timer.timeout.connect(self._reveal_hud_if_active)

        # Connect daemon signals
        self.signals.activeChanged.connect(self._on_daemon_active)
        self.signals.touchEvent.connect(self._on_daemon_touch)
        self.signals.devicesChanged.connect(self._on_devices_changed)
        self.signals.comboCancelled.connect(self._on_combo_cancelled)

        # Config listener
        self.cfg.subscribe(self._on_config_changed)

        # Single-instance IPC server
        self._ipc_server: QLocalServer | None = None
        self._setup_ipc_server()

        # Tray icon
        self.tray: QSystemTrayIcon | None = None
        self._setup_tray()

        # Sync initial system levels
        self._sync_system_levels()

        # Start native input daemon
        self.daemon.start(self.cfg.data["general"])

        # Handle Settings window close -> minimize to tray when tray exists
        if self.tray and self.tray.isVisible():
            self.qt_app.setQuitOnLastWindowClosed(False)
            self.settings.closeEvent = self._settings_close_event  # type: ignore[method-assign]

        if not self.start_background:
            self.show_settings()

        self.qt_app.aboutToQuit.connect(self.shutdown)

    @property
    def lang(self) -> str:
        return str(self.cfg.get("general", "language", "uz"))

    def _setup_ipc_server(self) -> None:
        QLocalServer.removeServer(IPC_SERVER_NAME)
        server = QLocalServer(self)
        if server.listen(IPC_SERVER_NAME):
            server.newConnection.connect(self._on_ipc_connection)
            self._ipc_server = server

    def _on_ipc_connection(self) -> None:
        if not self._ipc_server:
            return
        sock = self._ipc_server.nextPendingConnection()
        if not sock:
            return
        if sock.waitForReadyRead(200):
            cmd = bytes(sock.readAll()).decode("utf-8", errors="ignore").strip().upper()
            if cmd == "SHOW":
                self.show_settings()
            elif cmd == "QUIT":
                self.qt_app.quit()
        sock.disconnectFromServer()

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon_path = Path(__file__).resolve().parent / "assets" / "touchdeck.svg"
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon.fromTheme("input-touchpad")
        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip(f"{__app_name__} v{__version__}")

        menu = QMenu()
        act_open = QAction(tr(self.lang, "tray_open"), menu)
        act_open.triggered.connect(self.show_settings)
        menu.addAction(act_open)

        act_hud = QAction(tr(self.lang, "tray_toggle_hud"), menu)
        act_hud.triggered.connect(self.toggle_test_hud)
        menu.addAction(act_hud)

        act_en = QAction(tr(self.lang, "tray_enabled"), menu)
        act_en.setCheckable(True)
        act_en.setChecked(bool(self.cfg.get("general", "enabled", True)))
        act_en.toggled.connect(lambda v: self.cfg.set("general", "enabled", v))
        menu.addAction(act_en)

        menu.addSeparator()
        act_quit = QAction(tr(self.lang, "tray_quit"), menu)
        act_quit.triggered.connect(self.qt_app.quit)
        menu.addAction(act_quit)

        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self.tray = tray

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_settings()

    def _settings_close_event(self, event: Any) -> None:
        event.ignore()
        self.settings.hide()

    def show_settings(self) -> None:
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def _sync_system_levels(self) -> None:
        vol, muted = self.audio.get_state()
        bri = self.brightness.get_brightness()
        self.gestures.current_volume = float(vol)
        self.gestures.current_brightness = float(bri)
        self._push_ui_state(brightness=bri, volume=vol, muted=muted)

    def _push_ui_state(self, **kwargs: object) -> None:
        self.hud.canvas.set_state(**kwargs)  # type: ignore[arg-type]
        self.settings.update_preview_state(**kwargs)

    def _on_config_changed(self, data: dict[str, Any]) -> None:
        self.gestures.update_config(data)
        self.hud.apply_config(data)
        self.daemon.apply_config(data["general"])

    def _on_daemon_active(self, active: bool) -> None:
        self._panel_active = active
        if active:
            self._sync_system_levels()
            self.gestures.reset_touch()
            self._push_ui_state(
                active_zone="",
                hovered_button=-1,
                center_title="",
                center_subtitle="",
                center_icon="",
                finger_down=False,
            )
            if self.cfg.get("general", "show_hud", True):
                if self.cfg.get("general", "trigger_mode", "hold") == "toggle":
                    self.hud.show_hud(interactive=False)
                else:
                    self._show_delay_timer.start()
        else:
            self._show_delay_timer.stop()
            self.gestures.reset_touch()
            self._push_ui_state(active_zone="", hovered_button=-1, finger_down=False)
            if not self._test_hud_mode:
                self.hud.hide_hud()

    def _reveal_hud_if_active(self) -> None:
        if self._panel_active and self.cfg.get("general", "show_hud", True):
            self.hud.show_hud(interactive=False)

    def _on_combo_cancelled(self) -> None:
        self._show_delay_timer.stop()
        self._panel_active = False
        if not self._test_hud_mode:
            self.hud.hide_hud()

    def _on_daemon_touch(self, x: float, y: float, down: bool, _fingers: int) -> None:
        if down and self._panel_active and self._show_delay_timer.isActive():
            self._show_delay_timer.stop()
            if self.cfg.get("general", "show_hud", True):
                self.hud.show_hud(interactive=False)
        out = self.gestures.process(x, y, down)
        self._apply_gesture(out)

    def _handle_interactive_touch(self, x: float, y: float, down: bool) -> None:
        out = self.gestures.process(x, y, down)
        self._apply_gesture(out)

    def _apply_gesture(self, out: GestureOutput) -> None:
        sliders = self.cfg.data["sliders"]
        buttons = self.cfg.data["buttons"]
        lang = self.lang

        if out.action_type == "volume":
            val = int(round(out.value))
            max_vol = int(sliders.get("volume_max", 100))
            self.audio.set_volume_async(val, max_vol=max_vol)
            self._push_ui_state(
                volume=val,
                muted=(val == 0),
                active_zone=out.active_zone,
                hovered_button=-1,
                center_title=f"{val}%",
                center_subtitle=tr(lang, "hud_volume"),
                center_icon="mute" if val == 0 else "volume",
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
            )

        elif out.action_type == "brightness":
            val = int(round(out.value))
            min_b = int(sliders.get("brightness_min", 5))
            self.brightness.set_brightness_async(val, min_pct=min_b)
            self._push_ui_state(
                brightness=val,
                active_zone=out.active_zone,
                hovered_button=-1,
                center_title=f"{val}%",
                center_subtitle=tr(lang, "hud_brightness"),
                center_icon="sun",
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
            )

        elif out.action_type == "scroll":
            if out.value != 0:
                self.actions.scroll(int(out.value))
            self._push_ui_state(
                active_zone=out.active_zone,
                center_title=tr(lang, "hud_scroll"),
                center_subtitle="",
                center_icon="bolt",
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
            )

        elif out.action_type == "video_scrub":
            if out.scrub_dir != 0:
                method = str(sliders.get("scrub_method", "auto"))
                self.media.seek(out.value, method=method)
            lbl = (
                tr(lang, "hud_forward")
                if out.scrub_dir > 0
                else (tr(lang, "hud_backward") if out.scrub_dir < 0 else tr(lang, "zone_video_scrub"))
            )
            ic = "forward" if out.scrub_dir > 0 else ("rewind" if out.scrub_dir < 0 else "play_pause")
            step_s = int(sliders.get("scrub_step_seconds", 5))
            sub = f"+{step_s}s" if out.scrub_dir > 0 else (f"-{step_s}s" if out.scrub_dir < 0 else "")
            self._push_ui_state(
                scrub_pos=out.scrub_pos,
                scrub_dir=out.scrub_dir,
                active_zone="bottom",
                hovered_button=-1,
                center_title=lbl,
                center_subtitle=sub,
                center_icon=ic,
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
                flash=(out.scrub_dir != 0),
            )

        elif out.action_type == "workspace":
            if out.scrub_dir != 0:
                self.actions.switch_workspace(out.scrub_dir)
            self._push_ui_state(
                scrub_pos=out.scrub_pos,
                active_zone="bottom",
                center_title=tr(lang, "hud_workspace"),
                center_subtitle="→" if out.scrub_dir > 0 else ("←" if out.scrub_dir < 0 else ""),
                center_icon="desktop",
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
                flash=(out.scrub_dir != 0),
            )

        elif out.action_type == "window_switch":
            if out.scrub_dir != 0:
                self.actions.switch_window(out.scrub_dir)
            self._push_ui_state(
                scrub_pos=out.scrub_pos,
                active_zone="bottom",
                center_title=tr(lang, "zone_window_switch"),
                center_subtitle="",
                center_icon="desktop",
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
                flash=(out.scrub_dir != 0),
            )

        elif out.action_type == "button_hover":
            idx = out.hovered_button
            if 0 <= idx < len(buttons):
                b = buttons[idx]
                self._push_ui_state(
                    active_zone="top",
                    hovered_button=idx,
                    center_title=str(b.get("label", "")),
                    center_subtitle="",
                    center_icon=str(b.get("icon", "bolt")),
                    finger_x=out.finger_x,
                    finger_y=out.finger_y,
                    finger_down=out.touching,
                )

        elif out.action_type == "button_trigger":
            idx = out.triggered_button
            if 0 <= idx < len(buttons):
                b = buttons[idx]
                self.actions.execute_button(b)
                if b.get("action") == "toggle_mute":
                    vol, muted = self.audio.get_state()
                    self._push_ui_state(
                        volume=vol,
                        muted=muted,
                        hovered_button=-1,
                        center_title=tr(lang, "hud_muted") if muted else f"{vol}%",
                        center_subtitle=str(b.get("label", "")),
                        center_icon="mute" if muted else "volume",
                        finger_down=False,
                        flash=True,
                    )
                else:
                    self._push_ui_state(
                        hovered_button=-1,
                        center_title=str(b.get("label", "")),
                        center_subtitle="✓",
                        center_icon=str(b.get("icon", "bolt")),
                        finger_down=False,
                        flash=True,
                    )
        else:
            self._push_ui_state(
                active_zone=out.active_zone,
                hovered_button=-1,
                finger_x=out.finger_x,
                finger_y=out.finger_y,
                finger_down=out.touching,
            )

    def _on_devices_changed(self, _status: dict[str, Any]) -> None:
        self.settings.refresh_diagnostics()

    def toggle_test_hud(self) -> bool:
        self._test_hud_mode = not self._test_hud_mode
        if self._test_hud_mode:
            self._sync_system_levels()
            self.hud.show_hud(interactive=True)
        else:
            self.hud.hide_hud()
        self.settings.set_test_hud_active(self._test_hud_mode)
        return self._test_hud_mode

    def get_diagnostics(self) -> dict[str, str]:
        st = self.daemon.status
        session = os.environ.get("XDG_SESSION_TYPE", "unknown").upper()
        de = os.environ.get("XDG_CURRENT_DESKTOP", "Linux")
        tps = st.get("touchpads") or []
        kbs = st.get("keyboards") or []
        denied = int(st.get("permission_denied", 0))

        if not st.get("running"):
            inp_str = st.get("error") or "Stopped"
        elif denied > 0 and not tps:
            inp_str = f"Permission needed ({denied} devices denied)"
        else:
            u_str = "uinput OK" if st.get("uinput") else "no uinput"
            inp_str = f"Running ({u_str})"

        return {
            "session": f"{session} / {de}",
            "input": inp_str,
            "touchpad": ", ".join(tps) if tps else ("Permission needed" if denied > 0 else "None detected"),
            "keyboard": ", ".join(kbs[:2]) if kbs else ("Permission needed" if denied > 0 else "None detected"),
            "audio": self.audio.backend,
            "brightness": self.brightness.backend,
            "media": self.media.active_player_name(),
        }

    def shutdown(self) -> None:
        self.daemon.stop()
        self.audio.close()
        self.brightness.close()
        if self._ipc_server:
            self._ipc_server.close()


def notify_running_instance(message: str = "SHOW") -> bool:
    """If TouchDeck is already running, send a command to it and return True."""
    sock = QLocalSocket()
    sock.connectToServer(IPC_SERVER_NAME)
    if sock.waitForConnected(200):
        sock.write(message.encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(200)
        sock.disconnectFromServer()
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    start_bg = "--background" in args or "-b" in args
    if "--version" in args or "-v" in args:
        print(f"{__app_name__} {__version__}")
        return 0
    if "--quit" in args:
        notify_running_instance("QUIT")
        return 0

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName(__app_name__)
    qt_app.setApplicationVersion(__version__)
    qt_app.setDesktopFileName("touchdeck")

    if not start_bg and notify_running_instance("SHOW"):
        return 0

    controller = TouchDeckApp(qt_app, start_background=start_bg)

    # Graceful Ctrl+C shutdown inside Qt event loop
    def _sig_handler(_sig: int, _frame: object) -> None:
        controller.shutdown()
        qt_app.quit()

    signal.signal(signal.SIGINT, _sig_handler)
    signal.signal(signal.SIGTERM, _sig_handler)
    pulse = QTimer()
    pulse.start(250)
    pulse.timeout.connect(lambda: None)

    return qt_app.exec()
