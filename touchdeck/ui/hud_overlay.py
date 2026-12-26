"""60fps Glassmorphic TouchDeck HUD Overlay & Interactive Live Preview Canvas."""

from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QApplication, QWidget

from touchdeck.core.i18n import tr
from touchdeck.ui.icons import draw_vector_icon


def _qcolor(hex_str: str, alpha_pct: int = 100) -> QColor:
    c = QColor(hex_str)
    if not c.isValid():
        c = QColor("#FFFFFF")
    c.setAlpha(max(0, min(255, int(round(alpha_pct * 2.55)))))
    return c


class TouchDeckCanvas(QWidget):
    """Shared vector-rendered TouchDeck panel used in both the live HUD and Settings preview."""

    def __init__(
        self,
        config: dict[str, Any],
        interactive: bool = False,
        on_interactive_touch: Callable[[float, float, bool], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.interactive = interactive
        self._on_interactive_touch = on_interactive_touch
        self._mouse_down = False

        # Dynamic live state
        self.brightness_val: float = 82.0
        self.volume_val: float = 65.0
        self.is_muted: bool = False
        self.scrub_pos: float = 0.5
        self.scrub_dir: int = 0
        self.active_zone: str = ""
        self.hovered_button: int = -1
        self.center_title: str = ""
        self.center_subtitle: str = ""
        self.center_icon: str = ""
        self.finger_x: float = 0.5
        self.finger_y: float = 0.5
        self.finger_down: bool = False

        # Smooth animated display values
        self._disp_brightness: float = 82.0
        self._disp_volume: float = 65.0
        self._disp_scrub: float = 0.5
        self._flash_alpha: float = 0.0
        self.render_opacity: float = 1.0

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start()

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if interactive:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def update_config(self, config: dict[str, Any]) -> None:
        self.config = config
        self.update()

    def set_state(
        self,
        *,
        brightness: float | None = None,
        volume: float | None = None,
        muted: bool | None = None,
        scrub_pos: float | None = None,
        scrub_dir: int | None = None,
        active_zone: str | None = None,
        hovered_button: int | None = None,
        center_title: str | None = None,
        center_subtitle: str | None = None,
        center_icon: str | None = None,
        finger_x: float | None = None,
        finger_y: float | None = None,
        finger_down: bool | None = None,
        flash: bool = False,
    ) -> None:
        if brightness is not None:
            self.brightness_val = float(brightness)
        if volume is not None:
            self.volume_val = float(volume)
        if muted is not None:
            self.is_muted = bool(muted)
        if scrub_pos is not None:
            self.scrub_pos = float(scrub_pos)
        if scrub_dir is not None:
            self.scrub_dir = int(scrub_dir)
        if active_zone is not None:
            self.active_zone = active_zone
        if hovered_button is not None:
            self.hovered_button = hovered_button
        if center_title is not None:
            self.center_title = center_title
        if center_subtitle is not None:
            self.center_subtitle = center_subtitle
        if center_icon is not None:
            self.center_icon = center_icon
        if finger_x is not None:
            self.finger_x = finger_x
        if finger_y is not None:
            self.finger_y = finger_y
        if finger_down is not None:
            self.finger_down = finger_down
        if flash:
            self._flash_alpha = 1.0
        self.update()

    def _tick(self) -> None:
        dirty = False
        for attr_disp, attr_tgt in (
            ("_disp_brightness", "brightness_val"),
            ("_disp_volume", "volume_val"),
            ("_disp_scrub", "scrub_pos"),
        ):
            cur = getattr(self, attr_disp)
            tgt = getattr(self, attr_tgt)
            if abs(cur - tgt) > 0.08:
                setattr(self, attr_disp, cur + (tgt - cur) * 0.35)
                dirty = True
            elif cur != tgt:
                setattr(self, attr_disp, tgt)
                dirty = True
        if self._flash_alpha > 0.01:
            self._flash_alpha *= 0.84
            dirty = True
        elif self._flash_alpha != 0.0:
            self._flash_alpha = 0.0
            dirty = True
        if dirty and self.isVisible():
            self.update()

    def _panel_rect(self) -> QRectF:
        margin = 14.0
        return QRectF(margin, margin, max(100.0, self.width() - 2 * margin), max(80.0, self.height() - 2 * margin))

    def _norm_from_pos(self, pos: QPointF) -> tuple[float, float]:
        r = self._panel_rect()
        nx = (pos.x() - r.left()) / max(1.0, r.width())
        ny = (pos.y() - r.top()) / max(1.0, r.height())
        return max(0.0, min(1.0, nx)), max(0.0, min(1.0, ny))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.interactive and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = True
            nx, ny = self._norm_from_pos(event.position())
            if self._on_interactive_touch:
                self._on_interactive_touch(nx, ny, True)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.interactive and self._mouse_down:
            nx, ny = self._norm_from_pos(event.position())
            if self._on_interactive_touch:
                self._on_interactive_touch(nx, ny, True)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.interactive and self._mouse_down:
            self._mouse_down = False
            nx, ny = self._norm_from_pos(event.position())
            if self._on_interactive_touch:
                self._on_interactive_touch(nx, ny, False)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        if self.render_opacity < 0.999:
            painter.setOpacity(max(0.0, min(1.0, self.render_opacity)))

        d = self.config.get("design", {})
        zones = self.config.get("zones", {})
        sliders_cfg = self.config.get("sliders", {})
        buttons = self.config.get("buttons", [])
        lang = self.config.get("general", {}).get("language", "uz")

        panel = self._panel_rect()
        sf = min(panel.width() / 540.0, panel.height() / 310.0)
        radius = float(d.get("corner_radius", 24)) * sf

        # 1. Outer ambient glow
        glow_int = int(d.get("glow_intensity", 55))
        if glow_int > 0:
            glow_col = QColor(d.get("glow_color", "#FF6B35"))
            for step in range(4, 0, -1):
                pad = step * 3.0 * sf
                alpha = int((glow_int / 100.0) * (24 / step))
                glow_col.setAlpha(max(0, min(255, alpha)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow_col)
                painter.drawRoundedRect(panel.adjusted(-pad, -pad, pad, pad), radius + pad * 0.5, radius + pad * 0.5)

        # 2. Main glass panel background
        bg_color = _qcolor(d.get("panel_bg", "#15121F"), int(d.get("panel_opacity", 88)))
        bg_grad = QLinearGradient(panel.topLeft(), panel.bottomRight())
        bg_top = QColor(bg_color)
        bg_top.setRed(min(255, bg_top.red() + 12))
        bg_top.setGreen(min(255, bg_top.green() + 10))
        bg_top.setBlue(min(255, bg_top.blue() + 16))
        bg_grad.setColorAt(0.0, bg_top)
        bg_grad.setColorAt(1.0, bg_color)

        painter.setBrush(bg_grad)
        border_w = float(d.get("panel_border_width", 1.5)) * sf
        if border_w > 0.05:
            border_col = _qcolor(d.get("panel_border", "#FFFFFF"), int(d.get("panel_border_opacity", 22)))
            painter.setPen(QPen(border_col, border_w))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(panel, radius, radius)

        # Layout geometry
        pad = 16.0 * sf
        slider_w = float(d.get("slider_width", 62)) * sf
        slider_w = max(32.0 * sf, min(92.0 * sf, slider_w))
        gap = 12.0 * sf

        left_enabled = zones.get("left_action", "brightness") != "disabled"
        right_enabled = zones.get("right_action", "volume") != "disabled"
        top_enabled = bool(zones.get("top_enabled", True)) and len(buttons) > 0
        bottom_enabled = zones.get("bottom_action", "video_scrub") != "disabled"

        left_rect = QRectF(panel.left() + pad, panel.top() + pad, slider_w, panel.height() - 2 * pad)
        right_rect = QRectF(panel.right() - pad - slider_w, panel.top() + pad, slider_w, panel.height() - 2 * pad)

        center_left = (left_rect.right() + gap) if left_enabled else (panel.left() + pad)
        center_right = (right_rect.left() - gap) if right_enabled else (panel.right() - pad)
        center_w = max(80.0 * sf, center_right - center_left)

        top_h = (64.0 * sf) if top_enabled else 0.0
        bot_h = (48.0 * sf) if bottom_enabled else 0.0

        top_rect = QRectF(center_left, panel.top() + pad, center_w, top_h)
        bot_rect = QRectF(center_left, panel.bottom() - pad - bot_h, center_w, bot_h)

        mid_top = top_rect.bottom() + (gap if top_enabled else 0.0)
        mid_bot = bot_rect.top() - (gap if bottom_enabled else 0.0)
        mid_rect = QRectF(center_left, mid_top, center_w, max(40.0 * sf, mid_bot - mid_top))

        # 3. Draw Left & Right Sliders
        if left_enabled:
            la = zones.get("left_action", "brightness")
            self._draw_vertical_slider(painter, left_rect, la, d, sliders_cfg, sf, is_active=(self.active_zone == "left"))
        if right_enabled:
            ra = zones.get("right_action", "volume")
            self._draw_vertical_slider(painter, right_rect, ra, d, sliders_cfg, sf, is_active=(self.active_zone == "right"))

        # 4. Draw Top Shortcut Buttons
        if top_enabled:
            self._draw_top_buttons(painter, top_rect, buttons, d, sf)

        # 5. Draw Center Status Card
        if d.get("show_center_card", True):
            self._draw_center_card(painter, mid_rect, d, lang, sf)

        # 6. Draw Bottom Video Scrubber / Action Bar
        if bottom_enabled:
            self._draw_bottom_bar(painter, bot_rect, d, sf, is_active=(self.active_zone == "bottom"))

        # 7. Optional Finger Indicator Dot
        if d.get("show_finger_dot", True) and self.finger_down:
            fx = panel.left() + self.finger_x * panel.width()
            fy = panel.top() + self.finger_y * panel.height()
            dot_col = QColor(d.get("finger_dot_color", "#5CE1FF"))
            rad_grad = QRadialGradient(QPointF(fx, fy), 18.0 * sf)
            c1 = QColor(dot_col)
            c1.setAlpha(210)
            c2 = QColor(dot_col)
            c2.setAlpha(0)
            rad_grad.setColorAt(0.0, c1)
            rad_grad.setColorAt(1.0, c2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(rad_grad)
            painter.drawEllipse(QPointF(fx, fy), 18.0 * sf, 18.0 * sf)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(QPointF(fx, fy), 4.5 * sf, 4.5 * sf)

        painter.end()

    def _draw_vertical_slider(
        self,
        painter: QPainter,
        rect: QRectF,
        action: str,
        d: dict[str, Any],
        sliders_cfg: dict[str, Any],
        sf: float,
        is_active: bool,
    ) -> None:
        r = min(rect.width() * 0.42, 22.0 * sf)
        track_bg = _qcolor(d.get("button_bg", "#262238"), 85)
        painter.setPen(QPen(_qcolor(d.get("panel_border", "#FFFFFF"), 38 if is_active else 16), 1.4 * sf))
        painter.setBrush(track_bg)
        painter.drawRoundedRect(rect, r, r)

        if action == "brightness":
            val = self._disp_brightness
            pct = max(0.0, min(1.0, val / 100.0))
            top_c = QColor(d.get("brightness_top", "#FF8C32"))
            bot_c = QColor(d.get("brightness_bottom", "#FFD54F"))
            icon_name = "sun"
        elif action == "volume":
            max_vol = float(sliders_cfg.get("volume_max", 100))
            val = self._disp_volume
            pct = max(0.0, min(1.0, val / max(1.0, max_vol)))
            top_c = QColor(d.get("volume_top", "#4A6BFF"))
            bot_c = QColor(d.get("volume_bottom", "#32D4FF"))
            icon_name = "mute" if self.is_muted else "volume"
        else:
            val = 50.0
            pct = 0.5
            top_c = QColor(d.get("scrub_fill", "#38D9FF"))
            bot_c = QColor(d.get("volume_top", "#4A6BFF"))
            icon_name = "bolt"

        # Fill bar clipped inside rounded track
        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect.adjusted(1, 1, -1, -1), max(2.0, r - 1), max(2.0, r - 1))
        painter.setClipPath(clip)

        fill_h = max(rect.width() * 0.55, rect.height() * pct)
        fill_rect = QRectF(rect.left(), rect.bottom() - fill_h, rect.width(), fill_h)
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(1.0, bot_c)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawRect(fill_rect)

        # Active highlight rim on top edge of fill
        if is_active:
            hl = QColor("#FFFFFF")
            hl.setAlpha(140)
            painter.setBrush(hl)
            painter.drawRect(QRectF(rect.left() + 8 * sf, fill_rect.top() + 2 * sf, rect.width() - 16 * sf, 3.0 * sf))
        painter.restore()

        # Numeric readout at top of slider
        if d.get("show_percentages", True) and action in ("brightness", "volume"):
            font = QFont("Sans Serif", max(8, int(round(11 * sf))), QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QColor(d.get("text_primary", "#FFFFFF")))
            painter.drawText(
                QRectF(rect.left(), rect.top() + 6 * sf, rect.width(), 22 * sf),
                Qt.AlignmentFlag.AlignCenter,
                f"{int(round(val))}",
            )

        # Icon at bottom of slider
        if d.get("show_icons", True):
            icon_sz = min(24.0 * sf, rect.width() * 0.45)
            icon_rect = QRectF(
                rect.center().x() - icon_sz * 0.5,
                rect.bottom() - icon_sz - 12.0 * sf,
                icon_sz,
                icon_sz,
            )
            draw_vector_icon(painter, icon_name, icon_rect, QColor(d.get("icon_color", "#FFFFFF")), 1.8)

    def _draw_top_buttons(
        self,
        painter: QPainter,
        rect: QRectF,
        buttons: list[dict[str, Any]],
        d: dict[str, Any],
        sf: float,
    ) -> None:
        n = len(buttons)
        if n == 0:
            return
        gap = 7.0 * sf
        bw = (rect.width() - gap * (n - 1)) / n
        show_labels = bool(d.get("show_button_labels", True))
        show_icons = bool(d.get("show_icons", True))

        for i, btn in enumerate(buttons):
            brect = QRectF(rect.left() + i * (bw + gap), rect.top(), bw, rect.height())
            is_hov = (i == self.hovered_button)
            accent = str(btn.get("accent") or "").strip()
            fill_hex = accent if (is_hov and accent) else (d.get("button_hover", "#3D7CFF") if is_hov else d.get("button_bg", "#262238"))
            fill_col = _qcolor(fill_hex, 95 if is_hov else 82)
            bdr_col = _qcolor(accent if accent else d.get("button_border", "#FFFFFF"), 75 if is_hov else 18)

            painter.setPen(QPen(bdr_col, 1.3 * sf))
            painter.setBrush(fill_col)
            painter.drawRoundedRect(brect, 13.0 * sf, 13.0 * sf)

            icon_color = QColor("#FFFFFF") if is_hov else QColor(d.get("icon_color", "#FFFFFF"))
            text_color = QColor("#FFFFFF") if is_hov else QColor(d.get("text_primary", "#FFFFFF"))

            if show_icons:
                isz = min(20.0 * sf, brect.height() * 0.36)
                iy = brect.top() + (10.0 * sf if show_labels else (brect.height() - isz) * 0.5)
                irect = QRectF(brect.center().x() - isz * 0.5, iy, isz, isz)
                draw_vector_icon(painter, str(btn.get("icon", "bolt")), irect, icon_color, 1.7)

            if show_labels:
                font = QFont("Sans Serif", max(7, int(round(8.5 * sf))), QFont.Weight.Medium)
                painter.setFont(font)
                painter.setPen(text_color)
                trect = QRectF(brect.left() + 3 * sf, brect.bottom() - 22 * sf, brect.width() - 6 * sf, 18 * sf)
                label = str(btn.get("label", ""))
                fm = painter.fontMetrics()
                elided = fm.elidedText(label, Qt.TextElideMode.ElideRight, int(trect.width()))
                painter.drawText(trect, Qt.AlignmentFlag.AlignCenter, elided)

    def _draw_center_card(
        self,
        painter: QPainter,
        rect: QRectF,
        d: dict[str, Any],
        lang: str,
        sf: float,
    ) -> None:
        bg = _qcolor(d.get("center_card_bg", "#1B1729"), 78)
        bdr = _qcolor(d.get("panel_border", "#FFFFFF"), 18)
        painter.setPen(QPen(bdr, 1.1 * sf))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, 16.0 * sf, 16.0 * sf)

        if self._flash_alpha > 0.02:
            fc = QColor(d.get("button_hover", "#3D7CFF"))
            fc.setAlpha(int(self._flash_alpha * 70))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(fc)
            painter.drawRoundedRect(rect, 16.0 * sf, 16.0 * sf)

        title = self.center_title
        subtitle = self.center_subtitle
        icon = self.center_icon

        if not title:
            title = "TouchDeck"
            subtitle = tr(lang, "hud_ready")
            icon = ""

        primary_col = QColor(d.get("text_primary", "#FFFFFF"))
        sec_col = QColor(d.get("text_secondary", "#B9B4CC"))

        if icon and d.get("show_icons", True):
            isz = min(28.0 * sf, rect.height() * 0.28)
            irect = QRectF(rect.center().x() - isz * 0.5, rect.top() + rect.height() * 0.14, isz, isz)
            draw_vector_icon(painter, icon, irect, primary_col, 2.0)
            title_y = irect.bottom() + 6 * sf
        else:
            title_y = rect.center().y() - 20 * sf

        is_numeric = title.rstrip("%").isdigit()
        t_font = QFont("Sans Serif", max(10, int(round((28 if is_numeric else 15) * sf))), QFont.Weight.Bold)
        painter.setFont(t_font)
        painter.setPen(primary_col)
        title_h = (36 if is_numeric else 24) * sf
        painter.drawText(QRectF(rect.left() + 8 * sf, title_y, rect.width() - 16 * sf, title_h), Qt.AlignmentFlag.AlignCenter, title)

        if subtitle:
            s_font = QFont("Sans Serif", max(8, int(round(10.5 * sf))))
            painter.setFont(s_font)
            painter.setPen(sec_col)
            painter.drawText(
                QRectF(rect.left() + 10 * sf, title_y + title_h + 2 * sf, rect.width() - 20 * sf, 20 * sf),
                Qt.AlignmentFlag.AlignCenter,
                subtitle,
            )

    def _draw_bottom_bar(
        self,
        painter: QPainter,
        rect: QRectF,
        d: dict[str, Any],
        sf: float,
        is_active: bool,
    ) -> None:
        r = rect.height() * 0.45
        bg = _qcolor(d.get("scrub_bg", "#252136"), 88)
        bdr = _qcolor(d.get("scrub_fill", "#38D9FF") if is_active else d.get("panel_border", "#FFFFFF"), 65 if is_active else 18)
        painter.setPen(QPen(bdr, 1.3 * sf))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, r, r)

        icon_col = QColor(d.get("icon_color", "#FFFFFF"))
        isz = min(18.0 * sf, rect.height() * 0.42)
        if d.get("show_icons", True):
            draw_vector_icon(painter, "rewind", QRectF(rect.left() + 14 * sf, rect.center().y() - isz * 0.5, isz, isz), icon_col, 1.6)
            draw_vector_icon(painter, "forward", QRectF(rect.right() - 14 * sf - isz, rect.center().y() - isz * 0.5, isz, isz), icon_col, 1.6)

        # Inner track + glowing thumb
        track_l = rect.left() + 44 * sf
        track_r = rect.right() - 44 * sf
        track_w = max(20.0 * sf, track_r - track_l)
        track_h = 5.0 * sf
        track_y = rect.center().y() - track_h * 0.5

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_qcolor(d.get("panel_border", "#FFFFFF"), 18))
        painter.drawRoundedRect(QRectF(track_l, track_y, track_w, track_h), track_h * 0.5, track_h * 0.5)

        thumb_x = track_l + self._disp_scrub * track_w
        fill_col = QColor(d.get("scrub_fill", "#38D9FF"))
        painter.setBrush(fill_col)
        painter.drawRoundedRect(QRectF(track_l, track_y, max(track_h, thumb_x - track_l), track_h), track_h * 0.5, track_h * 0.5)

        # Glow around thumb
        thumb_col = QColor(d.get("scrub_thumb", "#6EE7FF"))
        thumb_r = (11.5 if is_active else 9.0) * sf
        rg = QRadialGradient(QPointF(thumb_x, rect.center().y()), thumb_r * 1.9)
        tc1 = QColor(thumb_col)
        tc1.setAlpha(180 if is_active else 110)
        tc2 = QColor(thumb_col)
        tc2.setAlpha(0)
        rg.setColorAt(0.0, tc1)
        rg.setColorAt(1.0, tc2)
        painter.setBrush(rg)
        painter.drawEllipse(QPointF(thumb_x, rect.center().y()), thumb_r * 1.9, thumb_r * 1.9)

        painter.setBrush(thumb_col)
        painter.drawEllipse(QPointF(thumb_x, rect.center().y()), thumb_r * 0.72, thumb_r * 0.72)


class TouchDeckHUD(QWidget):
    """Floating, frameless, always-on-top, non-focus-stealing HUD window for Wayland & X11."""

    def __init__(
        self,
        config: dict[str, Any],
        on_interactive_touch: Callable[[float, float, bool], None] | None = None,
    ) -> None:
        super().__init__(None)
        self.config = config
        self._test_mode = False
        self._opacity_val = 0.0
        self._target_opacity = 0.0

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._apply_window_flags(interactive=False)

        self.canvas = TouchDeckCanvas(config, interactive=False, on_interactive_touch=on_interactive_touch, parent=self)
        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._tick_fade)

        self.apply_config(config)

    def _apply_window_flags(self, interactive: bool) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if not interactive:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)

    def apply_config(self, config: dict[str, Any]) -> None:
        self.config = config
        self.canvas.update_config(config)
        d = config.get("design", {})
        scale = max(70, min(150, int(d.get("scale", 100)))) / 100.0
        w = int(round(568 * scale))
        h = int(round(338 * scale))
        self.setFixedSize(w, h)
        self.canvas.setGeometry(0, 0, w, h)
        self.reposition()

    def reposition(self) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        d = self.config.get("design", {})
        pos = d.get("hud_position", "center")
        ox = int(d.get("hud_offset_x", 0))
        oy = int(d.get("hud_offset_y", 0))
        margin = 32

        if pos == "bottom_center":
            x = geo.center().x() - self.width() // 2
            y = geo.bottom() - self.height() - margin
        elif pos == "top_center":
            x = geo.center().x() - self.width() // 2
            y = geo.top() + margin
        elif pos == "bottom_left":
            x = geo.left() + margin
            y = geo.bottom() - self.height() - margin
        elif pos == "bottom_right":
            x = geo.right() - self.width() - margin
            y = geo.bottom() - self.height() - margin
        elif pos == "top_left":
            x = geo.left() + margin
            y = geo.top() + margin
        elif pos == "top_right":
            x = geo.right() - self.width() - margin
            y = geo.top() + margin
        else:  # center
            x = geo.center().x() - self.width() // 2
            y = geo.center().y() - self.height() // 2

        self.move(x + ox, y + oy)

    def show_hud(self, interactive: bool = False) -> None:
        if self._test_mode != interactive:
            self._test_mode = interactive
            was_vis = self.isVisible()
            self._apply_window_flags(interactive=interactive)
            self.canvas.interactive = interactive
            if was_vis:
                self.show()

        self.reposition()
        anim_ms = int(self.config.get("design", {}).get("animation_ms", 140))
        if anim_ms <= 0:
            self._opacity_val = 1.0
            self._target_opacity = 1.0
            self.canvas.render_opacity = 1.0
            self.canvas.update()
            self.show()
            return

        self._target_opacity = 1.0
        if not self.isVisible():
            self._opacity_val = 0.05
            self.canvas.render_opacity = self._opacity_val
            self.show()
        if not self._fade_timer.isActive():
            self._fade_timer.start()

    def hide_hud(self) -> None:
        self._test_mode = False
        anim_ms = int(self.config.get("design", {}).get("animation_ms", 140))
        if anim_ms <= 0 or not self.isVisible():
            self._opacity_val = 0.0
            self._target_opacity = 0.0
            self.canvas.render_opacity = 0.0
            self.hide()
            return
        self._target_opacity = 0.0
        if not self._fade_timer.isActive():
            self._fade_timer.start()

    def _tick_fade(self) -> None:
        anim_ms = max(40, int(self.config.get("design", {}).get("animation_ms", 140)))
        step = 16.0 / float(anim_ms)
        if self._target_opacity > self._opacity_val:
            self._opacity_val = min(1.0, self._opacity_val + step)
            self.canvas.render_opacity = self._opacity_val
            self.canvas.update()
            if self._opacity_val >= 0.99:
                self.canvas.render_opacity = 1.0
                self._fade_timer.stop()
        else:
            self._opacity_val = max(0.0, self._opacity_val - step * 1.25)
            self.canvas.render_opacity = self._opacity_val
            self.canvas.update()
            if self._opacity_val <= 0.01:
                self._fade_timer.stop()
                self.hide()
