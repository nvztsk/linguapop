"""Harici dosya gerektirmeyen vektörel uygulama ve sistem tepsisi ikonu oluşturucu."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)


def create_app_icon(size: int = 64) -> QIcon:
    """Windows sistem tepsisi ve pencere başlığı için net vektörel LinguaPop ikonu çizer."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    margin = size * 0.06
    rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    radius = size * 0.24

    grad = QLinearGradient(0, 0, size, size)
    grad.addColorStop(0.0, QColor("#6366F1"))
    grad.addColorStop(1.0, QColor("#0EA5E9"))

    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    painter.fillPath(path, grad)

    # İnce parlak kenar çizgisi
    painter.setPen(QPen(QColor(255, 255, 255, 55), max(1.0, size * 0.03)))
    painter.drawPath(path)

    # Ortada net "L" harfi + küçük kıvılcım noktası
    font = QFont("Segoe UI", int(size * 0.48), QFont.Weight.Bold)
    painter.setFont(font)
    painter.setPen(QColor("#FFFFFF"))
    painter.drawText(rect.adjusted(-size * 0.04, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, "L")

    # Sağ üstte küçük altın vurgu noktası (anlık pop-up simgesi)
    dot_r = size * 0.11
    painter.setBrush(QColor("#FBBF24"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(size * 0.72, size * 0.28), dot_r, dot_r)

    painter.end()
    return QIcon(pixmap)
