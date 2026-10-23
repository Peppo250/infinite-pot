"""Portraits rendered from the voxel people themselves: head and shoulders in
three-quarter view, studio lit, on a transparent background."""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from . import glsl
from .engine import DrawItem, IsoCamera, Lighting, _set, _write, gl, translate

_STATE: dict = {}

TONEMAP = """#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uSrc;
vec3 aces(vec3 x) { const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14; return clamp((x*(a*x+b))/(x*(c*x+d)+e), 0.0, 1.0); }
void main() {
    vec4 c = texture(uSrc, vUV);
    vec3 m = pow(aces(c.rgb * 1.15), vec3(0.85));
    frag = vec4(m, c.a);
}
"""


def _ctx():
    if "ctx" in _STATE:
        return _STATE["ctx"]
    try:
        import moderngl
        from .engine import VoxelRenderer
        from .rig import RigCache
        prev = _current_gl()
        ctx = moderngl.create_standalone_context(require=330)
        with ctx:
            r = VoxelRenderer(ctx)
            rigs = RigCache(r)
            tone = ctx.program(vertex_shader=glsl.POST_VS, fragment_shader=TONEMAP)
            tone_vao = ctx.vertex_array(tone, [])
        _STATE.update(ctx=ctx, r=r, rigs=rigs, tone=tone, tone_vao=tone_vao, fbos={})
        # Creating a standalone context makes it current; hand the thread back to whoever had it
        # (the game's view), or the next frame would draw into the portrait context.
        _restore_gl(prev)
    except Exception:
        _STATE["ctx"] = None
    return _STATE["ctx"]


def _current_gl():
    """The (device, context) current on this thread, on Windows; None elsewhere."""
    try:
        import ctypes
        gl32 = ctypes.windll.opengl32
        gl32.wglGetCurrentContext.restype = ctypes.c_void_p
        gl32.wglGetCurrentDC.restype = ctypes.c_void_p
        return gl32.wglGetCurrentDC(), gl32.wglGetCurrentContext()
    except Exception:
        return None


def _restore_gl(prev) -> None:
    if prev is None:
        return
    try:
        import ctypes
        gl32 = ctypes.windll.opengl32
        gl32.wglMakeCurrent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        gl32.wglMakeCurrent(prev[0], prev[1])
    except Exception:
        pass


def _targets(size: int):
    import moderngl
    ctx = _STATE["ctx"]
    f = _STATE["fbos"].get(size)
    if f:
        return f
    hdr = ctx.texture((size, size), 4, dtype="f2")
    hdr.filter = (moderngl.LINEAR, moderngl.LINEAR)
    depth = ctx.depth_renderbuffer((size, size))
    fb_hdr = ctx.framebuffer(color_attachments=[hdr], depth_attachment=depth)
    out = ctx.texture((size, size), 4)
    fb_out = ctx.framebuffer(color_attachments=[out])
    f = (hdr, fb_hdr, out, fb_out)
    _STATE["fbos"][size] = f
    return f


_CACHE: dict[tuple, QImage] = {}


def portrait(key: str, expr: str = "neutral", size: int = 256) -> QImage:
    k = (key, expr, size)
    if k in _CACHE:
        return _CACHE[k]
    img = _render(key, expr, size)
    _CACHE[k] = img if img is not None else QImage()
    return _CACHE[k]


def _render(key: str, expr: str, size: int) -> Optional[QImage]:
    ctx = _ctx()
    if ctx is None:
        return None
    import moderngl
    from .rig import pose
    with ctx:
        r = _STATE["r"]
        rigs = _STATE["rigs"]
        try:
            body, _ = rigs.get(key, expr)
        except Exception:
            return None
        ss = size * 2
        hdr, fb_hdr, out, fb_out = _targets(ss)
        mats = pose(body, pos=(0.0, 0.0, 0.0), facing=0.0, bob=0.0)
        from .rig import CHAR_SCALE, draw_items
        items = draw_items(rigs, key, expr, mats)
        s = CHAR_SCALE * (0.92 if body.child else 1.0)
        hp = body.parts["head"]
        ys = np.nonzero(hp.vol.solid.any(axis=(0, 2)))[0]
        top = (hp.pivot[1] + hp.offset[1] + (ys.max() + 1 if len(ys) else 10)) * s
        neck = (hp.pivot[1] - 3.5) * s
        cy = (top + neck) / 2
        cam = IsoCamera(target=(0.0, cy, 0.0), zoom=(top - neck) * 1.5 + 3.0, yaw=math.radians(28),
                        pitch=math.radians(8), dist=80.0)
        vp = cam.view_proj(1.0)
        pm = r.p_main
        fb_hdr.use()
        fb_hdr.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
        ctx.viewport = (0, 0, ss, ss)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE | moderngl.BLEND)
        _write(pm, "uVP", gl(vp))
        # No shadow map: send every lookup outside the map (lit).
        far = translate(5.0, 0.0, 0.0)
        far[:3, :3] = 0.0
        _write(pm, "uLightVP", gl(far))
        r.shadow_tex.use(location=0)
        _set(pm, "uShadow", 0)
        key_dir = np.array([-0.45, 0.65, 0.75])
        key_dir /= np.linalg.norm(key_dir)
        _set(pm, "uSunDir", tuple(float(v) for v in key_dir))
        _set(pm, "uSunCol", (1.9, 1.7, 1.45))
        _set(pm, "uSkyAmb", (0.42, 0.44, 0.52))
        _set(pm, "uGroundAmb", (0.26, 0.2, 0.18))
        lp = np.zeros((glsl.MAX_LIGHTS, 4), dtype="f4")
        lc = np.zeros((glsl.MAX_LIGHTS, 4), dtype="f4")
        lp[0] = (8.0, cy + 2, -6.0, 30.0)        # warm back light for the rim
        lc[0] = (1.0, 0.75, 0.5, 1.2)
        _write(pm, "uLP", lp.tobytes())
        _write(pm, "uLC", lc.tobytes())
        _set(pm, "uNL", 1)
        _set(pm, "uNOcc", 0)
        _set(pm, "uEmitGain", 1.0)
        _set(pm, "uFogCol", (0.0, 0.0, 0.0))
        _set(pm, "uMist", 0.0)
        _set(pm, "uMistBase", 0.0)
        _set(pm, "uWind", 0.0)
        _set(pm, "uTime", 0.0)
        _set(pm, "uEye", tuple(float(v) for v in -cam.forward()))
        _set(pm, "uSkyTop", (0.5, 0.6, 0.8))
        _set(pm, "uSkyHorizon", (0.8, 0.8, 0.8))
        _set(pm, "uRingOn", 0.0)
        _set(pm, "uHazeAmt", 0.0)
        for it in items:
            _write(pm, "uModel", gl(it.model))
            _set(pm, "uTint", 0.0)
            _set(pm, "uAlpha", 1.0)
            _set(pm, "uEmitScale", 1.0)
            _set(pm, "uRim", 0.55)
            it.mesh.vao.render(moderngl.TRIANGLES, vertices=it.mesh.count)
        ctx.disable(moderngl.DEPTH_TEST)
        fb_out.use()
        fb_out.clear(0.0, 0.0, 0.0, 0.0)
        ctx.viewport = (0, 0, ss, ss)
        hdr.use(0)
        _set(_STATE["tone"], "uSrc", 0)
        _STATE["tone_vao"].render(moderngl.TRIANGLES, vertices=3)
        data = fb_out.read(components=4)
    # Frame the bust from what was actually drawn: hair, hats and toques included, a little air above.
    arr = np.frombuffer(data, dtype=np.uint8).reshape(ss, ss, 4)[::-1]
    alpha = arr[..., 3] > 8
    rows = np.nonzero(alpha.any(axis=1))[0]
    cols = np.nonzero(alpha.any(axis=0))[0]
    img = QImage(np.ascontiguousarray(arr).tobytes(), ss, ss, ss * 4, QImage.Format_RGBA8888).copy()
    if len(rows) and len(cols):
        top, left, right = int(rows[0]), int(cols[0]), int(cols[-1])
        side = int(max(right - left + 1, (ss - top) * 0.92) * 1.08)
        side = max(16, min(side, ss + ss // 2))
        cx = (left + right) // 2
        y0 = top - int(side * 0.06)
        canvas = QImage(side, side, QImage.Format_RGBA8888)
        canvas.fill(0)
        from PySide6.QtGui import QPainter
        p = QPainter(canvas)
        p.drawImage(side // 2 - cx, -y0, img)
        p.end()
        img = canvas
    return img.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_ARGB32_Premultiplied)
