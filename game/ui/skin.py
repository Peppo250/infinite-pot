"""Draws the pixel-art UI skin crisply at any scale (nearest-neighbour 9-slice)."""
from __future__ import annotations

import os
from functools import lru_cache

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from ..render import assets


class Skin:
    def __init__(self) -> None:
        self.scale = 3
        self._pix: dict[str, QPixmap] = {}

    def set_scale_for(self, height: int) -> None:
        self.scale = max(2, min(5, round(height / 300)))

    def pix(self, name: str) -> QPixmap:
        if name not in self._pix:
            p = assets.path("ui", name + ".png")
            pm = QPixmap(p)
            if pm.isNull():
                pm = QPixmap(4, 4)
                pm.fill(QColor(255, 0, 255))
            self._pix[name] = pm
        return self._pix[name]

    def icon(self, name: str) -> QPixmap:
        return self.pix(f"icons/{name}")

    def nine(self, p: QPainter, r: QRect, name: str, border: int, scale: int | None = None, opacity: float = 1.0) -> None:
        """9-slice draw with integer pixel scale."""
        s = scale or self.scale
        pm = self.pix(name)
        w, h = pm.width(), pm.height()
        b = border
        bs = b * s
        x0, y0, x1, y1 = r.left(), r.top(), r.left() + r.width(), r.top() + r.height()
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.setOpacity(opacity)
        cols = [(0, b, x0, x0 + bs), (b, w - b, x0 + bs, x1 - bs), (w - b, w, x1 - bs, x1)]
        rows = [(0, b, y0, y0 + bs), (b, h - b, y0 + bs, y1 - bs), (h - b, h, y1 - bs, y1)]
        for sx0, sx1, dx0, dx1 in cols:
            for sy0, sy1, dy0, dy1 in rows:
                if dx1 > dx0 and dy1 > dy0:
                    p.drawPixmap(QRectF(dx0, dy0, dx1 - dx0, dy1 - dy0), pm, QRectF(sx0, sy0, sx1 - sx0, sy1 - sy0))
        p.restore()

    def draw_icon(self, p: QPainter, name: str, x: float, y: float, size: float) -> None:
        pm = self.icon(name)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawPixmap(QRectF(x, y, size, size), pm, QRectF(0, 0, pm.width(), pm.height()))
        p.restore()

    def icon_size(self) -> int:
        return 14 * max(2, self.scale - 1)


SKIN = Skin()


def portrait(key: str, expr: str = "neutral") -> QImage:
    """A portrait rendered from the character's voxel model (empty image if it can't be drawn)."""
    from ..render3d.character import EXPRESSIONS
    from ..render3d.portraits import portrait as voxel_portrait
    if expr not in EXPRESSIONS:
        expr = "neutral"
    return voxel_portrait(key, expr, 256)
