"""Full-featured TouchDeck Settings Window (6 tabs, full color & zone customization, live preview)."""

from __future__ import annotations

import copy
import getpass
import os
from pathlib import Path
from typing import Any, Callable

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from touchdeck import __app_name__, __version__
from touchdeck.core.config import ConfigManager, THEME_PRESETS
from touchdeck.core.i18n import tr
from touchdeck.ui.hud_overlay import TouchDeckCanvas
from touchdeck.ui.icons import ICON_KEYS
from touchdeck.ui.widgets import (
    ColorPickerButton,
    LabeledSlider,
    PresetSwatchButton,
    SettingsCard,
    ToggleSwitch,
)

SETTINGS_QSS = """
QMainWindow, QWidget#rootWidget, QStackedWidget, QScrollArea, QWidget#scrollPage {
    background-color: #100E18;
    color: #F1F5F9;
    font-family: "Inter", "Ubuntu", "Cantarell", "Noto Sans", sans-serif;
    font-size: 13px;
}
QFrame#sidebar {
    background-color: #161322;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
}
QListWidget#navList {
    background: transparent;
    border: none;
    outline: none;
    padding: 4px 8px;
}
QListWidget#navList::item {
    padding: 11px 14px;
    margin: 2px 0;
    border-radius: 10px;
    color: #B4AEC7;
    font-weight: 500;
}
QListWidget#navList::item:hover {
    background-color: rgba(255, 255, 255, 0.06);
    color: #FFFFFF;
}
QListWidget#navList::item:selected {
    background-color: rgba(124, 58, 237, 0.28);
    color: #FFFFFF;
    font-weight: 600;
}
QFrame#settingsCard {
    background-color: #181526;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
}
QLabel#pageTitle {
    font-size: 22px;
    font-weight: 700;
    color: #FFFFFF;
}
QLabel#cardTitle {
    font-size: 14px;
    font-weight: 700;
    color: #E2E8F0;
    margin-bottom: 2px;
}
QLabel#fieldLabel {
    color: #E2E8F0;
    font-weight: 500;
}
QLabel#subLabel {
    color: #94A3B8;
    font-size: 11.5px;
}
QLabel#valueBadge {
    color: #A78BFA;
    font-weight: 700;
    font-family: monospace;
}
QComboBox, QLineEdit, QSpinBox {
    background-color: #231F36;
    color: #F8FAFC;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    padding: 6px 10px;
    min-height: 20px;
}
QComboBox:hover, QLineEdit:hover, QSpinBox:hover {
    border-color: #7C3AED;
}
QComboBox QAbstractItemView {
    background-color: #231F36;
    color: #F8FAFC;
    selection-background-color: #7C3AED;
    border: 1px solid rgba(255, 255, 255, 0.14);
}
QPushButton#primaryBtn {
    background-color: #7C3AED;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 9px 16px;
    font-weight: 600;
}
QPushButton#primaryBtn:hover {
    background-color: #8B5CF6;
}
QPushButton#secondaryBtn {
    background-color: #262238;
    color: #E2E8F0;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 500;
}
QPushButton#secondaryBtn:hover {
    background-color: #322D4A;
    border-color: rgba(255, 255, 255, 0.25);
}
QPushButton#dangerBtn {
    background-color: rgba(239, 68, 68, 0.16);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.35);
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton#dangerBtn:hover {
    background-color: rgba(239, 68, 68, 0.28);
}
QSlider::groove:horizontal {
    height: 6px;
    background: #2C2740;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #7C3AED;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
    background: #FFFFFF;
    border: 2px solid #7C3AED;
}
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.18);
    border-radius: 4px;
    min-height: 28px;
}
"""

ACTION_KEYS = [
    "text_editor",
    "screenshot",
    "show_desktop",
    "play_pause",
    "toggle_mute",
    "next_track",
    "prev_track",
    "terminal",
    "browser",
    "file_manager",
    "lock_screen",
    "custom_command",
    "shortcut",
]

TRIGGER_KEYS = [
    "left_ctrl",
    "right_ctrl",
    "left_alt",
    "right_alt",
    "left_super",
    "right_super",
    "caps_lock",
    "right_shift",
]

HUD_POSITIONS = [
    "center",
    "bottom_center",
    "top_center",
    "bottom_left",
    "bottom_right",
    "top_left",
    "top_right",
]

COLOR_FIELDS = [
    ("panel_bg", "color_panel_bg"),
    ("panel_border", "color_panel_border"),
    ("glow_color", "color_glow"),
    ("center_card_bg", "color_center_card"),
    ("brightness_top", "color_brightness_top"),
    ("brightness_bottom", "color_brightness_bottom"),
    ("volume_top", "color_volume_top"),
    ("volume_bottom", "color_volume_bottom"),
    ("scrub_bg", "color_scrub_bg"),
    ("scrub_fill", "color_scrub_fill"),
    ("scrub_thumb", "color_scrub_thumb"),
    ("button_bg", "color_button_bg"),
    ("button_hover", "color_button_hover"),
    ("button_border", "color_button_border"),
    ("text_primary", "color_text_primary"),
    ("text_secondary", "color_text_secondary"),
    ("icon_color", "color_icon"),
    ("finger_dot_color", "color_finger_dot"),
]


class SettingsWindow(QMainWindow):
    """Complete multi-tab Settings window with live previews and full customization."""

    def __init__(
        self,
        config_mgr: ConfigManager,
        on_toggle_test_hud: Callable[[], bool],
        on_preview_touch: Callable[[float, float, bool], None],
        on_autostart_change: Callable[[bool], None],
        get_diagnostics: Callable[[], dict[str, str]],
        on_rescan_devices: Callable[[], None],
        on_fix_permissions: Callable[[], tuple[bool, str]] | None = None,
    ) -> None:
        super().__init__()
        self.cfg = config_mgr
        self._on_toggle_test_hud = on_toggle_test_hud
        self._on_preview_touch = on_preview_touch
        self._on_autostart_change = on_autostart_change
        self._get_diagnostics = get_diagnostics
        self._on_rescan_devices = on_rescan_devices
        self._on_fix_permissions = on_fix_permissions

        self._current_tab = 0
        self._test_hud_active = False
        self._previews: list[TouchDeckCanvas] = []
        self._color_pickers: dict[str, ColorPickerButton] = {}
        self._preset_buttons: dict[str, PresetSwatchButton] = {}
        self._diag_labels: dict[str, QLabel] = {}

        self.setWindowTitle(f"{__app_name__} — v{__version__}")
        self.resize(980, 680)
        self.setMinimumSize(820, 560)
        self.setStyleSheet(SETTINGS_QSS)

        icon_path = Path(__file__).resolve().parents[1] / "assets" / "touchdeck.svg"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._build_ui()
        self.cfg.subscribe(self._on_config_external_update)

    @property
    def lang(self) -> str:
        return str(self.cfg.get("general", "language", "uz"))

    def t(self, msg_key: str, /, **kwargs: object) -> str:
        return tr(self.lang, msg_key, **kwargs)

    def _on_config_external_update(self, data: dict[str, Any]) -> None:
        for p in self._previews:
            p.update_config(data)

    def update_preview_state(self, **kwargs: object) -> None:
        for p in self._previews:
            p.set_state(**kwargs)  # type: ignore[arg-type]

    def set_test_hud_active(self, active: bool) -> None:
        self._test_hud_active = active
        if hasattr(self, "_test_hud_btn"):
            self._test_hud_btn.setText(self.t("stop_test_hud_btn") if active else self.t("test_hud_btn"))

    def _build_ui(self) -> None:
        self._previews.clear()
        self._color_pickers.clear()
        self._preset_buttons.clear()
        self._diag_labels.clear()

        root = QWidget()
        root.setObjectName("rootWidget")
        self.setCentralWidget(root)

        main_lay = QHBoxLayout(root)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        # Left Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(252)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(14, 18, 14, 16)
        sb_lay.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QLabel()
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "touchdeck.svg"
        if icon_path.exists():
            logo_lbl.setPixmap(QIcon(str(icon_path)).pixmap(34, 34))
        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        app_lbl = QLabel(__app_name__)
        app_lbl.setStyleSheet("font-size: 16px; font-weight: 800; color: #FFFFFF;")
        ver_lbl = QLabel(f"Linux v{__version__}")
        ver_lbl.setObjectName("subLabel")
        brand_col.addWidget(app_lbl)
        brand_col.addWidget(ver_lbl)
        brand_row.addWidget(logo_lbl)
        brand_row.addLayout(brand_col)
        brand_row.addStretch()
        sb_lay.addLayout(brand_row)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("navList")
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        tabs = [
            ("⚙  " + self.t("tab_general")),
            ("🎨  " + self.t("tab_design")),
            ("📐  " + self.t("tab_zones")),
            ("⌨  " + self.t("tab_buttons")),
            ("🎚  " + self.t("tab_sliders")),
            ("🩺  " + self.t("tab_support")),
        ]
        for label in tabs:
            self.nav_list.addItem(QListWidgetItem(label))
        self.nav_list.setCurrentRow(self._current_tab)
        self.nav_list.currentRowChanged.connect(self._on_tab_change)
        sb_lay.addWidget(self.nav_list, 1)

        # Live Touchpad hardware status pill
        self._status_pill = QLabel()
        self._status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_pill.setStyleSheet(
            "background-color: rgba(255,255,255,0.06); color: #94A3B8; "
            "border-radius: 8px; padding: 6px 8px; font-size: 11.5px; font-weight: 600;"
        )
        sb_lay.addWidget(self._status_pill)

        # Test HUD quick button in sidebar footer
        self._test_hud_btn = QPushButton(
            self.t("stop_test_hud_btn") if self._test_hud_active else self.t("test_hud_btn")
        )
        self._test_hud_btn.setObjectName("primaryBtn")
        self._test_hud_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._test_hud_btn.clicked.connect(self._handle_test_hud)
        sb_lay.addWidget(self._test_hud_btn)

        main_lay.addWidget(sidebar)

        # Right Stacked Content
        self.stack = QStackedWidget()
        self.stack.addWidget(self._wrap_scroll(self._build_general_tab()))
        self.stack.addWidget(self._wrap_scroll(self._build_design_tab()))
        self.stack.addWidget(self._wrap_scroll(self._build_zones_tab()))
        self.stack.addWidget(self._wrap_scroll(self._build_buttons_tab()))
        self.stack.addWidget(self._wrap_scroll(self._build_sliders_tab()))
        self.stack.addWidget(self._wrap_scroll(self._build_support_tab()))
        self.stack.setCurrentIndex(self._current_tab)

        main_lay.addWidget(self.stack, 1)
        self._update_permission_banners()

    def _wrap_scroll(self, content: QWidget) -> QScrollArea:
        content.setObjectName("scrollPage")
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(content)
        return sa

    def _on_tab_change(self, index: int) -> None:
        if index >= 0:
            self._current_tab = index
            self.stack.setCurrentIndex(index)
            if index == 5:
                self.refresh_diagnostics()

    def _handle_test_hud(self) -> None:
        active = self._on_toggle_test_hud()
        self.set_test_hud_active(active)

    def _make_toggle_row(
        self, title: str, desc: str, checked: bool, on_change: Callable[[bool], None]
    ) -> QHBoxLayout:
        row = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setObjectName("fieldLabel")
        col.addWidget(t_lbl)
        if desc:
            d_lbl = QLabel(desc)
            d_lbl.setObjectName("subLabel")
            d_lbl.setWordWrap(True)
            col.addWidget(d_lbl)
        sw = ToggleSwitch(checked)
        sw.toggled.connect(on_change)
        row.addLayout(col, 1)
        row.addWidget(sw)
        return row

    def _make_combo_row(
        self,
        title: str,
        desc: str,
        items: list[tuple[str, str]],
        current_value: str,
        on_change: Callable[[str], None],
    ) -> QHBoxLayout:
        row = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setObjectName("fieldLabel")
        col.addWidget(t_lbl)
        if desc:
            d_lbl = QLabel(desc)
            d_lbl.setObjectName("subLabel")
            d_lbl.setWordWrap(True)
            col.addWidget(d_lbl)
        combo = QComboBox()
        combo.setMinimumWidth(210)
        sel_idx = 0
        for idx, (val, text) in enumerate(items):
            combo.addItem(text, val)
            if val == current_value:
                sel_idx = idx
        combo.setCurrentIndex(sel_idx)
        combo.currentIndexChanged.connect(lambda i: on_change(str(combo.itemData(i))))
        row.addLayout(col, 1)
        row.addWidget(combo)
        return row

    # ---------------- TAB 1: GENERAL ----------------
    def _build_general_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(14)

        title = QLabel(self.t("tab_general"))
        title.setObjectName("pageTitle")
        lay.addWidget(title)

        # One-click Touchpad Permission Banner (auto-hidden once touchpad is accessible)
        self._perm_banner = QFrame()
        self._perm_banner.setStyleSheet(
            "QFrame { background-color: rgba(245, 158, 11, 0.14); "
            "border: 1px solid rgba(245, 158, 11, 0.45); border-radius: 14px; }"
        )
        pb_lay = QHBoxLayout(self._perm_banner)
        pb_lay.setContentsMargins(16, 12, 16, 12)
        pb_lay.setSpacing(12)
        pb_col = QVBoxLayout()
        pb_col.setSpacing(3)
        pb_t = QLabel("⚠  " + self.t("perm_banner_title"))
        pb_t.setStyleSheet("color: #FCD34D; font-weight: 700; font-size: 13.5px; border: none; background: transparent;")
        pb_d = QLabel(self.t("perm_banner_desc"))
        pb_d.setWordWrap(True)
        pb_d.setStyleSheet("color: #FDE68A; font-size: 12px; border: none; background: transparent;")
        pb_col.addWidget(pb_t)
        pb_col.addWidget(pb_d)
        pb_btn = QPushButton("🔓 " + self.t("perm_enable_btn"))
        pb_btn.setObjectName("primaryBtn")
        pb_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pb_btn.clicked.connect(self._handle_fix_permissions)
        pb_lay.addLayout(pb_col, 1)
        pb_lay.addWidget(pb_btn)
        lay.addWidget(self._perm_banner)

        # Interactive Preview Hero Card
        hero = SettingsCard()
        hero_row = QHBoxLayout()
        hero_row.setSpacing(16)

        preview = TouchDeckCanvas(
            self.cfg.data, interactive=True, on_interactive_touch=self._on_preview_touch
        )
        preview.setFixedSize(360, 214)
        self._previews.append(preview)
        hero_row.addWidget(preview)

        info_col = QVBoxLayout()
        info_col.setSpacing(8)
        g = self.cfg.data["general"]
        key_label = self.t(f"key_{g.get('trigger_key', 'left_ctrl')}")
        desc_key = "general_desc_toggle" if g.get("trigger_mode") == "toggle" else "general_desc"
        desc_lbl = QLabel(self.t(desc_key, key=key_label))
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("color: #E2E8F0; font-size: 13px; line-height: 1.4;")
        hint_lbl = QLabel("✨ " + self.t("preview_hint"))
        hint_lbl.setObjectName("subLabel")
        hint_lbl.setWordWrap(True)
        info_col.addStretch()
        info_col.addWidget(desc_lbl)
        info_col.addWidget(hint_lbl)
        info_col.addStretch()
        hero_row.addLayout(info_col, 1)
        hero.card_layout.addLayout(hero_row)
        lay.addWidget(hero)

        # Core settings card
        card = SettingsCard()
        lang_items = [("uz", "O‘zbekcha"), ("en", "English"), ("ru", "Русский")]
        card.card_layout.addLayout(
            self._make_combo_row(
                self.t("language"),
                "",
                lang_items,
                g.get("language", "uz"),
                self._on_language_changed,
            )
        )

        card.card_layout.addLayout(
            self._make_toggle_row(
                self.t("enable_touchdeck"),
                self.t("enable_touchdeck_desc"),
                bool(g.get("enabled", True)),
                lambda v: self.cfg.set("general", "enabled", v),
            )
        )

        key_items = [(k, self.t(f"key_{k}")) for k in TRIGGER_KEYS]
        card.card_layout.addLayout(
            self._make_combo_row(
                self.t("trigger_key"),
                self.t("trigger_key_desc"),
                key_items,
                g.get("trigger_key", "left_ctrl"),
                lambda v: self._set_general_and_rebuild("trigger_key", v),
            )
        )

        mode_items = [
            ("hold", self.t("mode_hold")),
            ("toggle", self.t("mode_toggle")),
        ]
        card.card_layout.addLayout(
            self._make_combo_row(
                self.t("trigger_mode"),
                "",
                mode_items,
                g.get("trigger_mode", "hold"),
                lambda v: self._set_general_and_rebuild("trigger_mode", v),
            )
        )

        card.card_layout.addLayout(
            self._make_toggle_row(
                self.t("show_hud"),
                self.t("show_hud_desc"),
                bool(g.get("show_hud", True)),
                lambda v: self.cfg.set("general", "show_hud", v),
            )
        )

        card.card_layout.addLayout(
            self._make_toggle_row(
                self.t("grab_touchpad"),
                self.t("grab_touchpad_desc"),
                bool(g.get("grab_touchpad", True)),
                lambda v: self.cfg.set("general", "grab_touchpad", v),
            )
        )

        card.card_layout.addLayout(
            self._make_toggle_row(
                self.t("autostart"),
                self.t("autostart_desc"),
                bool(g.get("autostart", False)),
                self._on_autostart_toggled,
            )
        )

        lay.addWidget(card)
        lay.addStretch()
        return page

    def _on_language_changed(self, lang: str) -> None:
        self.cfg.set("general", "language", lang)
        QTimer.singleShot(0, self._build_ui)

    def _set_general_and_rebuild(self, key: str, value: Any) -> None:
        self.cfg.set("general", key, value)
        QTimer.singleShot(0, self._build_ui)

    def _on_autostart_toggled(self, enabled: bool) -> None:
        self.cfg.set("general", "autostart", enabled)
        self._on_autostart_change(enabled)

    # ---------------- TAB 2: DESIGN & COLORS ----------------
    def _build_design_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel(self.t("tab_design"))
        title.setObjectName("pageTitle")
        reset_btn = QPushButton(self.t("reset_design"))
        reset_btn.setObjectName("secondaryBtn")
        reset_btn.clicked.connect(self._reset_design)
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(reset_btn)
        lay.addLayout(hdr)

        # Live Preview Banner
        prev_card = SettingsCard()
        prev_row = QHBoxLayout()
        prev_row.addStretch()
        preview = TouchDeckCanvas(
            self.cfg.data, interactive=True, on_interactive_touch=self._on_preview_touch
        )
        preview.setFixedSize(440, 256)
        self._previews.append(preview)
        prev_row.addWidget(preview)
        prev_row.addStretch()
        prev_card.card_layout.addLayout(prev_row)
        lay.addWidget(prev_card)

        d = self.cfg.data["design"]

        # Theme Presets
        presets_card = SettingsCard(self.t("presets_title"))
        pgrid = QGridLayout()
        pgrid.setSpacing(10)
        cur_preset = d.get("preset", "ubuntu_sunset")
        for idx, (pkey, pdata) in enumerate(THEME_PRESETS.items()):
            btn = PresetSwatchButton(pkey, self.t(f"preset_{pkey}"), pdata, selected=(pkey == cur_preset))
            btn.clicked.connect(lambda _c, k=pkey: self._apply_preset(k))
            self._preset_buttons[pkey] = btn
            pgrid.addWidget(btn, idx // 4, idx % 4)
        presets_card.card_layout.addLayout(pgrid)
        lay.addWidget(presets_card)

        # Granular Color Pickers (all 18 colors!)
        colors_card = SettingsCard(self.t("colors_title"))
        cgrid = QGridLayout()
        cgrid.setHorizontalSpacing(22)
        cgrid.setVerticalSpacing(8)
        for idx, (ckey, label_key) in enumerate(COLOR_FIELDS):
            row_w = QWidget()
            rlay = QHBoxLayout(row_w)
            rlay.setContentsMargins(0, 0, 0, 0)
            lbl = QLabel(self.t(label_key))
            lbl.setObjectName("fieldLabel")
            picker = ColorPickerButton(str(d.get(ckey, "#FFFFFF")))
            picker.colorChanged.connect(lambda hx, k=ckey: self._set_design_color(k, hx))
            self._color_pickers[ckey] = picker
            rlay.addWidget(lbl, 1)
            rlay.addWidget(picker)
            cgrid.addWidget(row_w, idx // 2, idx % 2)
        colors_card.card_layout.addLayout(cgrid)
        lay.addWidget(colors_card)

        # Geometry, Opacity, Scale, Position
        geo_card = SettingsCard(self.t("geometry_title"))
        geo_specs = [
            ("panel_opacity", "panel_opacity", 20, 100, "%"),
            ("panel_border_opacity", "border_opacity", 0, 100, "%"),
            ("glow_intensity", "glow_intensity", 0, 100, "%"),
            ("scale", "panel_scale", 70, 150, "%"),
            ("corner_radius", "corner_radius", 8, 40, " px"),
            ("slider_width", "slider_width", 42, 88, " px"),
            ("animation_ms", "animation_speed", 0, 350, " ms"),
        ]
        for gkey, lkey, mn, mx, suf in geo_specs:
            sl = LabeledSlider(self.t(lkey), mn, mx, int(d.get(gkey, mn)), suf)
            sl.valueChanged.connect(lambda v, k=gkey: self.cfg.set("design", k, v))
            geo_card.card_layout.addWidget(sl)

        # Border width (0..40 tenths -> 0.0..4.0 px)
        bw_sl = LabeledSlider(self.t("border_width"), 0, 40, int(round(float(d.get("panel_border_width", 1.5)) * 10)), " x0.1px")
        bw_sl.valueChanged.connect(lambda v: self.cfg.set("design", "panel_border_width", round(v / 10.0, 1)))
        geo_card.card_layout.addWidget(bw_sl)

        pos_items = [(p, self.t(f"pos_{p}")) for p in HUD_POSITIONS]
        geo_card.card_layout.addLayout(
            self._make_combo_row(
                self.t("hud_position"),
                "",
                pos_items,
                str(d.get("hud_position", "center")),
                lambda v: self.cfg.set("design", "hud_position", v),
            )
        )

        off_row = QHBoxLayout()
        off_row.addWidget(QLabel(self.t("hud_offset_x")))
        ox = QSpinBox()
        ox.setRange(-1000, 1000)
        ox.setValue(int(d.get("hud_offset_x", 0)))
        ox.valueChanged.connect(lambda v: self.cfg.set("design", "hud_offset_x", v))
        off_row.addWidget(ox)
        off_row.addSpacing(16)
        off_row.addWidget(QLabel(self.t("hud_offset_y")))
        oy = QSpinBox()
        oy.setRange(-1000, 1000)
        oy.setValue(int(d.get("hud_offset_y", 0)))
        oy.valueChanged.connect(lambda v: self.cfg.set("design", "hud_offset_y", v))
        off_row.addWidget(oy)
        off_row.addStretch()
        geo_card.card_layout.addLayout(off_row)
        lay.addWidget(geo_card)

        # Visibility switches
        vis_card = SettingsCard(self.t("visibility_title"))
        for vkey, lkey in (
            ("show_percentages", "show_percentages"),
            ("show_center_card", "show_center_card"),
            ("show_button_labels", "show_button_labels"),
            ("show_finger_dot", "show_finger_dot"),
            ("show_icons", "show_icons"),
        ):
            vis_card.card_layout.addLayout(
                self._make_toggle_row(
                    self.t(lkey),
                    "",
                    bool(d.get(vkey, True)),
                    lambda v, k=vkey: self.cfg.set("design", k, v),
                )
            )
        lay.addWidget(vis_card)
        lay.addStretch()
        return page

    def _apply_preset(self, preset_key: str) -> None:
        self.cfg.apply_preset(preset_key)
        d = self.cfg.data["design"]
        for k, btn in self._preset_buttons.items():
            btn.set_selected(k == preset_key)
        for ckey, picker in self._color_pickers.items():
            if ckey in d:
                picker.set_hex(str(d[ckey]))

    def _set_design_color(self, key: str, hex_val: str) -> None:
        self.cfg.set("design", "preset", "custom", save=False)
        for btn in self._preset_buttons.values():
            btn.set_selected(False)
        self.cfg.set("design", key, hex_val)

    def _reset_design(self) -> None:
        self.cfg.reset_design()
        QTimer.singleShot(0, self._build_ui)

    # ---------------- TAB 3: ZONES ----------------
    def _build_zones_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(14)

        title = QLabel(self.t("tab_zones"))
        title.setObjectName("pageTitle")
        lay.addWidget(title)

        z = self.cfg.data["zones"]
        card1 = SettingsCard(self.t("zones_title"))
        side_opts = [
            ("brightness", self.t("zone_brightness")),
            ("volume", self.t("zone_volume")),
            ("scroll", self.t("zone_scroll")),
            ("disabled", self.t("zone_disabled")),
        ]
        bot_opts = [
            ("video_scrub", self.t("zone_video_scrub")),
            ("workspace", self.t("zone_workspace")),
            ("window_switch", self.t("zone_window_switch")),
            ("disabled", self.t("zone_disabled")),
        ]

        card1.card_layout.addLayout(
            self._make_combo_row(
                self.t("left_zone"), "", side_opts, str(z.get("left_action", "brightness")),
                lambda v: self.cfg.set("zones", "left_action", v),
            )
        )
        card1.card_layout.addLayout(
            self._make_combo_row(
                self.t("right_zone"), "", side_opts, str(z.get("right_action", "volume")),
                lambda v: self.cfg.set("zones", "right_action", v),
            )
        )
        card1.card_layout.addLayout(
            self._make_combo_row(
                self.t("bottom_zone"), "", bot_opts, str(z.get("bottom_action", "video_scrub")),
                lambda v: self.cfg.set("zones", "bottom_action", v),
            )
        )
        card1.card_layout.addLayout(
            self._make_toggle_row(
                self.t("top_zone_enable"), "", bool(z.get("top_enabled", True)),
                lambda v: self.cfg.set("zones", "top_enabled", v),
            )
        )
        lay.addWidget(card1)

        card2 = SettingsCard(self.t("zones_layout_title"))
        for zkey, lkey, mn, mx in (
            ("side_zone_width_pct", "side_zone_width", 14, 32),
            ("top_zone_height_pct", "top_zone_height", 18, 40),
            ("bottom_zone_height_pct", "bottom_zone_height", 16, 36),
            ("deadzone_pct", "deadzone", 0, 10),
        ):
            sl = LabeledSlider(self.t(lkey), mn, mx, int(z.get(zkey, mn)), "%")
            sl.valueChanged.connect(lambda v, k=zkey: self.cfg.set("zones", k, v))
            card2.card_layout.addWidget(sl)

        for ikey, lkey in (
            ("invert_left", "invert_left"),
            ("invert_right", "invert_right"),
            ("invert_bottom", "invert_bottom"),
        ):
            card2.card_layout.addLayout(
                self._make_toggle_row(
                    self.t(lkey), "", bool(z.get(ikey, False)),
                    lambda v, k=ikey: self.cfg.set("zones", k, v),
                )
            )

        lay.addWidget(card2)
        lay.addStretch()
        return page

    # ---------------- TAB 4: BUTTONS ----------------
    def _build_buttons_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel(self.t("tab_buttons"))
        title.setObjectName("pageTitle")
        add_btn = QPushButton(self.t("add_button"))
        add_btn.setObjectName("primaryBtn")
        add_btn.setEnabled(len(self.cfg.data["buttons"]) < 6)
        add_btn.clicked.connect(self._add_shortcut_button)
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(add_btn)
        lay.addLayout(hdr)

        sub = QLabel(self.t("buttons_title"))
        sub.setObjectName("subLabel")
        lay.addWidget(sub)

        buttons = self.cfg.data["buttons"]
        for idx, b in enumerate(buttons):
            card = SettingsCard(f"#{idx + 1}")
            row1 = QHBoxLayout()
            row1.setSpacing(10)

            lbl_in = QLineEdit(str(b.get("label", "")))
            lbl_in.setPlaceholderText(self.t("btn_label"))
            lbl_in.textChanged.connect(lambda txt, i=idx: self._update_button(i, "label", txt))

            icon_cb = QComboBox()
            for ic in ICON_KEYS:
                icon_cb.addItem(ic, ic)
            cur_ic = str(b.get("icon", "bolt"))
            if cur_ic in ICON_KEYS:
                icon_cb.setCurrentIndex(ICON_KEYS.index(cur_ic))
            icon_cb.currentIndexChanged.connect(lambda ci, i=idx, cb=icon_cb: self._update_button(i, "icon", str(cb.itemData(ci))))

            act_cb = QComboBox()
            for ak in ACTION_KEYS:
                act_cb.addItem(self.t(f"action_{ak}"), ak)
            cur_act = str(b.get("action", "custom_command"))
            if cur_act in ACTION_KEYS:
                act_cb.setCurrentIndex(ACTION_KEYS.index(cur_act))
            act_cb.currentIndexChanged.connect(lambda ci, i=idx, cb=act_cb: self._update_button(i, "action", str(cb.itemData(ci))))

            accent_btn = ColorPickerButton(str(b.get("accent", "")))
            accent_btn.colorChanged.connect(lambda hx, i=idx: self._update_button(i, "accent", hx))

            clear_acc = QPushButton(self.t("btn_clear_accent"))
            clear_acc.setObjectName("secondaryBtn")
            clear_acc.setFixedWidth(56)
            clear_acc.clicked.connect(lambda _c, i=idx, ab=accent_btn: (ab.set_hex(""), self._update_button(i, "accent", "")))

            row1.addWidget(lbl_in, 2)
            row1.addWidget(icon_cb, 1)
            row1.addWidget(act_cb, 2)
            row1.addWidget(accent_btn)
            row1.addWidget(clear_acc)
            card.card_layout.addLayout(row1)

            row2 = QHBoxLayout()
            cmd_in = QLineEdit(str(b.get("command", "")))
            cmd_in.setPlaceholderText(self.t("btn_command") + " (e.g. code / ctrl+shift+t)")
            cmd_in.textChanged.connect(lambda txt, i=idx: self._update_button(i, "command", txt))
            row2.addWidget(cmd_in, 1)

            if len(buttons) > 1:
                del_btn = QPushButton(self.t("remove_button"))
                del_btn.setObjectName("dangerBtn")
                del_btn.clicked.connect(lambda _c, i=idx: self._remove_shortcut_button(i))
                row2.addWidget(del_btn)

            card.card_layout.addLayout(row2)
            lay.addWidget(card)

        lay.addStretch()
        return page

    def _update_button(self, idx: int, field: str, value: str) -> None:
        btns = self.cfg.data["buttons"]
        if 0 <= idx < len(btns):
            btns[idx][field] = value
            self.cfg.save()

    def _add_shortcut_button(self) -> None:
        btns = self.cfg.data["buttons"]
        if len(btns) >= 6:
            return
        btns.append({
            "id": f"btn_{len(btns) + 1}",
            "label": "Terminal",
            "icon": "terminal",
            "action": "terminal",
            "command": "",
            "accent": "",
        })
        self.cfg.save()
        QTimer.singleShot(0, self._build_ui)

    def _remove_shortcut_button(self, idx: int) -> None:
        btns = self.cfg.data["buttons"]
        if len(btns) <= 1:
            return
        btns.pop(idx)
        self.cfg.save()
        QTimer.singleShot(0, self._build_ui)

    # ---------------- TAB 5: SLIDERS ----------------
    def _build_sliders_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(14)

        title = QLabel(self.t("tab_sliders"))
        title.setObjectName("pageTitle")
        lay.addWidget(title)

        s = self.cfg.data["sliders"]
        card = SettingsCard(self.t("sliders_title"))

        mode_opts = [
            ("absolute", self.t("slider_mode_absolute")),
            ("relative", self.t("slider_mode_relative")),
        ]
        card.card_layout.addLayout(
            self._make_combo_row(
                self.t("slider_mode"), "", mode_opts, str(s.get("slider_mode", "absolute")),
                lambda v: self.cfg.set("sliders", "slider_mode", v),
            )
        )

        vol_caps = [("100", "100%"), ("120", "120%"), ("150", "150%")]
        card.card_layout.addLayout(
            self._make_combo_row(
                self.t("volume_max"), "", vol_caps, str(s.get("volume_max", 100)),
                lambda v: self.cfg.set("sliders", "volume_max", int(v)),
            )
        )

        for skey, lkey, mn, mx, suf in (
            ("volume_sensitivity", "volume_sensitivity", 50, 200, "%"),
            ("brightness_min", "brightness_min", 1, 25, "%"),
            ("brightness_sensitivity", "brightness_sensitivity", 50, 200, "%"),
            ("scrub_step_seconds", "scrub_step", 1, 30, " s"),
            ("scrub_sensitivity", "scrub_sensitivity", 50, 200, "%"),
            ("smoothing", "smoothing", 0, 80, "%"),
        ):
            sl = LabeledSlider(self.t(lkey), mn, mx, int(s.get(skey, mn)), suf)
            sl.valueChanged.connect(lambda v, k=skey: self.cfg.set("sliders", k, v))
            card.card_layout.addWidget(sl)

        scrub_opts = [
            ("auto", self.t("scrub_auto")),
            ("mpris", self.t("scrub_mpris")),
            ("keys", self.t("scrub_keys")),
        ]
        card.card_layout.addLayout(
            self._make_combo_row(
                self.t("scrub_method"), "", scrub_opts, str(s.get("scrub_method", "auto")),
                lambda v: self.cfg.set("sliders", "scrub_method", v),
            )
        )

        lay.addWidget(card)
        lay.addStretch()
        return page

    # ---------------- TAB 6: SUPPORT & DIAGNOSTICS ----------------
    def _build_support_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel(self.t("tab_support"))
        title.setObjectName("pageTitle")
        ref_btn = QPushButton(self.t("diag_refresh"))
        ref_btn.setObjectName("secondaryBtn")
        ref_btn.clicked.connect(lambda: (self._on_rescan_devices(), QTimer.singleShot(250, self.refresh_diagnostics)))
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(ref_btn)
        lay.addLayout(hdr)

        diag_card = SettingsCard(self.t("diag_title"))
        diag_data = self._get_diagnostics()
        for key, lkey in (
            ("session", "diag_session"),
            ("input", "diag_input"),
            ("touchpad", "diag_touchpad"),
            ("keyboard", "diag_keyboard"),
            ("audio", "diag_audio"),
            ("brightness", "diag_brightness"),
            ("media", "diag_media"),
        ):
            row = QHBoxLayout()
            k_lbl = QLabel(self.t(lkey))
            k_lbl.setObjectName("fieldLabel")
            v_lbl = QLabel(diag_data.get(key, "—"))
            v_lbl.setObjectName("valueBadge")
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._diag_labels[key] = v_lbl
            row.addWidget(k_lbl)
            row.addStretch()
            row.addWidget(v_lbl)
            diag_card.card_layout.addLayout(row)
        lay.addWidget(diag_card)

        # Permission helper card
        perm_card = SettingsCard(self.t("diag_perm_title"))
        pdesc = QLabel(self.t("diag_perm_desc"))
        pdesc.setObjectName("subLabel")
        pdesc.setWordWrap(True)
        perm_card.card_layout.addWidget(pdesc)

        fix_btn = QPushButton("🔓 " + self.t("perm_enable_btn"))
        fix_btn.setObjectName("primaryBtn")
        fix_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        fix_btn.clicked.connect(self._handle_fix_permissions)
        perm_card.card_layout.addWidget(fix_btn)

        user = getpass.getuser()
        cmd_str = f"sudo usermod -aG input,video {user} && sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=input --action=change"
        cmd_row = QHBoxLayout()
        cmd_box = QLineEdit(cmd_str)
        cmd_box.setReadOnly(True)
        copy_btn = QPushButton(self.t("diag_copy_cmd"))
        copy_btn.setObjectName("secondaryBtn")
        copy_btn.clicked.connect(lambda: self._copy_text(cmd_str, copy_btn))
        cmd_row.addWidget(cmd_box, 1)
        cmd_row.addWidget(copy_btn)
        perm_card.card_layout.addLayout(cmd_row)
        lay.addWidget(perm_card)

        # Backup / Export / Import / Reset card
        bak_card = SettingsCard(self.t("diag_backup_title"))
        brow = QHBoxLayout()
        exp_btn = QPushButton(self.t("export_settings"))
        exp_btn.setObjectName("secondaryBtn")
        exp_btn.clicked.connect(self._export_settings)

        imp_btn = QPushButton(self.t("import_settings"))
        imp_btn.setObjectName("secondaryBtn")
        imp_btn.clicked.connect(self._import_settings)

        rst_btn = QPushButton(self.t("reset_all"))
        rst_btn.setObjectName("dangerBtn")
        rst_btn.clicked.connect(self._reset_all_settings)

        brow.addWidget(exp_btn)
        brow.addWidget(imp_btn)
        brow.addStretch()
        brow.addWidget(rst_btn)
        bak_card.card_layout.addLayout(brow)
        lay.addWidget(bak_card)

        lay.addStretch()
        return page

    def refresh_diagnostics(self) -> None:
        data = self._get_diagnostics()
        for k, lbl in self._diag_labels.items():
            lbl.setText(data.get(k, "—"))
        self._update_permission_banners(data)

    def _update_permission_banners(self, data: dict[str, str] | None = None) -> None:
        info = data if data is not None else self._get_diagnostics()
        needs_perm = "Permission needed" in info.get("input", "") or "Permission needed" in info.get("touchpad", "")
        has_tp = info.get("touchpad", "") not in ("", "None detected", "Permission needed")
        if hasattr(self, "_perm_banner"):
            self._perm_banner.setVisible(needs_perm)
        if hasattr(self, "_status_pill"):
            if has_tp:
                self._status_pill.setText(self.t("perm_ready_pill"))
                self._status_pill.setStyleSheet(
                    "background-color: rgba(16, 185, 129, 0.16); color: #34D399; "
                    "border: 1px solid rgba(16, 185, 129, 0.35); border-radius: 8px; "
                    "padding: 6px 8px; font-size: 11.5px; font-weight: 700;"
                )
            else:
                self._status_pill.setText(self.t("perm_needed_pill"))
                self._status_pill.setStyleSheet(
                    "background-color: rgba(245, 158, 11, 0.16); color: #FBBF24; "
                    "border: 1px solid rgba(245, 158, 11, 0.35); border-radius: 8px; "
                    "padding: 6px 8px; font-size: 11.5px; font-weight: 700;"
                )

    def _handle_fix_permissions(self) -> None:
        if not self._on_fix_permissions:
            return
        ok, msg = self._on_fix_permissions()
        if ok:
            self._on_rescan_devices()
            QTimer.singleShot(300, self.refresh_diagnostics)
            QMessageBox.information(self, __app_name__, self.t("perm_success"))
        else:
            QMessageBox.warning(self, __app_name__, msg)

    def _copy_text(self, text: str, btn: QPushButton) -> None:
        cb = QApplication.clipboard()
        if cb:
            cb.setText(text)
        btn.setText(self.t("diag_copied"))
        QTimer.singleShot(1600, lambda: btn.setText(self.t("diag_copy_cmd")))

    def _export_settings(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, self.t("export_settings"), str(Path.home() / "touchdeck-config.json"), "JSON (*.json)"
        )
        if path:
            self.cfg.export_json(Path(path))

    def _import_settings(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, self.t("import_settings"), str(Path.home()), "JSON (*.json)"
        )
        if path:
            try:
                self.cfg.import_json(Path(path))
                QTimer.singleShot(0, self._build_ui)
            except Exception as exc:
                QMessageBox.warning(self, "Error", str(exc))

    def _reset_all_settings(self) -> None:
        ans = QMessageBox.question(
            self,
            self.t("reset_confirm_title"),
            self.t("reset_confirm_text"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.cfg.reset_all()
            QTimer.singleShot(0, self._build_ui)
