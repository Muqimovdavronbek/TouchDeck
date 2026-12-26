"""Crisp HiDPI vector icon painter for TouchDeck HUD and Settings."""

from __future__ import annotations

import math
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen

ICON_KEYS: list[str] = [
    "editor",
    "screenshot",
    "desktop",
    "play_pause",
    "mute",
    "volume",
    "sun",
    "next",
    "prev",
    "terminal",
    "browser",
    "folder",
    "lock",
    "bolt",
    "keyboard",
]


def draw_vector_icon(
    painter: QPainter,
    icon_name: str,
    rect: QRectF,
    color: QColor,
    stroke_width: float = 1.8,
) -> None:
    """Draw a clean, scalable vector icon centered inside rect."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    cx = rect.center().x()
    cy = rect.center().y()
    s = min(rect.width(), rect.height()) * 0.5
    pen = QPen(color, max(1.2, stroke_width * (s / 10.0)))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if icon_name == "sun":
        r_inner = s * 0.42
        painter.setBrush(color)
        painter.drawEllipse(QPointF(cx, cy), r_inner, r_inner)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(8):
            ang = i * (math.pi / 4.0)
            p1 = QPointF(cx + math.cos(ang) * s * 0.65, cy + math.sin(ang) * s * 0.65)
            p2 = QPointF(cx + math.cos(ang) * s * 0.92, cy + math.sin(ang) * s * 0.92)
            painter.drawLine(p1, p2)

    elif icon_name in ("volume", "mute"):
        # Speaker body
        path = QPainterPath()
        path.moveTo(cx - s * 0.78, cy - s * 0.28)
        path.lineTo(cx - s * 0.35, cy - s * 0.28)
        path.lineTo(cx + s * 0.05, cy - s * 0.68)
        path.lineTo(cx + s * 0.05, cy + s * 0.68)
        path.lineTo(cx - s * 0.35, cy + s * 0.28)
        path.lineTo(cx - s * 0.78, cy + s * 0.28)
        path.closeSubpath()
        painter.setBrush(color)
        painter.drawPath(path)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if icon_name == "volume":
            r1 = QRectF(cx - s * 0.15, cy - s * 0.42, s * 0.68, s * 0.84)
            r2 = QRectF(cx - s * 0.22, cy - s * 0.70, s * 1.08, s * 1.40)
            painter.drawArc(r1, -50 * 16, 100 * 16)
            painter.drawArc(r2, -50 * 16, 100 * 16)
        else:
            painter.drawLine(QPointF(cx + s * 0.28, cy - s * 0.32), QPointF(cx + s * 0.82, cy + s * 0.32))
            painter.drawLine(QPointF(cx + s * 0.82, cy - s * 0.32), QPointF(cx + s * 0.28, cy + s * 0.32))

    elif icon_name == "rewind":
        painter.setBrush(color)
        for offset in (-s * 0.42, s * 0.18):
            p = QPainterPath()
            p.moveTo(cx + offset - s * 0.32, cy)
            p.lineTo(cx + offset + s * 0.28, cy - s * 0.45)
            p.lineTo(cx + offset + s * 0.28, cy + s * 0.45)
            p.closeSubpath()
            painter.drawPath(p)

    elif icon_name == "forward":
        painter.setBrush(color)
        for offset in (-s * 0.18, s * 0.42):
            p = QPainterPath()
            p.moveTo(cx + offset + s * 0.32, cy)
            p.lineTo(cx + offset - s * 0.28, cy - s * 0.45)
            p.lineTo(cx + offset - s * 0.28, cy + s * 0.45)
            p.closeSubpath()
            painter.drawPath(p)

    elif icon_name == "editor":
        doc = QRectF(cx - s * 0.65, cy - s * 0.78, s * 1.30, s * 1.56)
        painter.drawRoundedRect(doc, s * 0.2, s * 0.2)
        for dy in (-0.32, 0.0, 0.32):
            painter.drawLine(
                QPointF(cx - s * 0.36, cy + s * dy),
                QPointF(cx + s * (0.36 if dy != 0.32 else 0.12), cy + s * dy),
            )

    elif icon_name == "screenshot":
        # Viewfinder corners + center dot
        L = s * 0.72
        arm = s * 0.34
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            px, py = cx + sx * L, cy + sy * L
            painter.drawLine(QPointF(px, py), QPointF(px - sx * arm, py))
            painter.drawLine(QPointF(px, py), QPointF(px, py - sy * arm))
        painter.drawEllipse(QPointF(cx, cy), s * 0.26, s * 0.26)

    elif icon_name == "desktop":
        mon = QRectF(cx - s * 0.80, cy - s * 0.64, s * 1.60, s * 1.02)
        painter.drawRoundedRect(mon, s * 0.16, s * 0.16)
        painter.drawLine(QPointF(cx, cy + s * 0.38), QPointF(cx, cy + s * 0.74))
        painter.drawLine(QPointF(cx - s * 0.44, cy + s * 0.74), QPointF(cx + s * 0.44, cy + s * 0.74))

    elif icon_name == "play_pause":
        painter.setBrush(color)
        tri = QPainterPath()
        tri.moveTo(cx - s * 0.72, cy - s * 0.52)
        tri.lineTo(cx - s * 0.02, cy)
        tri.lineTo(cx - s * 0.72, cy + s * 0.52)
        tri.closeSubpath()
        painter.drawPath(tri)
        painter.drawRoundedRect(QRectF(cx + s * 0.16, cy - s * 0.52, s * 0.22, s * 1.04), s * 0.08, s * 0.08)
        painter.drawRoundedRect(QRectF(cx + s * 0.52, cy - s * 0.52, s * 0.22, s * 1.04), s * 0.08, s * 0.08)

    elif icon_name == "next":
        painter.setBrush(color)
        tri = QPainterPath()
        tri.moveTo(cx - s * 0.62, cy - s * 0.50)
        tri.lineTo(cx + s * 0.22, cy)
        tri.lineTo(cx - s * 0.62, cy + s * 0.50)
        tri.closeSubpath()
        painter.drawPath(tri)
        painter.drawRoundedRect(QRectF(cx + s * 0.36, cy - s * 0.50, s * 0.24, s * 1.0), s * 0.08, s * 0.08)

    elif icon_name == "prev":
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(cx - s * 0.60, cy - s * 0.50, s * 0.24, s * 1.0), s * 0.08, s * 0.08)
        tri = QPainterPath()
        tri.moveTo(cx + s * 0.62, cy - s * 0.50)
        tri.lineTo(cx - s * 0.22, cy)
        tri.lineTo(cx + s * 0.62, cy + s * 0.50)
        tri.closeSubpath()
        painter.drawPath(tri)

    elif icon_name == "terminal":
        box = QRectF(cx - s * 0.80, cy - s * 0.65, s * 1.60, s * 1.30)
        painter.drawRoundedRect(box, s * 0.18, s * 0.18)
        painter.drawLine(QPointF(cx - s * 0.45, cy - s * 0.22), QPointF(cx - s * 0.15, cy + s * 0.02))
        painter.drawLine(QPointF(cx - s * 0.15, cy + s * 0.02), QPointF(cx - s * 0.45, cy + s * 0.26))
        painter.drawLine(QPointF(cx + s * 0.05, cy + s * 0.28), QPointF(cx + s * 0.48, cy + s * 0.28))

    elif icon_name == "browser":
        painter.drawEllipse(QPointF(cx, cy), s * 0.76, s * 0.76)
        painter.drawEllipse(QPointF(cx, cy), s * 0.36, s * 0.76)
        painter.drawLine(QPointF(cx - s * 0.74, cy), QPointF(cx + s * 0.74, cy))

    elif icon_name == "folder":
        p = QPainterPath()
        p.moveTo(cx - s * 0.76, cy - s * 0.55)
        p.lineTo(cx - s * 0.16, cy - s * 0.55)
        p.lineTo(cx + s * 0.04, cy - s * 0.32)
        p.lineTo(cx + s * 0.76, cy - s * 0.32)
        p.lineTo(cx + s * 0.76, cy + s * 0.60)
        p.lineTo(cx - s * 0.76, cy + s * 0.60)
        p.closeSubpath()
        painter.drawPath(p)

    elif icon_name == "lock":
        body = QRectF(cx - s * 0.58, cy - s * 0.06, s * 1.16, s * 0.82)
        painter.drawRoundedRect(body, s * 0.18, s * 0.18)
        arch = QRectF(cx - s * 0.36, cy - s * 0.74, s * 0.72, s * 0.90)
        painter.drawArc(arch, 0, 180 * 16)

    elif icon_name == "keyboard":
        box = QRectF(cx - s * 0.82, cy - s * 0.52, s * 1.64, s * 1.04)
        painter.drawRoundedRect(box, s * 0.18, s * 0.18)
        for row in (-0.18, 0.18):
            for col in (-0.48, -0.16, 0.16, 0.48):
                painter.drawPoint(QPointF(cx + s * col, cy + s * row))

    else:  # bolt / default
        p = QPainterPath()
        p.moveTo(cx + s * 0.12, cy - s * 0.78)
        p.lineTo(cx - s * 0.46, cy + s * 0.08)
        p.lineTo(cx + s * 0.04, cy + s * 0.08)
        p.lineTo(cx - s * 0.14, cy + s * 0.78)
        p.lineTo(cx + s * 0.48, cy - s * 0.08)
        p.lineTo(cx - s * 0.02, cy - s * 0.08)
        p.closeSubpath()
        painter.setBrush(color)
        painter.drawPath(p)

    painter.restore()
