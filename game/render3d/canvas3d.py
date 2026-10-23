"""Widgets that show the Stage: a live GL widget, and an offscreen fallback.

Both emit clicks and hovers in *stage-normalised* coordinates (u, v in 0..1,
v downward; u = -999 when the click lands outside the stage), and paint the
crisp overlay with QPainter on top.
"""
from __future__ import annotations

import time
from typing import Any, Optional

import moderngl
from PySide6.QtCore import QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QWidget

from .engine import VoxelRenderer

BACKDROP = QColor(14, 9, 13)


def set_default_format() -> None:
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setSwapInterval(1)
    fmt.setAlphaBufferSize(0)
    fmt.setDepthBufferSize(24)
    QSurfaceFormat.setDefaultFormat(fmt)


class _StageMixin:
    stage: Optional[QRect]

    def stage_rect(self) -> QRect:
        return self.stage if self.stage is not None else QRect(0, 0, self.width(), self.height())

    def _uv(self, x: float, y: float) -> tuple[float, float]:
        r = self.stage_rect()
        if not r.contains(int(x), int(y)):
            return -999.0, -999.0
        return (x - r.x()) / max(1, r.width()), (y - r.y()) / max(1, r.height())

    def mousePressEvent(self, ev) -> None:
        u, v = self._uv(ev.position().x(), ev.position().y())
        self.clicked.emit(u, v, ev.button())

    def mouseMoveEvent(self, ev) -> None:
        u, v = self._uv(ev.position().x(), ev.position().y())
        self.hovered.emit(u, v)

    def _overlay(self, painter: QPainter) -> None:
        r = self.stage_rect()
        self.source.paint_overlay(painter, (r.x(), r.y(), r.width(), r.height()))


class VoxelCanvas(_StageMixin, QOpenGLWidget):
    clicked = Signal(float, float, object)
    hovered = Signal(float, float)
    gl_failed = Signal(str)

    def __init__(self, source: Any, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.source = source
        self.setMouseTracking(True)
        self.ok = False
        self.ctx: Optional[moderngl.Context] = None
        self.renderer: Optional[VoxelRenderer] = None
        self.quality = {"bloom": True, "rays": True, "dof": True, "grain": True, "shadows": True}
        self.stage = None
        self.fps = 0.0
        self._fps_acc, self._fps_n = 0.0, 0
        self._last = time.perf_counter()
        self._fbo = None
        self._fbo_id = -1
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)

    def initializeGL(self) -> None:
        try:
            self.ctx = moderngl.create_context()
            self.renderer = VoxelRenderer(self.ctx)
            self.ok = True
        except Exception as e:  # pragma: no cover - depends on the driver
            self.ok = False
            self.gl_failed.emit(str(e))

    def paintGL(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        self._fps_acc += dt
        self._fps_n += 1
        if self._fps_acc > 1.0:
            self.fps = self._fps_n / self._fps_acc
            self._fps_acc, self._fps_n = 0.0, 0
        self.source.frame(dt)
        dpr = self.devicePixelRatioF()
        full_w, full_h = int(self.width() * dpr), int(self.height() * dpr)
        if not self.ok:
            p = QPainter(self)
            p.fillRect(self.rect(), BACKDROP)
            p.end()
            return
        ctx = self.ctx
        fid = self.defaultFramebufferObject()
        if self._fbo is None or fid != self._fbo_id:
            self._fbo = ctx.detect_framebuffer(fid)
            self._fbo_id = fid
        self.renderer.quality.update(self.quality)
        ctx.scissor = None
        self._fbo.use()
        ctx.viewport = (0, 0, full_w, full_h)
        ctx.clear(BACKDROP.redF(), BACKDROP.greenF(), BACKDROP.blueF(), 1.0)
        sr = self.stage_rect()
        vx = int(sr.x() * dpr)
        vy = full_h - int((sr.y() + sr.height()) * dpr)
        vw, vh = max(1, int(sr.width() * dpr)), max(1, int(sr.height() * dpr))
        try:
            self.source.render(self.renderer, self._fbo, (vx, vy, vw, vh), dt)
        except Exception as e:  # pragma: no cover
            import traceback
            traceback.print_exc()
            self.ok = False
            self.gl_failed.emit(str(e))
        # Leave GL tidy for QPainter.
        f = self.context().extraFunctions()
        f.glBindVertexArray(0)
        f.glUseProgram(0)
        ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        painter = QPainter(self)
        try:
            self._overlay(painter)
        finally:
            painter.end()


class OffscreenCanvas(_StageMixin, QWidget):
    """Renders with a standalone GL context and paints the read-back image.

    Used when the window cannot host an OpenGL surface (and in tests). If no GL 3.3
    is available at all the stage is a plain backdrop and the game remains playable."""
    clicked = Signal(float, float, object)
    hovered = Signal(float, float)

    def __init__(self, source: Any, parent: Optional[QWidget] = None, scale: float = 0.75, fps: int = 30) -> None:
        super().__init__(parent)
        self.source = source
        self.setMouseTracking(True)
        self.quality = {"bloom": True, "rays": True, "dof": False, "grain": False, "shadows": True}
        self.stage = None
        self.fps = 0.0
        self.scale = scale
        self._last = time.perf_counter()
        self.ctx = None
        self.renderer = None
        self._tex = self._fbo = None
        self._size = (0, 0)
        try:
            self.ctx = moderngl.create_standalone_context(require=330)
            self.renderer = VoxelRenderer(self.ctx)
            self.ok = True
        except Exception:
            self.ok = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(int(1000 / fps))

    def render_image(self, w: int, h: int, dt: float) -> Optional[QImage]:
        if not self.ok:
            return None
        if self._size != (w, h):
            if self._fbo:
                self._fbo.release()
                self._tex.release()
            self._tex = self.ctx.texture((w, h), 4)
            self._fbo = self.ctx.framebuffer(color_attachments=[self._tex])
            self._size = (w, h)
        self.renderer.quality.update(self.quality)
        self._fbo.use()
        self._fbo.clear(BACKDROP.redF(), BACKDROP.greenF(), BACKDROP.blueF(), 1.0)
        self.source.render(self.renderer, self._fbo, (0, 0, w, h), dt)
        data = self._fbo.read(components=4)
        return QImage(data, w, h, w * 4, QImage.Format_RGBA8888).flipped(Qt.Orientation.Vertical)

    def paintEvent(self, ev) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        self.source.frame(dt)
        sr = self.stage_rect()
        q = QPainter(self)
        q.fillRect(self.rect(), BACKDROP)
        w, h = max(16, int(sr.width() * self.scale)), max(9, int(sr.height() * self.scale))
        try:
            img = self.render_image(w, h, dt)
        except Exception:  # pragma: no cover
            import traceback
            traceback.print_exc()
            img = None
            self.ok = False
        if img is not None:
            q.setRenderHint(QPainter.SmoothPixmapTransform, True)
            q.drawImage(QRectF(sr), img)
        self._overlay(q)
        q.end()
