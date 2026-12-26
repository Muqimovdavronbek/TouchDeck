"""Core configuration management, themes, presets, and atomic persistence."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "touchdeck"
CONFIG_FILE = CONFIG_DIR / "config.json"

THEME_PRESETS: dict[str, dict[str, Any]] = {
    "ubuntu_sunset": {
        "panel_bg": "#15121F",
        "panel_opacity": 88,
        "panel_border": "#FFFFFF",
        "panel_border_opacity": 22,
        "panel_border_width": 1.5,
        "glow_color": "#FF6B35",
        "glow_intensity": 55,
        "brightness_top": "#FF8C32",
        "brightness_bottom": "#FFD54F",
        "volume_top": "#4A6BFF",
        "volume_bottom": "#32D4FF",
        "scrub_bg": "#252136",
        "scrub_fill": "#38D9FF",
        "scrub_thumb": "#6EE7FF",
        "button_bg": "#262238",
        "button_hover": "#3D7CFF",
        "button_border": "#FFFFFF",
        "center_card_bg": "#1B1729",
        "text_primary": "#FFFFFF",
        "text_secondary": "#B9B4CC",
        "icon_color": "#FFFFFF",
        "finger_dot_color": "#5CE1FF",
    },
    "midnight_neon": {
        "panel_bg": "#0B0D18",
        "panel_opacity": 90,
        "panel_border": "#7C3AED",
        "panel_border_opacity": 45,
        "panel_border_width": 1.5,
        "glow_color": "#A855F7",
        "glow_intensity": 65,
        "brightness_top": "#FF2E93",
        "brightness_bottom": "#FF9E44",
        "volume_top": "#7C3AED",
        "volume_bottom": "#00F5D4",
        "scrub_bg": "#16192C",
        "scrub_fill": "#00F5D4",
        "scrub_thumb": "#72EFDD",
        "button_bg": "#171A30",
        "button_hover": "#9333EA",
        "button_border": "#7C3AED",
        "center_card_bg": "#111426",
        "text_primary": "#F8FAFC",
        "text_secondary": "#94A3B8",
        "icon_color": "#F8FAFC",
        "finger_dot_color": "#00F5D4",
    },
    "macos_frosted": {
        "panel_bg": "#1C1C22",
        "panel_opacity": 82,
        "panel_border": "#FFFFFF",
        "panel_border_opacity": 28,
        "panel_border_width": 1.0,
        "glow_color": "#60A5FA",
        "glow_intensity": 30,
        "brightness_top": "#F59E0B",
        "brightness_bottom": "#FDE68A",
        "volume_top": "#2563EB",
        "volume_bottom": "#60A5FA",
        "scrub_bg": "#2C2C34",
        "scrub_fill": "#93C5FD",
        "scrub_thumb": "#FFFFFF",
        "button_bg": "#2E2E36",
        "button_hover": "#3B82F6",
        "button_border": "#FFFFFF",
        "center_card_bg": "#24242C",
        "text_primary": "#FFFFFF",
        "text_secondary": "#C7C7D1",
        "icon_color": "#FFFFFF",
        "finger_dot_color": "#93C5FD",
    },
    "emerald_forest": {
        "panel_bg": "#0D1715",
        "panel_opacity": 90,
        "panel_border": "#34D399",
        "panel_border_opacity": 32,
        "panel_border_width": 1.5,
        "glow_color": "#10B981",
        "glow_intensity": 50,
        "brightness_top": "#84CC16",
        "brightness_bottom": "#FACC15",
        "volume_top": "#059669",
        "volume_bottom": "#2DD4BF",
        "scrub_bg": "#162925",
        "scrub_fill": "#34D399",
        "scrub_thumb": "#A7F3D0",
        "button_bg": "#162A26",
        "button_hover": "#10B981",
        "button_border": "#34D399",
        "center_card_bg": "#11211E",
        "text_primary": "#ECFDF5",
        "text_secondary": "#A7F3D0",
        "icon_color": "#ECFDF5",
        "finger_dot_color": "#34D399",
    },
    "cyberpunk": {
        "panel_bg": "#120A1E",
        "panel_opacity": 92,
        "panel_border": "#FF007F",
        "panel_border_opacity": 55,
        "panel_border_width": 2.0,
        "glow_color": "#FF007F",
        "glow_intensity": 75,
        "brightness_top": "#FF007F",
        "brightness_bottom": "#FFE600",
        "volume_top": "#6D28D9",
        "volume_bottom": "#00E5FF",
        "scrub_bg": "#211235",
        "scrub_fill": "#FF007F",
        "scrub_thumb": "#FFE600",
        "button_bg": "#23123A",
        "button_hover": "#FF007F",
        "button_border": "#00E5FF",
        "center_card_bg": "#190D2B",
        "text_primary": "#FFFFFF",
        "text_secondary": "#F0ABFC",
        "icon_color": "#FFFFFF",
        "finger_dot_color": "#FFE600",
    },
    "nord_arctic": {
        "panel_bg": "#2E3440",
        "panel_opacity": 92,
        "panel_border": "#88C0D0",
        "panel_border_opacity": 35,
        "panel_border_width": 1.5,
        "glow_color": "#88C0D0",
        "glow_intensity": 35,
        "brightness_top": "#D08770",
        "brightness_bottom": "#EBCB8B",
        "volume_top": "#5E81AC",
        "volume_bottom": "#88C0D0",
        "scrub_bg": "#3B4252",
        "scrub_fill": "#88C0D0",
        "scrub_thumb": "#ECEFF4",
        "button_bg": "#3B4252",
        "button_hover": "#5E81AC",
        "button_border": "#88C0D0",
        "center_card_bg": "#353C4A",
        "text_primary": "#ECEFF4",
        "text_secondary": "#D8DEE9",
        "icon_color": "#ECEFF4",
        "finger_dot_color": "#88C0D0",
    },
    "light_glass": {
        "panel_bg": "#F4F6FA",
        "panel_opacity": 90,
        "panel_border": "#94A3B8",
        "panel_border_opacity": 50,
        "panel_border_width": 1.5,
        "glow_color": "#6366F1",
        "glow_intensity": 25,
        "brightness_top": "#F97316",
        "brightness_bottom": "#FACC15",
        "volume_top": "#4F46E5",
        "volume_bottom": "#06B6D4",
        "scrub_bg": "#E2E8F0",
        "scrub_fill": "#6366F1",
        "scrub_thumb": "#4F46E5",
        "button_bg": "#E6EAF2",
        "button_hover": "#4F46E5",
        "button_border": "#CBD5E1",
        "center_card_bg": "#FFFFFF",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "icon_color": "#1E293B",
        "finger_dot_color": "#4F46E5",
    },
}

DEFAULT_BUTTONS: list[dict[str, Any]] = [
    {
        "id": "btn_1",
        "label": "Text Editor",
        "icon": "editor",
        "action": "text_editor",
        "command": "",
        "accent": "",
    },
    {
        "id": "btn_2",
        "label": "Skrinshot",
        "icon": "screenshot",
        "action": "screenshot",
        "command": "",
        "accent": "",
    },
    {
        "id": "btn_3",
        "label": "Ish stoli",
        "icon": "desktop",
        "action": "show_desktop",
        "command": "",
        "accent": "",
    },
    {
        "id": "btn_4",
        "label": "Play/Pauza",
        "icon": "play_pause",
        "action": "play_pause",
        "command": "",
        "accent": "",
    },
    {
        "id": "btn_5",
        "label": "Ovozsiz",
        "icon": "mute",
        "action": "toggle_mute",
        "command": "",
        "accent": "",
    },
]

DEFAULT_CONFIG: dict[str, Any] = {
    "general": {
        "language": "uz",
        "enabled": True,
        "trigger_key": "left_ctrl",
        "trigger_mode": "hold",  # "hold" or "toggle"
        "show_hud": True,
        "autostart": False,
        "grab_touchpad": True,
        "touchpad_device": "auto",
        "keyboard_device": "auto",
    },
    "design": {
        "preset": "ubuntu_sunset",
        **copy.deepcopy(THEME_PRESETS["ubuntu_sunset"]),
        "scale": 100,  # 70..150
        "corner_radius": 24,  # 8..40
        "slider_width": 62,  # 44..88 px at 100% scale
        "animation_ms": 140,  # 0..350
        "hud_position": "center",  # center, bottom_center, top_center, bottom_left, bottom_right, top_left, top_right
        "hud_offset_x": 0,
        "hud_offset_y": 0,
        "show_percentages": True,
        "show_center_card": True,
        "show_button_labels": True,
        "show_finger_dot": True,
        "show_icons": True,
    },
    "zones": {
        "left_action": "brightness",  # brightness, volume, scroll, disabled
        "right_action": "volume",  # volume, brightness, scroll, disabled
        "bottom_action": "video_scrub",  # video_scrub, workspace, window_switch, disabled
        "top_enabled": True,
        "side_zone_width_pct": 22,  # 14..32 % of touchpad width each side
        "top_zone_height_pct": 28,  # 18..40 % of touchpad height
        "bottom_zone_height_pct": 24,  # 16..36 % of touchpad height
        "deadzone_pct": 3,  # 0..10 %
        "invert_left": False,
        "invert_right": False,
        "invert_bottom": False,
        "tap_trigger": True,
    },
    "buttons": copy.deepcopy(DEFAULT_BUTTONS),
    "sliders": {
        "volume_max": 100,  # 100, 120, 150
        "volume_sensitivity": 100,  # 50..200 %
        "brightness_min": 5,  # 1..25 %
        "brightness_sensitivity": 100,  # 50..200 %
        "scrub_step_seconds": 5,  # 1..30 s per gesture step
        "scrub_sensitivity": 100,  # 50..200 %
        "scrub_method": "auto",  # auto, mpris, keys
        "smoothing": 35,  # 0..80 %
        "slider_mode": "absolute",  # absolute (position maps directly) or relative (drag delta)
    },
}


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override into a copy of base, preserving unknown-free schema defaults."""
    result = copy.deepcopy(base)
    for key, val in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


class ConfigManager:
    """Thread-safe JSON config store with atomic writes and listener notifications."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or CONFIG_FILE
        self.data: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self._listeners: list[Any] = []
        self.load()

    def load(self) -> dict[str, Any]:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self.data = deep_merge(DEFAULT_CONFIG, raw)
                    # Ensure buttons list is valid and between 1 and 6 items
                    btns = self.data.get("buttons")
                    if not isinstance(btns, list) or len(btns) == 0:
                        self.data["buttons"] = copy.deepcopy(DEFAULT_BUTTONS)
                    else:
                        self.data["buttons"] = btns[:6]
            except (OSError, json.JSONDecodeError):
                self.data = copy.deepcopy(DEFAULT_CONFIG)
        else:
            self.data = copy.deepcopy(DEFAULT_CONFIG)
        return self.data

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp_path, self.path)
        self.notify()

    def get(self, section: str, key: str | None = None, default: Any = None) -> Any:
        sec = self.data.get(section)
        if key is None:
            return sec if sec is not None else default
        if isinstance(sec, dict):
            return sec.get(key, default)
        return default

    def set(self, section: str, key: str, value: Any, save: bool = True) -> None:
        if section not in self.data or not isinstance(self.data[section], dict):
            self.data[section] = {}
        self.data[section][key] = value
        if save:
            self.save()
        else:
            self.notify()

    def apply_preset(self, preset_name: str, save: bool = True) -> None:
        preset = THEME_PRESETS.get(preset_name)
        if not preset:
            return
        self.data["design"]["preset"] = preset_name
        for k, v in preset.items():
            self.data["design"][k] = v
        if save:
            self.save()
        else:
            self.notify()

    def reset_design(self, save: bool = True) -> None:
        self.data["design"] = copy.deepcopy(DEFAULT_CONFIG["design"])
        if save:
            self.save()
        else:
            self.notify()

    def reset_all(self, save: bool = True) -> None:
        self.data = copy.deepcopy(DEFAULT_CONFIG)
        if save:
            self.save()
        else:
            self.notify()

    def export_json(self, dest: Path) -> None:
        dest.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

    def import_json(self, src: Path) -> None:
        raw = json.loads(src.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Invalid configuration JSON")
        self.data = deep_merge(DEFAULT_CONFIG, raw)
        self.save()

    def subscribe(self, callback: Any) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Any) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def notify(self) -> None:
        for cb in list(self._listeners):
            try:
                cb(self.data)
            except Exception:
                pass
