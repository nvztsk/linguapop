"""Harici dosya gerektirmeyen özel çizilmiş vektör ikonlar ve canlı ses dalgası bileşeni."""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QPushButton, QWidget


def create_app_icon(size: int = 64) -> QIcon:
    """Sıcak kömür zemin üzerinde karakteristik kehribar 'L' + mini ses çubukları ikonu çizer."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    m = size * 0.06
    rect = QRectF(m, m, size - 2 * m, size - 2 * m)
    radius = size * 0.24

    bg = QPainterPath()
    bg.addRoundedRect(rect, radius, radius)
    p.fillPath(bg, QColor("#1D1B18"))
    p.setPen(QPen(QColor("#E5A93C"), max(1.5, size * 0.045)))
    p.drawPath(bg)

    # Sol kenarda ince sıcak omurga şeridi
    spine = QPainterPath()
    spine.addRoundedRect(
        QRectF(m + size * 0.07, m + size * 0.14, size * 0.11, size * 0.60),
        size * 0.05,
        size * 0.05,
    )
    p.fillPath(spine, QColor("#E5A93C"))

    # Sağda neşeli "L" harfi
    font = QFont("Trebuchet MS", int(size * 0.44), QFont.Weight.Bold)
    p.setFont(font)
    p.setPen(QColor("#F7F3EA"))
    p.drawText(
        rect.adjusted(size * 0.18, -size * 0.02, 0, 0),
        Qt.AlignmentFlag.AlignCenter,
        "L",
    )

    p.end()
    return QIcon(pixmap)


def create_glyph_icon(
    name: str,
    color: str = "#A8A095",
    size: int = 18,
    filled: bool = False,
) -> QIcon:
    """Emoji kullanmadan 1.7px kalınlıkta keskin tek-renk vektör UI ikonları çizer."""
    dpr = 2
    px = size * dpr
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(dpr, dpr)

    c = QColor(color)
    pen = QPen(c, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(c if filled else Qt.BrushStyle.NoBrush)

    s = float(size)
    u = s / 24.0

    if name == "bookmark":
        path = QPainterPath()
        path.moveTo(6 * u, 4 * u)
        path.lineTo(18 * u, 4 * u)
        path.lineTo(18 * u, 20 * u)
        path.lineTo(12 * u, 15.8 * u)
        path.lineTo(6 * u, 20 * u)
        path.closeSubpath()
        p.drawPath(path)

    elif name == "pin":
        path = QPainterPath()
        path.moveTo(9 * u, 4 * u)
        path.lineTo(15 * u, 4 * u)
        path.lineTo(14.5 * u, 10 * u)
        path.lineTo(18 * u, 13.5 * u)
        path.lineTo(6 * u, 13.5 * u)
        path.lineTo(9.5 * u, 10 * u)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12 * u, 13.5 * u), QPointF(12 * u, 20.5 * u))

    elif name == "copy":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(9 * u, 9 * u, 11 * u, 11 * u), 2 * u, 2 * u)
        path = QPainterPath()
        path.moveTo(6 * u, 15 * u)
        path.lineTo(5 * u, 15 * u)
        path.quadTo(4 * u, 15 * u, 4 * u, 14 * u)
        path.lineTo(4 * u, 5 * u)
        path.quadTo(4 * u, 4 * u, 5 * u, 4 * u)
        path.lineTo(14 * u, 4 * u)
        path.quadTo(15 * u, 4 * u, 15 * u, 5 * u)
        path.lineTo(15 * u, 6 * u)
        p.drawPath(path)

    elif name == "check":
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(5 * u, 12.5 * u)
        path.lineTo(10 * u, 17.5 * u)
        path.lineTo(19 * u, 7 * u)
        p.drawPath(path)

    elif name == "search":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(10.5 * u, 10.5 * u), 6.2 * u, 6.2 * u)
        p.drawLine(QPointF(15.2 * u, 15.2 * u), QPointF(20 * u, 20 * u))

    elif name == "book":
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(4 * u, 5.5 * u)
        path.quadTo(8 * u, 4 * u, 12 * u, 6 * u)
        path.quadTo(16 * u, 4 * u, 20 * u, 5.5 * u)
        path.lineTo(20 * u, 18.5 * u)
        path.quadTo(16 * u, 17 * u, 12 * u, 19 * u)
        path.quadTo(8 * u, 17 * u, 4 * u, 18.5 * u)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12 * u, 6 * u), QPointF(12 * u, 19 * u))

    elif name == "settings":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(12 * u, 12 * u), 3.3 * u, 3.3 * u)
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            x1 = 12 * u + math.cos(rad) * 6.0 * u
            y1 = 12 * u + math.sin(rad) * 6.0 * u
            x2 = 12 * u + math.cos(rad) * 8.6 * u
            y2 = 12 * u + math.sin(rad) * 8.6 * u
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    elif name == "back":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(19 * u, 12 * u), QPointF(6 * u, 12 * u))
        path = QPainterPath()
        path.moveTo(11.5 * u, 6.5 * u)
        path.lineTo(6 * u, 12 * u)
        path.lineTo(11.5 * u, 17.5 * u)
        p.drawPath(path)

    elif name == "close":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(6.5 * u, 6.5 * u), QPointF(17.5 * u, 17.5 * u))
        p.drawLine(QPointF(17.5 * u, 6.5 * u), QPointF(6.5 * u, 17.5 * u))

    elif name == "speaker":
        path = QPainterPath()
        path.moveTo(4 * u, 9.5 * u)
        path.lineTo(8 * u, 9.5 * u)
        path.lineTo(13 * u, 5.5 * u)
        path.lineTo(13 * u, 18.5 * u)
        path.lineTo(8 * u, 14.5 * u)
        path.lineTo(4 * u, 14.5 * u)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(12.5 * u, 8.5 * u, 5.5 * u, 7 * u), -50 * 16, 100 * 16)
        p.drawArc(QRectF(14.5 * u, 6 * u, 6.5 * u, 12 * u), -50 * 16, 100 * 16)

    elif name == "spark":
        path = QPainterPath()
        path.moveTo(12 * u, 3.5 * u)
        path.quadTo(12.8 * u, 11.2 * u, 20.5 * u, 12 * u)
        path.quadTo(12.8 * u, 12.8 * u, 12 * u, 20.5 * u)
        path.quadTo(11.2 * u, 12.8 * u, 3.5 * u, 12 * u)
        path.quadTo(11.2 * u, 11.2 * u, 12 * u, 3.5 * u)
        path.closeSubpath()
        p.drawPath(path)

    p.end()
    pm.setDevicePixelRatio(dpr)
    return QIcon(pm)


class AudioWaveButton(QPushButton):
    """Sol omurganın tepesindeki 5 çubuklu canlı ses dalgası telaffuz butonu."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Telaffuzu dinle")
        self._bg_color = QColor("#E5A93C")
        self._hover_color = QColor("#F0BA54")
        self._bar_color = QColor("#181614")
        self._hovered = False
        self._playing = False
        self._phase = 0.0
        self._base_heights = [0.34, 0.68, 0.94, 0.62, 0.38]

        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tick)

    def set_colors(self, bg_hex: str, hover_hex: str, bar_hex: str) -> None:
        self._bg_color = QColor(bg_hex)
        self._hover_color = QColor(hover_hex)
        self._bar_color = QColor(bar_hex)
        self.update()

    def set_playing(self, playing: bool) -> None:
        self._playing = playing
        if playing:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._phase = 0.0
        self.update()

    def _tick(self) -> None:
        self._phase += 0.45
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        path = QPainterPath()
        path.addRoundedRect(rect, 11, 11)
        p.fillPath(path, self._hover_color if self._hovered else self._bg_color)

        # 5 adet yuvarlatılmış ses dalgası çubuğu
        bar_w = 2.6
        gap = 2.6
        total_w = 5 * bar_w + 4 * gap
        start_x = (self.width() - total_w) / 2.0
        max_h = 16.0
        cy = self.height() / 2.0

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._bar_color)

        for i, base in enumerate(self._base_heights):
            if self._playing:
                ratio = 0.30 + 0.68 * (0.5 + 0.5 * math.sin(self._phase + i * 1.15))
            else:
                ratio = base
            h = max(3.5, max_h * ratio)
            x = start_x + i * (bar_w + gap)
            p.drawRoundedRect(QRectF(x, cy - h / 2.0, bar_w, h), 1.3, 1.3)

        p.end()
