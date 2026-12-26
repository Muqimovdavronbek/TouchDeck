"""Reusable modern PyQt6 widgets (ToggleSwitch, ColorPickerButton, LabeledSlider, Card)."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)


class ToggleSwitch(QCheckBox):
    """Sleek pill toggle switch with smooth crisp rendering."""

    def __init__(self, checked: bool = False, accent: str = "#7C3AED", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._accent = accent
        self.setChecked(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, pos: object) -> bool:
        return self.contentsRect().contains(pos)  # type: ignore[arg-type]

    def paintEvent(self, event: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        bg = QColor(self._accent) if self.isChecked() else QColor("#3A364B")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

        knob_d = rect.height() - 6
        kx = rect.right() - knob_d - 3 if self.isChecked() else rect.left() + 3
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(kx, rect.top() + 3, knob_d, knob_d))
        p.end()


class ColorPickerButton(QPushButton):
    """Button displaying a live color swatch + hex value; opens QColorDialog on click."""

    colorChanged = pyqtSignal(str)

    def __init__(self, hex_color: str = "#FFFFFF", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hex = hex_color.upper()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(32)
        self.setMinimumWidth(112)
        self._refresh_style()
        self.clicked.connect(self._pick)

    @property
    def hex_color(self) -> str:
        return self._hex

    def set_hex(self, hex_color: str) -> None:
        self._hex = hex_color.upper() if hex_color else ""
        self._refresh_style()

    def _refresh_style(self) -> None:
        c = QColor(self._hex) if self._hex else QColor("#2D293E")
        if not c.isValid():
            c = QColor("#2D293E")
        lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
        fg = "#0F172A" if lum > 155 else "#FFFFFF"
        label = self._hex if self._hex else "Auto"
        self.setText(label)
        self.setStyleSheet(
            f"QPushButton {{ background-color: {c.name()}; color: {fg}; "
            f"border: 1px solid rgba(255,255,255,0.22); border-radius: 8px; "
            f"font-family: monospace; font-weight: 600; font-size: 11px; padding: 0 8px; }}"
            f"QPushButton:hover {{ border: 1px solid #FFFFFF; }}"
        )

    def _pick(self) -> None:
        initial = QColor(self._hex) if self._hex else QColor("#7C3AED")
        chosen = QColorDialog.getColor(initial, self, "Select Color")
        if chosen.isValid():
            self._hex = chosen.name().upper()
            self._refresh_style()
            self.colorChanged.emit(self._hex)


class LabeledSlider(QWidget):
    """Horizontal slider with label and formatted numeric readout."""

    valueChanged = pyqtSignal(int)

    def __init__(
        self,
        title: str,
        minimum: int,
        maximum: int,
        value: int,
        suffix: str = "%",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._suffix = suffix
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(4)

        top = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("fieldLabel")
        self.val_lbl = QLabel(f"{value}{suffix}")
        self.val_lbl.setObjectName("valueBadge")
        top.addWidget(self.title_lbl)
        top.addStretch()
        top.addWidget(self.val_lbl)
        lay.addLayout(top)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.valueChanged.connect(self._on_change)
        lay.addWidget(self.slider)

    def _on_change(self, v: int) -> None:
        self.val_lbl.setText(f"{v}{self._suffix}")
        self.valueChanged.emit(v)

    def set_value_silent(self, v: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(v)
        self.val_lbl.setText(f"{v}{self._suffix}")
        self.slider.blockSignals(False)


class SettingsCard(QFrame):
    """Rounded dark card container for grouping settings rows."""

    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("settingsCard")
        self.card_layout = QVBoxLayout(self)
        self.card_layout.setContentsMargins(16, 14, 16, 14)
        self.card_layout.setSpacing(10)
        if title:
            lbl = QLabel(title)
            lbl.setObjectName("cardTitle")
            self.card_layout.addWidget(lbl)


class PresetSwatchButton(QPushButton):
    """Clickable visual preset swatch showing panel + brightness + volume colors."""

    def __init__(
        self,
        preset_key: str,
        title: str,
        preset_data: dict[str, object],
        selected: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.preset_key = preset_key
        self._title = title
        self._data = preset_data
        self._selected = selected
        self.setFixedSize(128, 66)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_selected(self, sel: bool) -> None:
        self._selected = sel
        self.update()

    def paintEvent(self, event: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(2, 2, self.width() - 4, self.height() - 4)
        bg = QColor(str(self._data.get("panel_bg", "#15121F")))
        bdr = QColor("#8B5CF6") if self._selected else QColor(255, 255, 255, 38)
        p.setPen(QPen(bdr, 2.2 if self._selected else 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 11, 11)

        # Mini brightness + volume + scrub color pills
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(str(self._data.get("brightness_top", "#FF8C32"))))
        p.drawRoundedRect(QRectF(12, 12, 12, 26), 5, 5)
        p.setBrush(QColor(str(self._data.get("volume_top", "#4A6BFF"))))
        p.drawRoundedRect(QRectF(self.width() - 24, 12, 12, 26), 5, 5)
        p.setBrush(QColor(str(self._data.get("scrub_fill", "#38D9FF"))))
        p.drawRoundedRect(QRectF(32, 30, self.width() - 64, 7), 3.5, 3.5)
        p.setBrush(QColor(str(self._data.get("button_hover", "#3D7CFF"))))
        p.drawRoundedRect(QRectF(32, 14, self.width() - 64, 10), 4, 4)

        p.setPen(QColor(str(self._data.get("text_primary", "#FFFFFF"))))
        f = p.font()
        f.setPointSize(8)
        f.setBold(self._selected)
        p.setFont(f)
        p.drawText(QRectF(6, 42, self.width() - 12, 18), Qt.AlignmentFlag.AlignCenter, self._title)
        p.end()
