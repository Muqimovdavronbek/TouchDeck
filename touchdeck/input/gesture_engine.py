"""Touchpad zone mapping, smoothing, zone locking, and gesture state machine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class GestureOutput:
    """Result emitted by GestureEngine for a touch update."""

    active_zone: str = ""  # "left", "right", "bottom", "top", ""
    action_type: str = ""  # "brightness", "volume", "scroll", "video_scrub", "workspace", "window_switch", "button_hover", "button_trigger"
    value: float = 0.0  # 0..100 for sliders, delta for scrub/scroll, or button index
    scrub_dir: int = 0  # -1 backward, +1 forward, 0 idle
    scrub_pos: float = 0.5  # 0..1 visual thumb position
    hovered_button: int = -1
    triggered_button: int = -1
    finger_x: float = 0.5
    finger_y: float = 0.5
    touching: bool = False


class GestureEngine:
    """Translates normalized touchpad coordinates (0..1, 0..1) into TouchDeck actions."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self._locked_zone: str = ""
        self._smooth_x: float | None = None
        self._smooth_y: float | None = None
        self._last_x: float | None = None
        self._last_y: float | None = None
        self._hovered_btn: int = -1
        self._scrub_accum: float = 0.0
        self._scroll_accum: float = 0.0
        self._was_down: bool = False

        # Current values for relative mode
        self.current_volume: float = 50.0
        self.current_brightness: float = 70.0

    def update_config(self, config: dict[str, Any]) -> None:
        self.config = config

    def reset_touch(self) -> None:
        self._locked_zone = ""
        self._smooth_x = None
        self._smooth_y = None
        self._last_x = None
        self._last_y = None
        self._hovered_btn = -1
        self._scrub_accum = 0.0
        self._scroll_accum = 0.0
        self._was_down = False

    def _classify_zone(self, x: float, y: float) -> str:
        zones = self.config.get("zones", {})
        side_w = float(zones.get("side_zone_width_pct", 22)) / 100.0
        top_h = float(zones.get("top_zone_height_pct", 28)) / 100.0
        bot_h = float(zones.get("bottom_zone_height_pct", 24)) / 100.0

        if x <= side_w and zones.get("left_action", "brightness") != "disabled":
            return "left"
        if x >= (1.0 - side_w) and zones.get("right_action", "volume") != "disabled":
            return "right"
        if y <= top_h and zones.get("top_enabled", True):
            return "top"
        if y >= (1.0 - bot_h) and zones.get("bottom_action", "video_scrub") != "disabled":
            return "bottom"
        return ""

    def _button_index_for_x(self, x: float) -> int:
        zones = self.config.get("zones", {})
        side_w = float(zones.get("side_zone_width_pct", 22)) / 100.0
        buttons = self.config.get("buttons", [])
        n = len(buttons)
        if n <= 0:
            return -1
        inner_min = side_w
        inner_max = 1.0 - side_w
        if inner_max <= inner_min:
            return 0
        rel = (x - inner_min) / (inner_max - inner_min)
        rel = max(0.0, min(0.9999, rel))
        return int(rel * n)

    def process(self, raw_x: float, raw_y: float, down: bool) -> GestureOutput:
        zones = self.config.get("zones", {})
        sliders = self.config.get("sliders", {})

        deadzone = float(zones.get("deadzone_pct", 3)) / 100.0
        if deadzone > 0 and deadzone < 0.25:
            x = (raw_x - deadzone) / (1.0 - 2.0 * deadzone)
            y = (raw_y - deadzone) / (1.0 - 2.0 * deadzone)
            x = max(0.0, min(1.0, x))
            y = max(0.0, min(1.0, y))
        else:
            x = max(0.0, min(1.0, raw_x))
            y = max(0.0, min(1.0, raw_y))

        out = GestureOutput(finger_x=x, finger_y=y, touching=down)

        # Finger lifted
        if not down:
            if self._was_down and self._locked_zone == "top" and self._hovered_btn >= 0:
                out.active_zone = "top"
                out.action_type = "button_trigger"
                out.triggered_button = self._hovered_btn
                out.hovered_button = self._hovered_btn
            self.reset_touch()
            return out

        # Smoothing filter
        smooth_pct = float(sliders.get("smoothing", 35)) / 100.0
        alpha = max(0.15, 1.0 - smooth_pct * 0.85)
        if self._smooth_x is None or not self._was_down:
            self._smooth_x = x
            self._smooth_y = y
        else:
            self._smooth_x = alpha * x + (1.0 - alpha) * self._smooth_x
            self._smooth_y = alpha * y + (1.0 - alpha) * self._smooth_y

        sx, sy = self._smooth_x, self._smooth_y
        dx = 0.0 if self._last_x is None else (sx - self._last_x)
        dy = 0.0 if self._last_y is None else (sy - self._last_y)
        self._last_x = sx
        self._last_y = sy

        if not self._was_down:
            self._was_down = True
            self._locked_zone = self._classify_zone(sx, sy)
            self._scrub_accum = 0.0
            self._scroll_accum = 0.0

        zone = self._locked_zone
        out.active_zone = zone
        out.finger_x = sx
        out.finger_y = sy

        if zone in ("left", "right"):
            action = zones.get(f"{zone}_action", "brightness" if zone == "left" else "volume")
            invert = bool(zones.get(f"invert_{zone}", False))
            self._handle_vertical_slider(action, sy, dy, invert, sliders, out)
        elif zone == "bottom":
            action = zones.get("bottom_action", "video_scrub")
            invert = bool(zones.get("invert_bottom", False))
            self._handle_bottom_bar(action, sx, dx, invert, sliders, out)
        elif zone == "top":
            idx = self._button_index_for_x(sx)
            self._hovered_btn = idx
            out.action_type = "button_hover"
            out.hovered_button = idx

        return out

    def _handle_vertical_slider(
        self,
        action: str,
        sy: float,
        dy: float,
        invert: bool,
        sliders: dict[str, Any],
        out: GestureOutput,
    ) -> None:
        if action == "scroll":
            out.action_type = "scroll"
            direction = -1.0 if invert else 1.0
            self._scroll_accum += dy * direction * 18.0
            steps = int(self._scroll_accum)
            if steps != 0:
                self._scroll_accum -= steps
                out.value = float(-steps)
            return

        mode = sliders.get("slider_mode", "absolute")
        is_vol = action == "volume"
        sens = float(sliders.get("volume_sensitivity" if is_vol else "brightness_sensitivity", 100)) / 100.0
        min_v = 0.0 if is_vol else float(sliders.get("brightness_min", 5))
        max_v = float(sliders.get("volume_max", 100)) if is_vol else 100.0

        # Touchpad Y=0 is top, Y=1 is bottom
        pos_up = sy if invert else (1.0 - sy)

        if mode == "relative":
            delta_up = dy if invert else -dy
            cur = self.current_volume if is_vol else self.current_brightness
            new_val = cur + delta_up * (max_v - min_v) * sens * 1.15
        else:
            # Slightly pad top & bottom 6% so reaching 0% and 100% is effortless
            padded = (pos_up - 0.06) / 0.88
            padded = max(0.0, min(1.0, padded))
            new_val = min_v + padded * (max_v - min_v)

        new_val = max(min_v, min(max_v, new_val))
        if is_vol:
            self.current_volume = new_val
        else:
            self.current_brightness = new_val

        out.action_type = action
        out.value = round(new_val)

    def _handle_bottom_bar(
        self,
        action: str,
        sx: float,
        dx: float,
        invert: bool,
        sliders: dict[str, Any],
        out: GestureOutput,
    ) -> None:
        zones = self.config.get("zones", {})
        side_w = float(zones.get("side_zone_width_pct", 22)) / 100.0
        inner_rel = (sx - side_w) / max(0.1, (1.0 - 2.0 * side_w))
        out.scrub_pos = max(0.0, min(1.0, inner_rel))
        out.action_type = action

        sens = float(sliders.get("scrub_sensitivity", 100)) / 100.0
        delta = (-dx if invert else dx) * sens

        threshold = 0.065 if action == "video_scrub" else 0.16
        self._scrub_accum += delta
        if abs(self._scrub_accum) >= threshold:
            direction = 1 if self._scrub_accum > 0 else -1
            self._scrub_accum = 0.0
            out.scrub_dir = direction
            if action == "video_scrub":
                step_sec = float(sliders.get("scrub_step_seconds", 5))
                out.value = direction * step_sec
            else:
                out.value = float(direction)
