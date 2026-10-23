"""The voxel diorama engine (moderngl): shadows, HDR lighting, post-processing."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import moderngl
import numpy as np

from . import glsl

# ---------------------------------------------------------------- matrices


def look_at(eye, target, up=(0.0, 1.0, 0.0)) -> np.ndarray:
    eye, target, up = (np.asarray(v, dtype=np.float64) for v in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.identity(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[0, 3], m[1, 3], m[2, 3] = -s @ eye, -u @ eye, f @ eye
    return m


def ortho(l, r, b, t, n, f) -> np.ndarray:
    m = np.identity(4)
    m[0, 0] = 2 / (r - l)
    m[1, 1] = 2 / (t - b)
    m[2, 2] = -2 / (f - n)
    m[0, 3] = -(r + l) / (r - l)
    m[1, 3] = -(t + b) / (t - b)
    m[2, 3] = -(f + n) / (f - n)
    return m


def translate(x, y, z) -> np.ndarray:
    m = np.identity(4)
    m[:3, 3] = (x, y, z)
    return m


def rot_y(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def rot_x(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def _set(prog, name: str, value) -> None:
    if name in prog:
        prog[name].value = value


def _write(prog, name: str, data: bytes) -> None:
    if name in prog:
        prog[name].write(data)


def gl(m: np.ndarray) -> bytes:
    return np.ascontiguousarray(m.T, dtype="f4").tobytes()


@dataclass
class IsoCamera:
    target: tuple = (32.0, 6.0, 32.0)
    zoom: float = 60.0            # world units visible vertically
    yaw: float = math.radians(45)
    pitch: float = math.radians(32)
    dist: float = 400.0

    def eye(self) -> np.ndarray:
        cp = math.cos(self.pitch)
        d = np.array([math.sin(self.yaw) * cp, math.sin(self.pitch), math.cos(self.yaw) * cp])
        return np.asarray(self.target) + d * self.dist

    def view(self) -> np.ndarray:
        return look_at(self.eye(), self.target)

    def proj(self, aspect: float) -> np.ndarray:
        h = self.zoom / 2
        w = h * aspect
        return ortho(-w, w, -h, h, 1.0, self.dist * 2.5)

    def view_proj(self, aspect: float) -> np.ndarray:
        return self.proj(aspect) @ self.view()

    def forward(self) -> np.ndarray:
        f = np.asarray(self.target) - self.eye()
        return f / np.linalg.norm(f)


@dataclass
class Mesh:
    vbo: moderngl.Buffer
    vao: moderngl.VertexArray
    vao_shadow: moderngl.VertexArray
    count: int

    def release(self) -> None:
        for o in (self.vao, self.vao_shadow, self.vbo):
            o.release()


@dataclass
class DrawItem:
    mesh: Mesh
    model: np.ndarray = field(default_factory=lambda: np.identity(4))
    shadow: bool = True
    visible: bool = True
    tint: float = 0.0
    tint_col: tuple = (1.0, 0.9, 0.6)
    alpha: float = 1.0
    rim: float = 0.0
    emit_scale: float = 1.0


@dataclass
class Lighting:
    sun_dir: tuple = (0.4, 0.8, 0.3)
    sun_col: tuple = (1.0, 0.95, 0.85)
    sky_amb: tuple = (0.35, 0.4, 0.5)
    ground_amb: tuple = (0.2, 0.17, 0.14)
    sky_top: tuple = (0.3, 0.5, 0.9)
    sky_horizon: tuple = (0.8, 0.85, 0.95)
    sky_bottom: tuple = (0.6, 0.55, 0.5)
    stars: float = 0.0
    fog_col: tuple = (0.7, 0.75, 0.85)
    mist: float = 0.0
    lights: list = field(default_factory=list)    # (x, y, z, r, R, G, B, I)
    occluders: list = field(default_factory=list) # (x, y, z, r): soft contact shadows under people
    emit_gain: float = 2.0
    exposure: float = 1.0
    bloom: float = 0.6
    rays: float = 0.0
    ray_origin: tuple = (0.5, 0.8)
    ray_color: tuple = (1.0, 0.9, 0.7)
    dream: float = 0.15
    wind: float = 1.0
    mist_base: float = 0.0
    rim: float = 0.0
    dof: float = 0.6
    focus_y: float = 0.5
    focus_half: float = 0.22
    temp: float = 0.0
    sat: float = 1.05
    contrast: float = 1.05
    vignette: float = 0.35
    ca: float = 0.01
    grain: float = 0.02
    fade: float = 0.0
    flash: float = 0.0
    desat: float = 0.0
    sun_screen: tuple = (0.8, 0.8)
    sun_vis: float = 0.0
    core: tuple = (-1e5, -1e5, 1e5, 1e5)   # diorama floor rect; beyond it the world blurs and hazes
    haze_col: tuple = (0.7, 0.75, 0.85)
    haze: float = 0.0
    ring_blur: float = 0.0


FINAL3D = """#version 330 core
in vec2 vUV;
out vec4 frag;
uniform sampler2D uScene;
uniform sampler2D uSceneBlur;
uniform sampler2D uBloom;
uniform sampler2D uBloomWide;
uniform sampler2D uRays;
uniform vec2 uRes;
uniform float uTime;
uniform float uExposure, uBloomStr, uRayStr, uDream, uDof, uFocusY, uFocusHalf, uTemp, uSat, uContrast, uVignette, uCA, uGrain;
uniform vec3 uRayColor;
uniform float uFade, uFlash, uDesat, uRingBlur;
vec3 aces(vec3 x) { const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14; return clamp((x*(a*x+b))/(x*(c*x+d)+e), 0.0, 1.0); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
    vec2 uv = vUV;
    vec2 cc = uv - 0.5;
    vec2 ca = cc * dot(cc, cc) * uCA;
    vec3 col = vec3(texture(uScene, uv - ca).r, texture(uScene, uv).g, texture(uScene, uv + ca).b);
    vec3 blurred = texture(uSceneBlur, uv).rgb;
    float dy = abs(uv.y - uFocusY);
    float ring = texture(uScene, uv).a * uRingBlur;
    col = mix(col, blurred, max(smoothstep(uFocusHalf, uFocusHalf + 0.3, dy) * uDof, ring));
    col += (texture(uBloom, uv).rgb * 0.65 + texture(uBloomWide, uv).rgb * 0.55) * uBloomStr;
    col += texture(uRays, uv).rgb * uRayStr * uRayColor;
    col *= uExposure;
    vec3 m = aces(col);
    vec3 glow = aces(blurred * uExposure * 1.1);
    m = 1.0 - (1.0 - m) * (1.0 - glow * uDream);
    m *= vec3(1.0 + 0.08 * uTemp, 1.0 + 0.01 * uTemp, 1.0 - 0.1 * uTemp);
    float l = dot(m, vec3(0.299, 0.587, 0.114));
    m = mix(vec3(l), m, uSat * (1.0 - uDesat));
    m = (m - 0.5) * uContrast + 0.5;
    m = m * 0.96 + vec3(0.012, 0.012, 0.03);
    m *= mix(1.0 - uVignette, 1.0, smoothstep(0.85, 0.25, length(cc * vec2(1.0, 0.85))));
    m += uFlash;
    m = mix(m, vec3(0.0), uFade);
    m += (hash(uv * uRes + fract(uTime * 7.0) * 100.0) - 0.5) * uGrain;
    frag = vec4(clamp(m, 0.0, 1.0), 1.0);
}
"""


class VoxelRenderer:
    SHADOW_SIZE = 2048

    def __init__(self, ctx: moderngl.Context) -> None:
        self.ctx = ctx
        self.p_main = ctx.program(vertex_shader=glsl.MAIN_VS, fragment_shader=glsl.MAIN_FS)
        self.p_shadow = ctx.program(vertex_shader=glsl.SHADOW_VS, fragment_shader=glsl.SHADOW_FS)
        self.p_sky = ctx.program(vertex_shader=glsl.SKY_VS, fragment_shader=glsl.SKY_FS)
        self.p_down = ctx.program(vertex_shader=glsl.POST_VS, fragment_shader=glsl.DOWN)
        self.p_blur = ctx.program(vertex_shader=glsl.POST_VS, fragment_shader=glsl.BLUR)
        self.p_rays = ctx.program(vertex_shader=glsl.POST_VS, fragment_shader=glsl.RAYS)
        self.p_final = ctx.program(vertex_shader=glsl.POST_VS, fragment_shader=FINAL3D)
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self.sky_vbo = ctx.buffer(quad.tobytes())
        self.sky_vao = ctx.vertex_array(self.p_sky, [(self.sky_vbo, "2f", "in_pos")])
        self.post_vaos = {name: ctx.vertex_array(p, []) for name, p in
                          (("down", self.p_down), ("blur", self.p_blur), ("rays", self.p_rays), ("final", self.p_final))}
        self.shadow_tex = ctx.depth_texture((self.SHADOW_SIZE, self.SHADOW_SIZE))
        self.shadow_tex.compare_func = "<="
        self.shadow_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.shadow_fbo = ctx.framebuffer(depth_attachment=self.shadow_tex)
        self.size = (0, 0)
        self._rays_dirty = True
        self._bloom_dirty = True
        self.quality = {"bloom": True, "rays": True, "dof": True, "grain": True, "shadows": True}
        self.time = 0.0

    # ------------------------------------------------------------ meshes
    def upload(self, data: np.ndarray) -> Optional[Mesh]:
        if data is None or len(data) == 0:
            return None
        vbo = self.ctx.buffer(np.ascontiguousarray(data, dtype="f4").tobytes())
        vao = self.ctx.vertex_array(self.p_main, [(vbo, "3f 3f 3f 1f 1f", "in_pos", "in_nrm", "in_col", "in_ao", "in_emit")])
        vao_s = self.ctx.vertex_array(self.p_shadow, [(vbo, "3f 32x", "in_pos")])
        return Mesh(vbo, vao, vao_s, len(data))

    # ------------------------------------------------------------ targets
    def _ensure(self, w: int, h: int) -> None:
        if self.size == (w, h):
            return
        self.size = (w, h)
        ctx = self.ctx
        self.hdr = ctx.texture((w, h), 4, dtype="f2")
        self.hdr.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.hdr.repeat_x = self.hdr.repeat_y = False
        self.depth = ctx.depth_renderbuffer((w, h))
        self.hdr_fbo = ctx.framebuffer(color_attachments=[self.hdr], depth_attachment=self.depth)
        q = (max(1, w // 4), max(1, h // 4))
        e = (max(1, w // 8), max(1, h // 8))
        self.tex = {}
        self.fbo = {}
        for k, sz in (("q1", q), ("q2", q), ("b1", q), ("b2", q), ("e1", e), ("e2", e), ("rays", q)):
            t = ctx.texture(sz, 4, dtype="f2")
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
            self.tex[k] = t
            self.fbo[k] = ctx.framebuffer(color_attachments=[t])
            # Fresh half-float textures hold garbage (even NaNs); NaN * 0 is still NaN in the final mix.
            self.fbo[k].clear(0.0, 0.0, 0.0, 0.0)

    # ------------------------------------------------------------ frame
    def render(self, target: moderngl.Framebuffer, viewport: tuple, cam: IsoCamera, items: list[DrawItem],
               lt: Lighting, bounds: tuple, dt: float) -> None:
        ctx = self.ctx
        self.time += dt
        vx, vy, w, h = viewport
        w, h = max(1, w), max(1, h)
        self._ensure(w, h)
        aspect = w / h
        vp = cam.view_proj(aspect)

        # Shadow pass from the sun or moon.
        (bx0, by0, bz0), (bx1, by1, bz1) = bounds
        center = np.array([(bx0 + bx1) / 2, (by0 + by1) / 2, (bz0 + bz1) / 2])
        radius = float(np.linalg.norm(np.array([bx1 - bx0, by1 - by0, bz1 - bz0]))) / 2 + 4
        sdir = np.asarray(lt.sun_dir, dtype=np.float64)
        sdir /= np.linalg.norm(sdir)
        up = (0.0, 1.0, 0.0) if abs(sdir[1]) < 0.95 else (1.0, 0.0, 0.0)
        lview = look_at(center + sdir * radius * 2, center, up)
        lproj = ortho(-radius, radius, -radius, radius, 0.1, radius * 4)
        lvp = lproj @ lview
        self.shadow_fbo.use()
        self.shadow_fbo.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE | moderngl.BLEND)
        if self.quality["shadows"]:
            _write(self.p_shadow, "uLightVP", gl(lvp))
            for it in items:
                if it.shadow and it.mesh and it.alpha > 0.35:
                    _write(self.p_shadow, "uModel", gl(it.model))
                    it.mesh.vao_shadow.render(moderngl.TRIANGLES, vertices=it.mesh.count)

        # Lit pass into HDR.
        self.hdr_fbo.use()
        self.hdr_fbo.clear(0, 0, 0, 1, depth=1.0)
        ctx.viewport = (0, 0, w, h)
        ctx.disable(moderngl.DEPTH_TEST)
        ps = self.p_sky
        _set(ps, "uTop", tuple(lt.sky_top))
        _set(ps, "uHorizon", tuple(lt.sky_horizon))
        _set(ps, "uBottom", tuple(lt.sky_bottom))
        _set(ps, "uStars", float(lt.stars))
        _set(ps, "uTime", self.time)
        _set(ps, "uSun", tuple(lt.sun_screen))
        _set(ps, "uSunCol", tuple(lt.sun_col))
        _set(ps, "uSunVis", float(lt.sun_vis))
        self.sky_vao.render(moderngl.TRIANGLE_STRIP)
        ctx.enable(moderngl.DEPTH_TEST)
        pm = self.p_main
        _write(pm, "uVP", gl(vp))
        _write(pm, "uLightVP", gl(lvp))
        self.shadow_tex.use(location=0)
        _set(pm, "uShadow", 0)
        _set(pm, "uSunDir", tuple(float(v) for v in sdir))
        _set(pm, "uSunCol", tuple(lt.sun_col))
        _set(pm, "uSkyAmb", tuple(lt.sky_amb))
        _set(pm, "uGroundAmb", tuple(lt.ground_amb))
        lights = lt.lights[:glsl.MAX_LIGHTS]
        lp = np.zeros((glsl.MAX_LIGHTS, 4), dtype="f4")
        lc = np.zeros((glsl.MAX_LIGHTS, 4), dtype="f4")
        for i, L in enumerate(lights):
            lp[i] = L[0:4]
            lc[i] = L[4:8]
        _write(pm, "uLP", lp.tobytes())
        _write(pm, "uLC", lc.tobytes())
        _set(pm, "uNL", len(lights))
        occ = np.zeros((glsl.MAX_OCC, 4), dtype="f4")
        for i, o in enumerate(lt.occluders[:glsl.MAX_OCC]):
            occ[i] = o
        _write(pm, "uOcc", occ.tobytes())
        _set(pm, "uNOcc", min(len(lt.occluders), glsl.MAX_OCC))
        _set(pm, "uEmitGain", float(lt.emit_gain))
        _set(pm, "uFogCol", tuple(lt.fog_col))
        _set(pm, "uMist", float(lt.mist))
        _set(pm, "uMistBase", float(lt.mist_base))
        _set(pm, "uWind", float(lt.wind))
        _set(pm, "uEye", tuple(float(v) for v in -cam.forward()))
        _set(pm, "uSkyTop", tuple(lt.sky_top))
        _set(pm, "uSkyHorizon", tuple(lt.sky_horizon))
        _set(pm, "uTime", self.time)
        _set(pm, "uAlpha", 1.0)
        _set(pm, "uCore", tuple(float(v) for v in lt.core))
        _set(pm, "uHaze", tuple(lt.haze_col))
        _set(pm, "uHazeAmt", float(lt.haze))
        _set(pm, "uRingOn", 1.0)
        for it in items:
            if not it.visible or not it.mesh:
                continue
            _write(pm, "uModel", gl(it.model))
            _set(pm, "uTint", float(it.tint))
            _set(pm, "uTintCol", tuple(it.tint_col))
            _set(pm, "uAlpha", float(it.alpha))
            _set(pm, "uEmitScale", float(it.emit_scale))
            _set(pm, "uRim", float(it.rim + lt.rim))
            it.mesh.vao.render(moderngl.TRIANGLES, vertices=it.mesh.count)
        ctx.disable(moderngl.DEPTH_TEST)

        # Post-processing.
        qw, qh = self.tex["q1"].size
        ew, eh = self.tex["e1"].size

        def run(name, fbo, size):
            fbo.use()
            ctx.viewport = (0, 0, size[0], size[1])
            self.post_vaos[name].render(moderngl.TRIANGLES, vertices=3)

        pd = self.p_down
        self.hdr.use(0)
        _set(pd, "uSrc", 0)
        _set(pd, "uTexel", (1 / w, 1 / h))
        _set(pd, "uThreshold", -1.0)
        _set(pd, "uKnee", 0.5)
        run("down", self.fbo["q1"], (qw, qh))
        self._blur("q1", "q2", (qw, qh), 2)
        if not self.quality["bloom"] and self._bloom_dirty:
            for k in ("b1", "b2", "e1", "e2"):
                self.fbo[k].clear(0.0, 0.0, 0.0, 0.0)
            self._bloom_dirty = False
        if self.quality["bloom"]:
            self._bloom_dirty = True
            self.hdr.use(0)
            _set(pd, "uThreshold", 1.0)
            _set(pd, "uKnee", 0.5)
            run("down", self.fbo["b1"], (qw, qh))
            self._blur("b1", "b2", (qw, qh), 2)
            self.tex["b1"].use(0)
            _set(pd, "uTexel", (1 / qw, 1 / qh))
            _set(pd, "uThreshold", -1.0)
            run("down", self.fbo["e1"], (ew, eh))
            self._blur("e1", "e2", (ew, eh), 3)
        rays_on = self.quality["rays"] and lt.rays > 0.01
        if not rays_on and self._rays_dirty:
            self.fbo["rays"].clear(0.0, 0.0, 0.0, 0.0)
            self._rays_dirty = False
        if rays_on:
            self._rays_dirty = True
            pr = self.p_rays
            self.tex["b1"].use(0)
            _set(pr, "uSrc", 0)
            _set(pr, "uOrigin", tuple(lt.ray_origin))
            _set(pr, "uDecay", 0.965)
            _set(pr, "uDensity", 0.9)
            run("rays", self.fbo["rays"], (qw, qh))
        target.use()
        ctx.viewport = (vx, vy, w, h)
        pf = self.p_final
        for i, t in enumerate((self.hdr, self.tex["q1"], self.tex["b1"], self.tex["e1"], self.tex["rays"])):
            t.use(i)
        for i, n in enumerate(("uScene", "uSceneBlur", "uBloom", "uBloomWide", "uRays")):
            pf[n].value = i
        vals = {"uRes": (float(w), float(h)), "uTime": self.time, "uExposure": lt.exposure,
                "uBloomStr": lt.bloom if self.quality["bloom"] else 0.0, "uRayStr": lt.rays if rays_on else 0.0,
                "uRayColor": tuple(lt.ray_color), "uDream": lt.dream, "uDof": lt.dof if self.quality["dof"] else 0.0,
                "uFocusY": lt.focus_y, "uFocusHalf": lt.focus_half, "uTemp": lt.temp, "uSat": lt.sat,
                "uContrast": lt.contrast, "uVignette": lt.vignette, "uCA": lt.ca,
                "uGrain": lt.grain if self.quality["grain"] else 0.0, "uFade": lt.fade, "uFlash": lt.flash,
                "uDesat": lt.desat, "uRingBlur": lt.ring_blur}
        for k, v in vals.items():
            if k in pf:
                pf[k].value = v
        self.post_vaos["final"].render(moderngl.TRIANGLES, vertices=3)
        self.last_vp = vp
        self.last_viewport = (vx, vy, w, h)

    def _blur(self, a: str, b: str, size: tuple, iters: int) -> None:
        pb = self.p_blur
        _set(pb, "uSrc", 0)
        for _ in range(iters):
            self.tex[a].use(0)
            _set(pb, "uDir", (1 / size[0], 0.0))
            self.fbo[b].use()
            self.ctx.viewport = (0, 0, size[0], size[1])
            self.post_vaos["blur"].render(moderngl.TRIANGLES, vertices=3)
            self.tex[b].use(0)
            _set(pb, "uDir", (0.0, 1 / size[1]))
            self.fbo[a].use()
            self.post_vaos["blur"].render(moderngl.TRIANGLES, vertices=3)


def project(vp: np.ndarray, p) -> tuple[float, float, float]:
    """World point -> normalised device coords (x, y in -1..1, depth)."""
    v = vp @ np.array([p[0], p[1], p[2], 1.0])
    return v[0] / v[3], v[1] / v[3], v[2] / v[3]
