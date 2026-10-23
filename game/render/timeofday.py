"""The light of the day: ambient colour, sky gradient, sun, fog and grading.

All colours are linear-ish floats in 0..1. Keyframes are blended by hour,
then modified by weather and by whether we are indoors.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core import clock


def _hex(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)


def _lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))


@dataclass
class Env:
    hour: float
    daylight: float              # 0 night .. 1 day
    ambient: tuple               # rgb multiplier for albedo
    sky_top: tuple
    sky_horizon: tuple
    sun_color: tuple
    sun_pos: tuple               # (x, y) in virtual pixels, may be off-screen
    sun_visible: float
    moon_pos: tuple
    fog_color: tuple
    fog: float
    night: float                 # 1 - daylight, smoothed
    golden: float                # 0..1 strength of golden-hour/dawn warmth
    bloom: float
    dream: float                 # Orton glow strength
    exposure: float
    temperature: float           # -1 cool .. +1 warm
    saturation: float
    contrast: float
    vignette: float
    rays: float
    star_alpha: float
    cloud_cover: float
    rain: float
    snow: float
    lightning: float = 0.0
    weather: str = "Clear"
    season: str = "Spring"
    extra: dict = field(default_factory=dict)


# (hour, sky_top, horizon, ambient, sun_color, golden)
KEYS = [
    (0.0, "#070a1c", "#1a2140", "#1c2448", "#000000", 0.0),
    (4.5, "#0a0e24", "#222a4c", "#1e2650", "#000000", 0.0),
    (5.6, "#262a5a", "#8a6a8a", "#5a5070", "#ff9a6a", 0.6),
    (6.4, "#4a5c9a", "#f2a882", "#b49090", "#ffb07a", 1.0),
    (7.5, "#5d8ccf", "#cfe0e8", "#e2d8cc", "#fff0d0", 0.35),
    (12.0, "#4c86d6", "#d2e8f6", "#fffaf0", "#fffef6", 0.0),
    (16.5, "#5585cc", "#dcdcd0", "#fff2dc", "#fff0d0", 0.15),
    (18.2, "#6a76b8", "#ffb47a", "#ffd2a0", "#ffb060", 1.0),
    (19.3, "#3c3a7a", "#e07a6a", "#a07a8e", "#ff7a5a", 0.8),
    (20.3, "#1a1c46", "#4a3a6a", "#3c3a6a", "#000000", 0.2),
    (21.5, "#0a0e26", "#1e2444", "#202852", "#000000", 0.0),
    (24.0, "#070a1c", "#1a2140", "#1c2448", "#000000", 0.0),
]


def _season_shift(hour: float, season: str) -> float:
    """Shift the keyframe clock so sunrise/sunset follow the season."""
    rise, sset = {"Spring": (6.0, 19.5), "Summer": (5.25, 21.0), "Autumn": (6.5, 18.75), "Winter": (7.5, 17.0)}[season]
    # Map real hour to the canonical day where sunrise=6.4 and sunset=19.3.
    if hour < rise:
        return hour * 6.4 / max(rise, 0.1)
    if hour > sset:
        return 19.3 + (hour - sset) * (24 - 19.3) / max(24 - sset, 0.1)
    return 6.4 + (hour - rise) * (19.3 - 6.4) / (sset - rise)


def compute(minute: float, day: int, weather: str, interior: bool) -> Env:
    hour = (minute / 60.0) % 24
    season = clock.season(day)
    ch = _season_shift(hour, season)
    for i in range(len(KEYS) - 1):
        if KEYS[i][0] <= ch <= KEYS[i + 1][0]:
            a, b = KEYS[i], KEYS[i + 1]
            break
    else:
        a, b = KEYS[-2], KEYS[-1]
    t = (ch - a[0]) / max(1e-6, b[0] - a[0])
    t = t * t * (3 - 2 * t)
    sky_top = _lerp(_hex(a[1]), _hex(b[1]), t)
    horizon = _lerp(_hex(a[2]), _hex(b[2]), t)
    ambient = _lerp(_hex(a[3]), _hex(b[3]), t)
    sun_col = _lerp(_hex(a[4]), _hex(b[4]), t)
    golden = a[5] + (b[5] - a[5]) * t
    daylight = clock.daylight(minute % 1440, day)

    # Sun path: rises bottom-left, arcs over, sets bottom-right.
    rise, sset = clock.sun_times(day)
    sp = (hour - rise) / max(0.1, sset - rise)
    # The sun crosses the sky and sets over the valley, inside the frame.
    sun_x = 40 + sp * 360
    sun_y = 148 - math.sin(min(max(sp, -0.1), 1.1) * math.pi) * 150
    sun_vis = max(0.0, min(1.0, math.sin(min(max(sp, 0), 1) * math.pi) * 3)) if 0 <= sp <= 1 else 0.0
    mp = ((hour - sset) % 24) / max(0.1, (24 - (sset - rise)))
    moon_x = -20 + mp * 520
    moon_y = 140 - math.sin(min(max(mp, 0), 1) * math.pi) * 110

    night = 1.0 - daylight
    cloud = {"Clear": 0.15, "Cloudy": 0.75, "Rain": 0.9, "Storm": 1.0, "Fog": 0.5, "Snow": 0.85}[weather]
    rain = {"Rain": 1.0, "Storm": 1.6}.get(weather, 0.0)
    snow = 1.0 if weather == "Snow" else 0.0
    fog = {"Fog": 0.65, "Rain": 0.25, "Storm": 0.3, "Snow": 0.3}.get(weather, 0.04)
    # Overcast flattens and cools the light.
    if weather in ("Cloudy", "Rain", "Storm", "Fog", "Snow"):
        grey = sum(horizon) / 3
        k = {"Cloudy": 0.45, "Rain": 0.65, "Storm": 0.8, "Fog": 0.6, "Snow": 0.5}[weather]
        horizon = _lerp(horizon, (grey * 0.95, grey, grey * 1.08), k)
        gt = sum(sky_top) / 3
        sky_top = _lerp(sky_top, (gt * 0.85, gt * 0.9, gt * 1.0), k)
        dim = {"Cloudy": 0.85, "Rain": 0.7, "Storm": 0.55, "Fog": 0.8, "Snow": 0.95}[weather]
        ambient = tuple(c * dim for c in _lerp(ambient, (sum(ambient) / 3,) * 3, k * 0.6))
        golden *= 1 - k * 0.7
        sun_vis *= 1 - k * 0.9
    fog_col = _lerp(horizon, (0.8, 0.82, 0.88), 0.3)

    if interior:
        # Indoors: warm base light plus a little daylight bleeding through windows.
        base = (0.15, 0.12, 0.13)
        bleed = tuple(c * 0.3 * daylight for c in ambient)
        ambient = tuple(base[i] * (0.6 + 0.4 * daylight) + bleed[i] for i in range(3))
        fog *= 0.25

    bloom = 0.45 + 0.4 * night + 0.25 * golden
    dream = 0.1 + 0.16 * golden + 0.1 * night - 0.05 * daylight
    exposure = 1.0 + 0.15 * night
    temperature = 0.25 * golden - 0.25 * night + (0.1 if interior else 0.0)
    saturation = 1.06 - 0.1 * night + 0.06 * golden
    contrast = 1.08
    vignette = 0.32 + 0.18 * night
    rays = (0.55 * golden + 0.25 * daylight) * (1 - cloud * 0.7)
    stars = max(0.0, night - cloud * 0.8) if not interior else max(0.0, night - cloud * 0.8)
    return Env(hour=hour, daylight=daylight, ambient=ambient, sky_top=sky_top, sky_horizon=horizon,
               sun_color=sun_col, sun_pos=(sun_x, sun_y), sun_visible=sun_vis, moon_pos=(moon_x, moon_y),
               fog_color=fog_col, fog=fog, night=night, golden=golden, bloom=bloom, dream=dream, exposure=exposure,
               temperature=temperature, saturation=saturation, contrast=contrast, vignette=vignette, rays=rays,
               star_alpha=stars, cloud_cover=cloud, rain=rain, snow=snow, weather=weather, season=season)


def light_gate(when: str, env: Env) -> float:
    """How strongly a light tagged `when` shines right now."""
    if when == "always":
        return 1.0
    if when == "night":
        return max(0.0, min(1.0, (env.night - 0.15) / 0.5))
    if when == "day":
        return env.daylight
    if when == "dusk":
        return env.golden
    return 1.0
