"""Reusable widgets: cards, animated progress bars, status badges and the speed graph."""
from __future__ import annotations

from collections import deque

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from hyperdownload.models import Status
from hyperdownload.ui.icons import icon
from hyperdownload.ui.theme import COLORS, STATUS_COLORS


class Card(QFrame):
    """Rounded surface. `hover=True` gives it a highlight on mouse-over."""

    def __init__(self, parent: QWidget | None = None, hover: bool = False):
        super().__init__(parent)
        self.setProperty("card", True)
        self.setProperty("hover", hover)
        self.setAttribute(Qt.WA_StyledBackground, True)


class ProgressBar(QWidget):
    """Gradient progress bar with a smooth easing animation between values."""

    def __init__(self, parent: QWidget | None = None, height: int = 10):
        super().__init__(parent)
        self._value = 0.0
        self._indeterminate = False
        self._phase = 0.0
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(420)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self._sweep = QVariantAnimation(self)
        self._sweep.setStartValue(0.0)
        self._sweep.setEndValue(1.0)
        self._sweep.setDuration(1400)
        self._sweep.setLoopCount(-1)
        self._sweep.valueChanged.connect(self._on_sweep)

    def _on_anim(self, value):
        self._value = float(value)
        self.update()

    def _on_sweep(self, value):
        self._phase = float(value)
        self.update()

    def set_value(self, fraction: float, animate: bool = True) -> None:
        fraction = max(0.0, min(1.0, fraction))
        if self._indeterminate:
            self.set_indeterminate(False)
        if not animate or abs(fraction - self._value) > 0.5:
            self._anim.stop()
            self._value = fraction
            self.update()
            return
        if abs(fraction - self._value) < 1e-4:
            return
        self._anim.stop()
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(fraction)
        self._anim.start()

    def set_indeterminate(self, on: bool) -> None:
        if on == self._indeterminate:
            return
        self._indeterminate = on
        if on:
            self._sweep.start()
        else:
            self._sweep.stop()
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        radius = rect.height() / 2
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#0E121C"))
        painter.drawRoundedRect(rect, radius, radius)
        if self._indeterminate:
            width = rect.width() * 0.28
            x = rect.left() - width + (rect.width() + width) * self._phase
            fill = QRectF(x, rect.top(), width, rect.height())
            clip = QPainterPath()
            clip.addRoundedRect(rect, radius, radius)
            painter.setClipPath(clip)
            grad = QLinearGradient(fill.left(), 0, fill.right(), 0)
            grad.setColorAt(0, QColor(COLORS["accent"]))
            grad.setColorAt(1, QColor(COLORS["accent2"]))
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(fill, radius, radius)
        elif self._value > 0:
            width = max(rect.height(), rect.width() * self._value)
            fill = QRectF(rect.left(), rect.top(), min(width, rect.width()), rect.height())
            grad = QLinearGradient(fill.left(), 0, rect.right(), 0)
            grad.setColorAt(0, QColor(COLORS["accent"]))
            grad.setColorAt(1, QColor(COLORS["accent2"]))
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(fill, radius, radius)
        painter.end()


class Badge(QLabel):
    """Coloured pill that shows a download status."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(24)
        self.setMinimumWidth(96)
        font = QFont(self.font())
        font.setPointSizeF(9)
        font.setWeight(QFont.DemiBold)
        self.setFont(font)

    def set_status(self, status: Status) -> None:
        color = STATUS_COLORS.get(status.value, COLORS["muted"])
        self.setText(status.label)
        self.setStyleSheet(
            f"background: {color}22; color: {color}; border: 1px solid {color}55; "
            f"border-radius: 12px; padding: 0 10px;")


class StatCard(Card):
    """Dashboard tile: icon, caption, large value and a small note."""

    def __init__(self, title: str, icon_name: str, accent: str = COLORS["accent"],
                 parent: QWidget | None = None):
        super().__init__(parent, hover=True)
        self.setMinimumHeight(118)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(4)
        head = QHBoxLayout()
        self._icon = QToolButton()
        self._icon.setIcon(icon(icon_name, accent, 20))
        self._icon.setIconSize(QSize(20, 20))
        self._icon.setStyleSheet(f"background: {accent}1F; border-radius: 10px; padding: 7px;")
        self._icon.setEnabled(False)
        caption = QLabel(title)
        caption.setObjectName("cardTitle")
        head.addWidget(self._icon)
        head.addSpacing(8)
        head.addWidget(caption)
        head.addStretch(1)
        layout.addLayout(head)
        self._value = QLabel("—")
        self._value.setObjectName("bigValue")
        layout.addWidget(self._value)
        self._note = QLabel("")
        self._note.setObjectName("hint")
        layout.addWidget(self._note)
        layout.addStretch(1)

    def set_value(self, value: str, note: str = "") -> None:
        self._value.setText(value)
        self._note.setText(note)


class SpeedGraph(QWidget):
    """Real-time line chart of download speed in MB/s."""

    def __init__(self, parent: QWidget | None = None, capacity: int = 120):
        super().__init__(parent)
        self._data: deque[float] = deque([0.0] * capacity, maxlen=capacity)
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def push(self, mb_per_s: float) -> None:
        self._data.append(max(0.0, mb_per_s))
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        left, top, bottom = 52, 10, 26
        plot = QRectF(left, top, w - left - 12, h - top - bottom)
        top_val = max(1.0, max(self._data) * 1.25)
        grid_pen = QPen(QColor(COLORS["border"]), 1, Qt.DashLine)
        painter.setPen(grid_pen)
        label_font = QFont(self.font())
        label_font.setPointSizeF(8.5)
        painter.setFont(label_font)
        for i in range(5):
            y = plot.top() + plot.height() * i / 4
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            value = top_val * (1 - i / 4)
            painter.setPen(QColor(COLORS["muted"]))
            painter.drawText(QRectF(0, y - 9, left - 8, 18), Qt.AlignRight | Qt.AlignVCenter,
                             f"{value:.1f}")
            painter.setPen(grid_pen)
        painter.setPen(QColor(COLORS["muted"]))
        painter.drawText(QRectF(0, h - 18, left - 8, 14), Qt.AlignRight, "MB/s")

        n = len(self._data)
        step = plot.width() / max(1, n - 1)
        points = [QPointF(plot.left() + i * step,
                          plot.bottom() - plot.height() * min(1.0, v / top_val))
                  for i, v in enumerate(self._data)]
        if points:
            area = QPainterPath(QPointF(points[0].x(), plot.bottom()))
            for p in points:
                area.lineTo(p)
            area.lineTo(QPointF(points[-1].x(), plot.bottom()))
            area.closeSubpath()
            grad = QLinearGradient(0, plot.top(), 0, plot.bottom())
            grad.setColorAt(0, QColor(91, 140, 255, 110))
            grad.setColorAt(1, QColor(91, 140, 255, 0))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(grad))
            painter.drawPath(area)
            line = QPainterPath(points[0])
            for p in points[1:]:
                line.lineTo(p)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(COLORS["accent_hi"]), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.drawPath(line)
        painter.end()


class DownloadCard(Card):
    """A single download in the Active and Completed lists.

    The owner supplies `actions`: a mapping from action name to callable taking the download id.
    """

    def __init__(self, rid: int, parent: QWidget | None = None):
        super().__init__(parent, hover=True)
        self.rid = rid
        self.setObjectName("downloadCard")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.name = QLabel()
        self.name.setObjectName("fileName")
        self.name.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.host = QLabel()
        self.host.setObjectName("hint")
        self.badge = Badge()
        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        name_col.addWidget(self.name)
        name_col.addWidget(self.host)
        top.addLayout(name_col, 1)
        top.addWidget(self.badge)
        outer.addLayout(top)

        self.bar = ProgressBar()
        outer.addWidget(self.bar)

        self.meta = QLabel()
        self.meta.setObjectName("subtitle")
        self.meta.setWordWrap(True)
        outer.addWidget(self.meta)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.hide()
        outer.addWidget(self.notice)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        self.actions.addStretch(1)
        outer.addLayout(self.actions)

    def add_action(self, text: str, icon_name: str, callback, primary: bool = False,
                   danger: bool = False) -> QToolButton:
        button = QPushButton(text)
        button.setIcon(icon(icon_name, "#FFFFFF" if primary else COLORS["text"], 16))
        button.setIconSize(QSize(16, 16))
        button.setCursor(Qt.PointingHandCursor)
        if primary:
            button.setObjectName("primary")
        elif danger:
            button.setObjectName("danger")
        button.clicked.connect(callback)
        self.actions.addWidget(button)
        return button

    def set_notice(self, text: str, kind: str = "warn") -> None:
        if not text:
            self.notice.hide()
            return
        color = COLORS["danger"] if kind == "error" else COLORS["warning"]
        self.notice.setStyleSheet(f"color: {color};")
        self.notice.setText(text)
        self.notice.show()
