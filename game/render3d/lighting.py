"""Time of day -> the voxel renderer's Lighting.

The sun sweeps across the front of the diorama (so faces toward the camera
are lit at noon and shadows fall onto the far walls), rising behind-left and
setting behind-right so dawn and dusk are backlit, with rays.
"""
from __future__ import annotations

import math

import numpy as np

from ..core import clock
from ..render.timeofday import Env
from .engine import IsoCamera, Lighting, project


def _hex(c: str) -> tuple[float, float, float]:
    c = c.lstrip("#")
    return int(c[0:2], 16) / 255, int(c[2:4], 16) / 255, int(c[4:6], 16) / 255


def _lin(c) -> tuple:
    return tuple(float(v) ** 2.2 for v in c)


def gate(when: str, env: Env) -> float:
    """How strongly a light tagged `when` shines right now."""
    if when == "always":
        return 1.0
    if when == "night":
        return max(0.0, min(1.0, (env.night - 0.15) / 0.5))
    if when == "day":
        return env.daylight
    if when == "dusk":   # lamps: lit from golden hour through the night
        return max(0.0, min(1.0, max(env.golden * 0.8, (env.night - 0.05) / 0.4)))
    return 1.0


def sun_direction(env: Env, day: int) -> tuple[np.ndarray, float]:
    """Direction toward the sun (or moon) and how strong that light is (0..1)."""
    rise, sset = clock.sun_times(day)
    h = env.hour
    if rise <= h <= sset:
        sp = (h - rise) / max(0.1, sset - rise)
        strength = 1.0
    else:
        # The moon takes over, on the same kind of arc through the night.
        span = 24 - (sset - rise)
        sp = ((h - sset) % 24) / max(0.1, span)
        strength = -1.0
    theta = math.radians(160 - sp * 230)
    elev = math.radians(5 + 55 * math.sin(max(0.0, min(1.0, sp)) * math.pi))
    d = np.array([math.cos(theta) * math.cos(elev), math.sin(elev), math.sin(theta) * math.cos(elev)])
    return d / np.linalg.norm(d), strength


def build(env: Env, meta: dict, day: int, t: float, cam: IsoCamera, aspect: float, req, pot_warmth: float = 1.0,
          weather: str = "Clear") -> Lighting:
    interior = bool(meta.get("ambient", {}).get("interior", meta.get("kind") == "interior"))
    lt = Lighting()
    sdir, kind = sun_direction(env, day)
    cloud = env.cloud_cover
    sky_top, horizon = _lin(env.sky_top), _lin(env.sky_horizon)
    amb = _lin(env.ambient)
    lt.sky_top, lt.sky_horizon = sky_top, horizon
    lt.sky_bottom = tuple(c * 0.55 for c in horizon)
    lt.sun_dir = tuple(sdir)
    if kind > 0:
        sun = _lin(env.sun_color)
        k = env.daylight * (1 - cloud * 0.72)
        lt.sun_col = tuple(c * 2.6 * k for c in sun)
    else:
        k = env.night * (1 - cloud * 0.6)
        lt.sun_col = (0.10 * k, 0.13 * k, 0.24 * k)
    if interior:
        warm = meta.get("ambient", {}).get("warmth", 0.6)
        base = (0.10 + 0.05 * warm, 0.075 + 0.03 * warm, 0.07)
        day_bleed = tuple(c * 0.32 * env.daylight for c in horizon)
        lt.sky_amb = tuple(base[i] + day_bleed[i] for i in range(3))
        lt.ground_amb = tuple(c * 0.6 for c in lt.sky_amb)
        lt.sun_col = tuple(c * 1.15 for c in lt.sun_col)
        lt.mist = 0.0
    else:
        lt.sky_amb = tuple(0.18 * horizon[i] + 0.32 * amb[i] for i in range(3))
        lt.ground_amb = tuple(c * 0.55 for c in (amb[0] * 0.5, amb[1] * 0.42, amb[2] * 0.36))
        fx = meta.get("fx", {})
        lt.mist = (env.fog * 1.4 + 0.22 * env.night + 0.12 * env.golden) * fx.get("mist", 1.0)
        lt.mist_base = float(meta.get("ground", 4)) - 3
    fog = _lin(env.fog_color)
    lt.fog_col = tuple(c * (0.55 if not interior else 0.3) for c in fog)
    lt.stars = env.star_alpha if not interior else 0.0
    lt.wind = 0.6 + (1.4 if weather in ("Rain", "Storm") else 0.0) + 0.3 * math.sin(t * 0.21)

    # Sun disc and rays: only when it sits behind the diorama (it then glows in the sky).
    vp = cam.view_proj(aspect)
    far = np.asarray(cam.target) + sdir * 400.0
    sx, sy, _ = project(vp, far)
    lt.sun_screen = (sx * 0.5 + 0.5, sy * 0.5 + 0.5)
    behind = float(np.dot(sdir, cam.forward()))
    vis = env.sun_visible if kind > 0 else 0.0
    lt.sun_vis = vis * max(0.0, min(1.0, behind * 3 + 0.4)) * 0.8
    if not interior and lt.sun_vis > 0.05:
        lt.ray_origin = lt.sun_screen
        lt.ray_color = tuple(min(1.0, c * 1.1) for c in env.sun_color)
        lt.rays = 0.55 * env.rays * max(0.3, lt.sun_vis)
    elif interior and env.daylight > 0.2:
        win = next((L for L in meta.get("lights", []) if L.get("kind") == "window"), None)
        if win:
            wx, wy, _ = project(vp, (win["x"], win["y"], win["z"]))
            lt.ray_origin = (wx * 0.5 + 0.5, wy * 0.5 + 0.5)
            lt.ray_color = (1.0, 0.92, 0.78)
            lt.rays = 0.35 * env.daylight * (1 - cloud * 0.6)

    # Point lights.
    out = []
    for i, L in enumerate(meta.get("lights", [])):
        r = L.get("requires")
        if r and not req(r):
            continue
        gt = gate(L.get("when", "always"), env)
        if gt <= 0.01:
            continue
        col = _hex(L["color"])
        inten = L["i"] * gt
        fl = L.get("flicker", 0.0)
        if fl:
            n = 0.5 + 0.5 * math.sin(t * 13.1 + i * 2.7) * math.sin(t * 5.3 + i * 1.3) + 0.15 * math.sin(t * 31 + i)
            inten *= 1.0 - fl * 0.45 + fl * 0.45 * n
        rad = L["r"] * (1.0 + 0.03 * fl * math.sin(t * 9 + i))
        y = L["y"]
        if L.get("tag") == "pot":
            w = pot_warmth
            col = (0.55 + 0.45 * w, 0.62 + 0.12 * w, 0.95 - 0.55 * w)
            inten *= 0.5 + 0.7 * w
            rad *= 0.8 + 0.4 * w
        if L.get("kind") == "window":
            col = tuple(0.5 * c + 0.5 * h for c, h in zip(col, env.sky_horizon))
            inten *= (1 - cloud * 0.5)
        if interior and L.get("when") in ("dusk", "night"):
            pass
        out.append((L["x"], y, L["z"], rad, col[0], col[1], col[2], inten))
    out.sort(key=lambda L: -L[7] * L[3])
    lt.lights = out

    # Grading.
    lt.bloom = env.bloom * 0.9
    lt.dream = env.dream
    lt.exposure = env.exposure * (1.1 if interior else 1.0)
    lt.temp = env.temperature
    lt.sat = env.saturation
    lt.contrast = env.contrast
    lt.vignette = env.vignette
    lt.emit_gain = 1.4 + 0.6 * env.night
    fx = meta.get("fx", {})
    lt.dof = fx.get("dof", 0.45)
    lt.focus_y = fx.get("focus_y", 0.5)
    lt.focus_half = fx.get("focus_half", 0.28)
    lt.rim = 0.0
    # Beyond the diorama the world softens: hazed toward the horizon and blurred in the post pass.
    sx, _, sz = meta.get("size", (100, 50, 100))
    lt.core = (0.0, 0.0, float(sx), float(sz))
    hz = tuple(0.75 * horizon[i] + 0.25 * fog[i] for i in range(3))
    lt.haze_col = tuple(c * (0.9 if not interior else 0.8) for c in hz)
    lt.haze = 0.9
    lt.ring_blur = float(fx.get("ring_blur", 0.85))
    if meta.get("backdrop"):
        # A place shown as a model on a table (the map): the room around it is dark and warm.
        bd = _lin(_hex(meta["backdrop"]))
        lt.sky_top = tuple(c * 0.7 for c in bd)
        lt.sky_horizon = tuple(c * 1.25 for c in bd)
        lt.sky_bottom = bd
        lt.haze_col = bd
        lt.stars = 0.0
        lt.rays = 0.0
        lt.sun_vis = 0.0
    return lt
