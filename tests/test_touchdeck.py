"""Comprehensive unit, daemon, backend, and headless GUI tests for TouchDeck."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from touchdeck.backends.actions import ActionRunner
from touchdeck.backends.audio import AudioBackend
from touchdeck.backends.brightness import BrightnessBackend
from touchdeck.backends.media import MediaBackend
from touchdeck.core.config import ConfigManager, DEFAULT_CONFIG, THEME_PRESETS
from touchdeck.core.i18n import TRANSLATIONS, tr
from touchdeck.input.daemon_bridge import find_daemon_binary
from touchdeck.input.gesture_engine import GestureEngine


class TestConfigAndI18n(unittest.TestCase):
    def test_all_languages_have_matching_keys(self) -> None:
        base_keys = set(TRANSLATIONS["uz"].keys())
        for lang in ("en", "ru"):
            self.assertEqual(base_keys, set(TRANSLATIONS[lang].keys()), f"Key mismatch in {lang}")
        self.assertIn("Ovoz", tr("uz", "hud_volume"))
        self.assertIn("Volume", tr("en", "hud_volume"))
        self.assertIn("Громкость", tr("ru", "hud_volume"))

    def test_config_persistence_presets_and_export_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            mgr = ConfigManager(cfg_path)
            mgr.set("general", "language", "en")
            mgr.apply_preset("cyberpunk")
            self.assertTrue(cfg_path.exists())

            mgr2 = ConfigManager(cfg_path)
            self.assertEqual(mgr2.get("general", "language"), "en")
            self.assertEqual(mgr2.get("design", "preset"), "cyberpunk")
            self.assertEqual(mgr2.get("design", "panel_bg"), THEME_PRESETS["cyberpunk"]["panel_bg"])

            exp_file = Path(tmp) / "export.json"
            mgr2.export_json(exp_file)
            mgr2.reset_all()
            self.assertEqual(mgr2.get("general", "language"), "uz")
            mgr2.import_json(exp_file)
            self.assertEqual(mgr2.get("general", "language"), "en")
            self.assertEqual(mgr2.get("design", "preset"), "cyberpunk")


class TestGestureEngine(unittest.TestCase):
    def test_right_volume_slider_and_zone_lock(self) -> None:
        eng = GestureEngine(DEFAULT_CONFIG)
        # Touch right edge near bottom -> low volume
        out1 = eng.process(0.92, 0.90, True)
        self.assertEqual(out1.active_zone, "right")
        self.assertEqual(out1.action_type, "volume")
        low_vol = out1.value

        # Drift horizontally into center while sliding up -> must stay locked to right volume!
        out2 = eng.process(0.50, 0.10, True)
        self.assertEqual(out2.active_zone, "right")
        self.assertEqual(out2.action_type, "volume")
        self.assertGreater(out2.value, low_vol)

        # Release resets lock
        eng.process(0.50, 0.10, False)
        out3 = eng.process(0.08, 0.20, True)
        self.assertEqual(out3.active_zone, "left")
        self.assertEqual(out3.action_type, "brightness")
        self.assertGreaterEqual(out3.value, DEFAULT_CONFIG["sliders"]["brightness_min"])

    def test_top_button_hover_and_trigger_on_release(self) -> None:
        eng = GestureEngine(DEFAULT_CONFIG)
        out_hov = eng.process(0.50, 0.10, True)
        self.assertEqual(out_hov.active_zone, "top")
        self.assertEqual(out_hov.action_type, "button_hover")
        self.assertEqual(out_hov.hovered_button, 2)  # middle of 5 buttons

        out_rel = eng.process(0.50, 0.10, False)
        self.assertEqual(out_rel.action_type, "button_trigger")
        self.assertEqual(out_rel.triggered_button, 2)

    def test_bottom_video_scrub(self) -> None:
        eng = GestureEngine(DEFAULT_CONFIG)
        eng.process(0.40, 0.90, True)
        triggered = False
        for step_x in (0.45, 0.52, 0.60, 0.68):
            out = eng.process(step_x, 0.90, True)
            self.assertEqual(out.active_zone, "bottom")
            self.assertEqual(out.action_type, "video_scrub")
            if out.scrub_dir == 1:
                triggered = True
                self.assertEqual(out.value, 5.0)
        self.assertTrue(triggered)


class TestNativeDaemonAndBackends(unittest.TestCase):
    def test_native_daemon_protocol(self) -> None:
        binary = find_daemon_binary()
        self.assertIsNotNone(binary, "touchdeck-inputd must be compiled")
        with subprocess.Popen(
            [str(binary)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as proc:
            try:
                assert proc.stdout is not None and proc.stdin is not None
                first_line = proc.stdout.readline().strip()
                msg = json.loads(first_line)
                self.assertEqual(msg["type"], "devices")
                self.assertIn("touchpads", msg)
                self.assertIn("keyboards", msg)
                proc.stdin.write("KEY 29\nMODE hold\nGRAB 1\nENABLED 1\nRESCAN\nQUIT\n")
                proc.stdin.flush()
                ret = proc.wait(timeout=3.0)
                self.assertEqual(ret, 0)
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_backends_initialize_cleanly(self) -> None:
        audio = AudioBackend()
        bri = BrightnessBackend()
        media = MediaBackend()
        actions = ActionRunner(audio=audio, media=media)
        self.assertIsInstance(audio.backend, str)
        self.assertIsInstance(bri.backend, str)
        self.assertIsInstance(media.active_player_name(), str)
        self.assertIsNotNone(actions)
        audio.close()
        bri.close()


class TestHeadlessGUI(unittest.TestCase):
    def test_hud_and_settings_render_all_tabs_and_presets(self) -> None:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        from touchdeck.ui.hud_overlay import TouchDeckHUD
        from touchdeck.ui.settings_window import SettingsWindow

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(Path(tmp) / "cfg.json")
            hud = TouchDeckHUD(cfg.data)
            hud.canvas.set_state(
                brightness=90,
                volume=74,
                active_zone="right",
                center_title="74%",
                center_subtitle="Ovoz",
                center_icon="volume",
                finger_x=0.92,
                finger_y=0.28,
                finger_down=True,
            )
            hud.show_hud(interactive=True)
            app.processEvents()

            # Render every preset to QPixmap to ensure zero painter errors
            for pkey in THEME_PRESETS:
                cfg.apply_preset(pkey)
                hud.apply_config(cfg.data)
                pix = hud.grab()
                self.assertFalse(pix.isNull())
                self.assertGreater(pix.width(), 300)

            # Build SettingsWindow and switch through all 6 tabs
            win = SettingsWindow(
                config_mgr=cfg,
                on_toggle_test_hud=lambda: True,
                on_preview_touch=lambda _x, _y, _d: None,
                on_autostart_change=lambda _b: None,
                get_diagnostics=lambda: {
                    "session": "WAYLAND / GNOME",
                    "input": "Running (uinput OK)",
                    "touchpad": "ELAN Touchpad",
                    "keyboard": "AT Keyboard",
                    "audio": "wpctl",
                    "brightness": "gnome_dbus",
                    "media": "none",
                },
                on_rescan_devices=lambda: None,
            )
            win.show()
            for tab_idx in range(6):
                win.nav_list.setCurrentRow(tab_idx)
                app.processEvents()

            # Test adding and removing a button
            initial_n = len(cfg.data["buttons"])
            win._add_shortcut_button()
            app.processEvents()
            self.assertEqual(len(cfg.data["buttons"]), initial_n + 1)
            win._remove_shortcut_button(initial_n)
            app.processEvents()
            self.assertEqual(len(cfg.data["buttons"]), initial_n)

            win.close()
            hud.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
