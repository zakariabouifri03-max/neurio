"""Vector icons drawn with QPainter, so they stay crisp at any size and need no image files."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF)

# Icons are described on a 24 x 24 grid.
#   ("rect", x, y, w, h, radius)  rounded rectangle, stroked
#   ("line", x1, y1, x2, y2)
#   ("circle", cx, cy, r)
#   ("arc", x, y, w, h, start_deg, span_deg)
#   ("poly", [(x, y), ...])          open polyline
#   ("fill", [(x, y), ...])          filled closed polygon
#   ("dot", cx, cy, r)               filled circle
_ICONS: dict[str, list[tuple]] = {
    "dashboard": [("rect", 3, 3, 8, 8, 2), ("rect", 13, 3, 8, 5, 2), ("rect", 13, 10, 8, 11, 2),
                  ("rect", 3, 13, 8, 8, 2)],
    "add": [("circle", 12, 12, 9), ("line", 12, 7.5, 12, 16.5), ("line", 7.5, 12, 16.5, 12)],
    "download": [("line", 12, 3.5, 12, 15), ("poly", [(7.5, 10.5), (12, 15), (16.5, 10.5)]),
                 ("poly", [(4, 16), (4, 20), (20, 20), (20, 16)])],
    "active": [("arc", 3.5, 3.5, 17, 17, 30, 230), ("poly", [(20.5, 3.5), (20.5, 8.5), (15.5, 8.5)]),
               ("arc", 3.5, 3.5, 17, 17, 210, 0)],
    "completed": [("circle", 12, 12, 9), ("poly", [(7.5, 12.5), (10.5, 15.5), (16.5, 9)])],
    "history": [("circle", 12, 12, 9), ("poly", [(12, 7), (12, 12.5), (15.5, 14.5)])],
    "settings": [("circle", 12, 12, 3.2), ("circle", 12, 12, 7.5),
                 ("line", 12, 2.5, 12, 5), ("line", 12, 19, 12, 21.5),
                 ("line", 2.5, 12, 5, 12), ("line", 19, 12, 21.5, 12),
                 ("line", 5.1, 5.1, 6.9, 6.9), ("line", 17.1, 17.1, 18.9, 18.9),
                 ("line", 5.1, 18.9, 6.9, 17.1), ("line", 17.1, 6.9, 18.9, 5.1)],
    "pause": [("fill", [(7, 5), (10.5, 5), (10.5, 19), (7, 19)]),
              ("fill", [(13.5, 5), (17, 5), (17, 19), (13.5, 19)])],
    "play": [("fill", [(8, 5), (19, 12), (8, 19)])],
    "cancel": [("line", 6, 6, 18, 18), ("line", 18, 6, 6, 18)],
    "folder": [("poly", [(3, 7), (3, 18.5), (21, 18.5), (21, 9.5), (12, 9.5), (10, 6.5), (3, 6.5), (3, 7)])],
    "file": [("poly", [(6, 3), (14, 3), (19, 8), (19, 21), (6, 21), (6, 3)]),
             ("poly", [(14, 3), (14, 8), (19, 8)])],
    "trash": [("line", 4, 6.5, 20, 6.5), ("poly", [(6.5, 6.5), (7.5, 21), (16.5, 21), (17.5, 6.5)]),
              ("line", 9.5, 3.5, 14.5, 3.5), ("line", 10, 10, 10, 17), ("line", 14, 10, 14, 17)],
    "retry": [("arc", 4, 4, 16, 16, 60, 270), ("poly", [(20, 4), (20, 9.5), (14.5, 9.5)])],
    "search": [("circle", 10.5, 10.5, 6.5), ("line", 15.5, 15.5, 20.5, 20.5)],
    "clear": [("line", 4, 7, 20, 7), ("line", 9, 12, 15, 12), ("line", 6.5, 17, 17.5, 17)],
    "link": [("rect", 2.5, 8.5, 11, 7, 3.5), ("rect", 10.5, 8.5, 11, 7, 3.5)],
    "cpu": [("rect", 6, 6, 12, 12, 2), ("rect", 9.5, 9.5, 5, 5, 1), ("line", 9, 2.5, 9, 6),
            ("line", 15, 2.5, 15, 6), ("line", 9, 18, 9, 21.5), ("line", 15, 18, 15, 21.5),
            ("line", 2.5, 9, 6, 9), ("line", 2.5, 15, 6, 15), ("line", 18, 9, 21.5, 9),
            ("line", 18, 15, 21.5, 15)],
    "ram": [("rect", 2.5, 7, 19, 10, 2), ("line", 6, 17, 6, 20), ("line", 10, 17, 10, 20),
            ("line", 14, 17, 14, 20), ("line", 18, 17, 18, 20), ("line", 6, 10.5, 6, 13.5),
            ("line", 10, 10.5, 10, 13.5), ("line", 14, 10.5, 14, 13.5)],
    "network": [("arc", 2, 6, 20, 20, 45, 90), ("arc", 6, 10, 12, 12, 45, 90), ("dot", 12, 17, 2)],
    "speed": [("arc", 3, 4, 18, 18, 200, 140), ("line", 12, 13, 17, 8.5), ("dot", 12, 13, 1.8)],
    "total": [("poly", [(12, 3), (21, 8), (12, 13), (3, 8), (12, 3)]),
              ("poly", [(3, 12.5), (12, 17.5), (21, 12.5)]), ("poly", [(3, 17), (12, 22), (21, 17)])],
    "stack": [("rect", 3, 4, 18, 4, 1.5), ("rect", 3, 10, 18, 4, 1.5), ("rect", 3, 16, 18, 4, 1.5)],
    "priority": [("line", 6, 19, 6, 14), ("line", 12, 19, 12, 9), ("line", 18, 19, 18, 4)],
    "clipboard": [("rect", 5, 4.5, 14, 17, 2), ("rect", 9, 2.5, 6, 4, 1), ("line", 8.5, 11, 15.5, 11),
                  ("line", 8.5, 15, 15.5, 15)],
    "globe": [("circle", 12, 12, 9), ("arc", 7.5, 3, 9, 18, 0, 360), ("line", 3, 12, 21, 12)],
    "open": [("rect", 3, 5, 13, 16, 2), ("poly", [(11, 13), (21, 3)]), ("poly", [(14, 3), (21, 3), (21, 10)])],
    "shield": [("poly", [(12, 2.5), (20, 5.5), (19, 13), (12, 21.5), (5, 13), (4, 5.5), (12, 2.5)])],
    "check": [("poly", [(5, 12.5), (10, 17.5), (19, 7)])],
    "warning": [("poly", [(12, 3.5), (21.5, 20), (2.5, 20), (12, 3.5)]), ("line", 12, 10, 12, 14),
                ("dot", 12, 17, 1.2)],
    "arrow_right": [("line", 4, 12, 19, 12), ("poly", [(13, 6), (19, 12), (13, 18)])],
}


def _path_from_op(op: tuple, scale: float) -> QPainterPath | None:
    kind = op[0]
    path = QPainterPath()
    s = scale
    if kind == "rect":
        _, x, y, w, h, r = op
        path.addRoundedRect(QRectF(x * s, y * s, w * s, h * s), r * s, r * s)
    elif kind == "line":
        _, x1, y1, x2, y2 = op
        path.moveTo(x1 * s, y1 * s)
        path.lineTo(x2 * s, y2 * s)
    elif kind == "circle":
        _, cx, cy, r = op
        path.addEllipse(QPointF(cx * s, cy * s), r * s, r * s)
    elif kind == "arc":
        _, x, y, w, h, start, span = op
        path.arcMoveTo(QRectF(x * s, y * s, w * s, h * s), -start)
        path.arcTo(QRectF(x * s, y * s, w * s, h * s), -start, -span)
    elif kind in ("poly", "fill"):
        pts = op[1]
        path.moveTo(pts[0][0] * s, pts[0][1] * s)
        for x, y in pts[1:]:
            path.lineTo(x * s, y * s)
    elif kind == "dot":
        _, cx, cy, r = op
        path.addEllipse(QPointF(cx * s, cy * s), r * s, r * s)
    else:
        return None
    return path


@lru_cache(maxsize=256)
def _pixmap(name: str, color: str, size: int) -> QPixmap:
    pix = QPixmap(QSize(size, size))
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    scale = size / 24.0
    pen = QPen(QColor(color), max(1.4, 2.0 * scale), Qt.SolidLine,
               Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    for op in _ICONS.get(name, []):
        path = _path_from_op(op, scale)
        if path is None:
            continue
        if op[0] in ("fill", "dot"):
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawPath(path)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
        else:
            painter.drawPath(path)
    painter.end()
    return pix


def icon(name: str, color: str = "#E8EBF3", size: int = 20) -> QIcon:
    result = QIcon()
    result.addPixmap(_pixmap(name, color, size))
    return result


def logo_pixmap(size: int = 36) -> QPixmap:
    """Brand mark: gradient tile with a download arrow."""
    pix = QPixmap(QSize(size, size))
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0, QColor("#5B8CFF"))
    gradient.setColorAt(1, QColor("#8B5CF6"))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(gradient))
    painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.3, size * 0.3)
    s = size / 24.0
    pen = QPen(QColor("#FFFFFF"), 2.2 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawLine(QPointF(12 * s, 5 * s), QPointF(12 * s, 14.5 * s))
    painter.drawPolyline(QPolygonF([QPointF(7.5 * s, 10.5 * s), QPointF(12 * s, 15 * s), QPointF(16.5 * s, 10.5 * s)]))
    painter.drawLine(QPointF(5.5 * s, 19 * s), QPointF(18.5 * s, 19 * s))
    painter.end()
    return pix
