"""Pixel-art widget kit: panels, buttons, meters, sliders, chips, toasts."""
from __future__ import annotations

import math
import time
from typing import Callable, Optional

from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from . import theme
from .skin import SKIN


class UI:
    """Global scale: 1.0 at 900px tall."""
    u = 1.0

    @classmethod
    def set_height(cls, h: int) -> None:
        cls.u = max(0.7, min(1.6, h / 900.0))
        SKIN.set_scale_for(h)

    @classmethod
    def px(cls, v: float) -> int:
        return int(round(v * cls.u))


def body_font(size: float = 24) -> QFont:
    return theme.font("body", UI.px(size))


def title_font(size: float = 11) -> QFont:
    return theme.font("title", UI.px(size))


def color_css(c: QColor) -> str:
    return f"rgba({c.red()},{c.green()},{c.blue()},{c.alpha()})"


def label(text: str = "", size: float = 24, color: QColor = theme.CREAM, kind: str = "body", wrap: bool = True,
          align=Qt.AlignLeft | Qt.AlignVCenter) -> QLabel:
    lb = QLabel(text)
    lb.setFont(theme.font(kind, UI.px(size)))
    lb.setStyleSheet(f"color: {color_css(color)}; background: transparent;")
    lb.setWordWrap(wrap)
    lb.setAlignment(align)
    lb.setTextFormat(Qt.RichText)
    lb.setAttribute(Qt.WA_TranslucentBackground)
    return lb


# ====================================================================== panel
class Panel(QWidget):
    """A walnut-and-brass frame (or parchment). Children are laid out inside."""

    def __init__(self, parent: Optional[QWidget] = None, kind: str = "dark", title: str = "") -> None:
        super().__init__(parent)
        self.kind = kind
        self.title = title
        self.alpha = 1.0
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.lay = QVBoxLayout(self)
        self.update_margins()

    def update_margins(self) -> None:
        s = SKIN.scale
        border = 7 if self.kind == "dark" else 6
        m = border * s + UI.px(6)
        top = m + (UI.px(26) if self.title else 0)
        self.lay.setContentsMargins(m, top, m, m)
        self.lay.setSpacing(UI.px(8))

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setOpacity(self.alpha)
        if self.kind == "dark":
            SKIN.nine(p, self.rect(), "panel_dark", 7, opacity=self.alpha)
        else:
            SKIN.nine(p, self.rect(), "panel_paper", 6, opacity=self.alpha)
        if self.title:
            f = title_font(10)
            p.setFont(f)
            p.setPen(theme.GOLD if self.kind == "dark" else theme.INK)
            m = 7 * SKIN.scale + UI.px(6)
            p.drawText(QRect(m, m - UI.px(2), self.width() - 2 * m, UI.px(26)), Qt.AlignLeft | Qt.AlignVCenter, self.title)
            p.setPen(QPen(QColor(208, 160, 80, 120) if self.kind == "dark" else QColor(80, 60, 40, 120), 1))
            y = m + UI.px(24)
            p.drawLine(m, y, self.width() - m, y)
        p.end()


# ====================================================================== buttons
class PixelButton(QAbstractButton):
    """Chunky pixel button with optional icon, sub-line (cost/time) and disabled reason."""

    def __init__(self, text: str = "", icon: str = "", sub: str = "", parent: Optional[QWidget] = None,
                 accent: bool = False, size: float = 24, tip: str = "", height: float = 0) -> None:
        super().__init__(parent)
        self.setText(text)
        self.icon_name = icon
        self.sub = sub
        self.accent = accent
        self.font_size = size
        self.reason = ""
        self.hover = False
        self.badge = ""
        self.fixed_h = height
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        if tip:
            self.setToolTip(tip)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        h = UI.px(self.fixed_h) if self.fixed_h else UI.px(50 if self.sub else 40)
        fm = QFontMetrics(body_font(self.font_size))
        w = fm.horizontalAdvance(self.text()) + UI.px(60 if self.icon_name else 30)
        return QSize(w, h)

    def enterEvent(self, ev) -> None:
        self.hover = True
        self.update()
        if self.isEnabled():
            from .. import audio
            audio.sfx("hover")

    def leaveEvent(self, ev) -> None:
        self.hover = False
        self.update()

    def mousePressEvent(self, ev) -> None:
        if self.isEnabled():
            from .. import audio
            audio.sfx("click")
        super().mousePressEvent(ev)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        if not self.isEnabled():
            state = "disabled"
        elif self.isDown():
            state = "down"
        elif self.hover:
            state = "hover"
        else:
            state = "accent" if self.accent else "normal"
        SKIN.nine(p, self.rect(), f"button_{state}", 3)
        x = UI.px(12)
        isz = SKIN.icon_size()
        off = UI.px(2) if self.isDown() else 0
        if self.icon_name:
            SKIN.draw_icon(p, self.icon_name, x, (self.height() - isz) / 2 + off, isz)
            x += isz + UI.px(8)
        f = body_font(self.font_size)
        p.setFont(f)
        col = theme.CREAM if self.isEnabled() else theme.DIM
        fm = QFontMetrics(f)
        text_r = QRect(x, off, self.width() - x - UI.px(10), self.height())
        if self.sub:
            p.setPen(col)
            p.drawText(QRect(x, UI.px(4) + off, text_r.width(), self.height() // 2), Qt.AlignLeft | Qt.AlignVCenter, self.text())
            sf = body_font(self.font_size * 0.78)
            p.setFont(sf)
            p.setPen(theme.MUTED if self.isEnabled() else theme.DIM)
            sub = self.sub if self.isEnabled() or not self.reason else self.reason
            p.drawText(QRect(x, self.height() // 2 - UI.px(2) + off, text_r.width(), self.height() // 2), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(sub, Qt.ElideRight, text_r.width() + UI.px(40)))
        else:
            p.setPen(QColor(20, 12, 16, 150))
            p.drawText(text_r.translated(1, 1), Qt.AlignLeft | Qt.AlignVCenter, self.text())
            p.setPen(col)
            p.drawText(text_r, Qt.AlignLeft | Qt.AlignVCenter, self.text())
        if self.badge:
            bf = body_font(18)
            p.setFont(bf)
            bw = QFontMetrics(bf).horizontalAdvance(self.badge) + UI.px(12)
            r = QRect(self.width() - bw - UI.px(6), (self.height() - UI.px(22)) // 2, bw, UI.px(22))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 200, 110, 230))
            p.drawRoundedRect(r, 4, 4)
            p.setPen(theme.INK)
            p.drawText(r, Qt.AlignCenter, self.badge)
        p.end()


class IconButton(PixelButton):
    def __init__(self, icon: str, tip: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__("", icon, parent=parent, tip=tip)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.toggled_on = False

    def sizeHint(self) -> QSize:
        s = UI.px(42)
        return QSize(s, s)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        state = "disabled" if not self.isEnabled() else "down" if (self.isDown() or self.toggled_on) else "hover" if self.hover else "normal"
        SKIN.nine(p, self.rect(), f"button_{state}", 3)
        isz = SKIN.icon_size()
        SKIN.draw_icon(p, self.icon_name, (self.width() - isz) / 2, (self.height() - isz) / 2, isz)
        p.end()


# ====================================================================== meter
class Meter(QWidget):
    """Icon + animated bar + value. Flashes when the value changes."""

    def __init__(self, icon: str, color: QColor, maximum: float = 100.0, fmt: str = "{:.0f}", parent=None,
                 tip: str = "") -> None:
        super().__init__(parent)
        self.icon = icon
        self.color = color
        self.maximum = maximum
        self.fmt = fmt
        self.value = 0.0
        self.shown = 0.0
        self.flash = 0.0
        self.flash_col = theme.GOOD
        self.warn_below = -1.0
        self.label = ""
        if tip:
            self.setToolTip(tip)
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(700)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._on_anim)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def _on_anim(self, v) -> None:
        self.shown = float(v)
        self.update()

    def set_value(self, v: float, animate: bool = True) -> None:
        if abs(v - self.value) > 0.05 and animate:
            self.flash = 1.0
            self.flash_col = theme.GOOD if v > self.value else theme.BAD
            self.anim.stop()
            self.anim.setStartValue(self.shown)
            self.anim.setEndValue(float(v))
            self.anim.start()
            QTimer.singleShot(16, self._fade)
        elif not animate:
            self.shown = v
        self.value = v
        self.update()

    def _fade(self) -> None:
        self.flash = max(0.0, self.flash - 0.04)
        self.update()
        if self.flash > 0:
            QTimer.singleShot(30, self._fade)

    def sizeHint(self) -> QSize:
        return QSize(UI.px(150), UI.px(34))

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        isz = SKIN.icon_size()
        y = (self.height() - isz) / 2
        SKIN.draw_icon(p, self.icon, 0, y, isz)
        x = isz + UI.px(6)
        bh = UI.px(14)
        by = (self.height() - bh) // 2
        nw = UI.px(38)                       # the number sits beside the bar, not on top of it
        bw = max(UI.px(30), self.width() - x - nw - UI.px(6))
        r = QRect(int(x), by, bw, bh)
        SKIN.nine(p, r, "meter", 2, scale=max(1, SKIN.scale - 1))
        frac = max(0.0, min(1.0, self.shown / self.maximum))
        inner = r.adjusted(UI.px(3), UI.px(3), -UI.px(3), -UI.px(3))
        fw = int(inner.width() * frac)
        col = QColor(self.color)
        if self.warn_below >= 0 and self.value < self.warn_below:
            pulse = 0.5 + 0.5 * math.sin(time.time() * 6)
            col = QColor(int(255 * 0.7 + col.red() * 0.3), int(col.green() * (0.6 + 0.2 * pulse)), int(col.blue() * 0.5))
            QTimer.singleShot(60, self.update)
        p.fillRect(QRect(inner.left(), inner.top(), fw, inner.height()), col)
        hi = QColor(255, 255, 255, 70)
        p.fillRect(QRect(inner.left(), inner.top(), fw, max(1, inner.height() // 3)), hi)
        if self.flash > 0:
            fc = QColor(self.flash_col)
            fc.setAlpha(int(160 * self.flash))
            p.fillRect(inner, fc)
        f = body_font(26)
        p.setFont(f)
        txt = self.label or self.fmt.format(self.value)
        nr = QRect(r.right() + UI.px(6), 0, self.width() - r.right() - UI.px(6), self.height())
        p.setPen(QColor(10, 6, 10, 220))
        p.drawText(nr.translated(1, 1), Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.setPen(theme.CREAM if not (self.warn_below >= 0 and self.value < self.warn_below) else theme.BAD)
        p.drawText(nr, Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.end()


# ====================================================================== time slider
class HourSlider(QWidget):
    """A pixel slider in quarter hours: drag to set the hour."""
    changed = Signal(float)

    def __init__(self, lo: float, hi: float, value: float, parent=None, color: QColor = theme.EMBER) -> None:
        super().__init__(parent)
        self.lo, self.hi, self.value = lo, hi, value
        self.color = color
        self.min_value = lo
        self.max_value = hi
        self.marks: list[tuple[float, QColor, str]] = []
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(UI.px(34))

    def set_value(self, v: float) -> None:
        v = max(self.min_value, min(self.max_value, round(v * 4) / 4))
        if v != self.value:
            self.value = v
            self.changed.emit(v)
            self.update()

    def _x(self, v: float) -> float:
        m = UI.px(10)
        return m + (v - self.lo) / (self.hi - self.lo) * (self.width() - 2 * m)

    def _v(self, x: float) -> float:
        m = UI.px(10)
        return self.lo + (x - m) / max(1, self.width() - 2 * m) * (self.hi - self.lo)

    def mousePressEvent(self, ev) -> None:
        self.set_value(self._v(ev.position().x()))

    def mouseMoveEvent(self, ev) -> None:
        if ev.buttons():
            self.set_value(self._v(ev.position().x()))

    def wheelEvent(self, ev) -> None:
        self.set_value(self.value + (0.5 if ev.angleDelta().y() > 0 else -0.5))

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        h = self.height()
        track = QRect(UI.px(10), h // 2 - UI.px(4), self.width() - UI.px(20), UI.px(8))
        p.fillRect(track, QColor(20, 14, 18))
        p.fillRect(track.adjusted(1, 1, -1, -1), QColor(60, 44, 50))
        for hr in range(int(self.lo), int(self.hi) + 1):
            x = int(self._x(hr))
            p.fillRect(x, track.top() - UI.px(3), 1, UI.px(3) if hr % 2 else UI.px(6), QColor(160, 130, 110))
        for v, col, _ in self.marks:
            x = int(self._x(v))
            p.fillRect(x - 1, track.top() - UI.px(8), 3, track.height() + UI.px(16), col)
        x = self._x(self.value)
        knob = QRect(int(x) - UI.px(7), h // 2 - UI.px(12), UI.px(14), UI.px(24))
        p.fillRect(knob, QColor(20, 12, 16))
        p.fillRect(knob.adjusted(2, 2, -2, -2), self.color)
        p.fillRect(QRect(knob.left() + 2, knob.top() + 2, knob.width() - 4, UI.px(4)), QColor(255, 255, 255, 90))
        p.end()


# ====================================================================== tabs
class Tabs(QWidget):
    changed = Signal(int)

    def __init__(self, names: list[str], icons: Optional[list[str]] = None, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(UI.px(4))
        self.buttons: list[PixelButton] = []
        for i, n in enumerate(names):
            b = PixelButton(n, (icons or [""] * len(names))[i], size=21, height=38)
            b.clicked.connect(lambda _=False, k=i: self.select(k))
            lay.addWidget(b)
            self.buttons.append(b)
        self.index = 0
        self.select(0, emit=False)

    def select(self, i: int, emit: bool = True) -> None:
        self.index = i
        for k, b in enumerate(self.buttons):
            b.accent = k == i
            b.update()
        if emit:
            self.changed.emit(i)


# ====================================================================== chips & lists
def chip(text: str, good: Optional[bool] = None, color: Optional[QColor] = None) -> QLabel:
    if color is None:
        color = theme.GOOD if good else theme.BAD if good is False else theme.GOLD
    lb = QLabel(text)
    lb.setFont(body_font(20))
    lb.setStyleSheet(f"color: {color_css(color)}; background: rgba(20,12,18,170); border: 1px solid {color_css(color)};"
                     f" border-radius: 3px; padding: 1px 6px;")
    return lb


class ScrollColumn(QScrollArea):
    """Transparent scroll area with a thin brass scrollbar."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.inner = QWidget()
        self.inner.setAttribute(Qt.WA_TranslucentBackground)
        self.inner.setStyleSheet("background: transparent;")
        self.col = QVBoxLayout(self.inner)
        self.col.setContentsMargins(0, 0, UI.px(6), 0)
        self.col.setSpacing(UI.px(6))
        self.setWidget(self.inner)
        self.setStyleSheet(
            "QScrollArea { background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }"
            "QScrollBar:vertical { background: rgba(20,14,18,160); width: 8px; margin: 0; }"
            "QScrollBar::handle:vertical { background: rgb(176,128,64); min-height: 24px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }")
        self.viewport().setAutoFillBackground(False)

    def clear(self) -> None:
        while self.col.count():
            it = self.col.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
            elif it.layout():
                _clear_layout(it.layout())

    def add(self, w: QWidget) -> QWidget:
        self.col.addWidget(w)
        return w

    def stretch(self) -> None:
        self.col.addStretch(1)


def _clear_layout(lay) -> None:
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
        elif it.layout():
            _clear_layout(it.layout())


def hrow(*widgets, spacing: float = 8, stretch_last: bool = False) -> QWidget:
    w = QWidget()
    w.setAttribute(Qt.WA_TranslucentBackground)
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(UI.px(spacing))
    for x in widgets:
        if x == "stretch":
            lay.addStretch(1)
        else:
            lay.addWidget(x)
    if stretch_last:
        lay.addStretch(1)
    return w


class IconText(QWidget):
    """A small icon followed by text."""

    def __init__(self, icon: str, text: str, color: QColor = theme.CREAM, size: float = 22, parent=None) -> None:
        super().__init__(parent)
        self.icon, self.text, self.color, self.size_ = icon, text, color, size
        self.setAttribute(Qt.WA_TranslucentBackground)

    def set(self, text: str, color: Optional[QColor] = None) -> None:
        self.text = text
        if color:
            self.color = color
        self.update()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(body_font(self.size_))
        return QSize(SKIN.icon_size() + UI.px(8) + fm.horizontalAdvance(self.text), max(SKIN.icon_size(), fm.height()))

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        isz = SKIN.icon_size()
        SKIN.draw_icon(p, self.icon, 0, (self.height() - isz) / 2, isz)
        f = body_font(self.size_)
        p.setFont(f)
        r = QRect(isz + UI.px(6), 0, self.width() - isz - UI.px(6), self.height())
        text = QFontMetrics(f).elidedText(self.text, Qt.ElideRight, r.width())
        p.setPen(QColor(20, 12, 16, 180))
        p.drawText(r.translated(1, 1), Qt.AlignLeft | Qt.AlignVCenter, text)
        p.setPen(self.color)
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, text)
        p.end()


class PortraitView(QWidget):
    """Draws a voxel portrait to fit, with an optional soft vignette frame."""

    def __init__(self, key: str = "", expr: str = "neutral", parent=None, frame: bool = True) -> None:
        super().__init__(parent)
        self.key, self.expr, self.frame = key, expr, frame
        self.img: Optional[QImage] = None
        self.dim = 0.0
        self.bob = 0.0
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.set(key, expr)

    def set(self, key: str, expr: str = "neutral") -> None:
        from .skin import portrait
        self.key, self.expr = key, expr
        self.img = portrait(key, expr) if key else None
        self.update()

    def paintEvent(self, ev) -> None:
        if not self.img or self.img.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        # Portraits are smooth renders now, not 64px pixel art: fill the space instead of snapping to 64s.
        sz = min(self.width(), self.height())
        x = (self.width() - sz) // 2
        y = self.height() - sz + int(self.bob)
        if self.frame:
            g = QColor(255, 200, 140, 40)
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QRectF(x + sz * 0.1, y + sz * 0.05, sz * 0.8, sz * 0.8))
        p.drawImage(QRect(x, y, sz, sz), self.img)
        if self.dim > 0:
            p.fillRect(QRect(x, y, sz, sz), QColor(10, 6, 12, int(150 * self.dim)))
        p.end()
