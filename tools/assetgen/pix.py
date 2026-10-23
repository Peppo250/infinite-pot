"""Pixel-art toolkit: canvases, hue-shifted ramps, dithering, noise, outlines.

Everything is drawn without anti-aliasing onto RGBA numpy arrays, then
saved as PNG. Colours come from ramps that shift hue toward violet in
shadow and toward gold in light, which is what makes pixel art glow.
"""
from __future__ import annotations

import colorsys
import math
import random
from typing import Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw

RGBA = tuple[int, int, int, int]

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0 + 1 / 32
BAYER8 = None


def _bayer8() -> np.ndarray:
    b = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
                  [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
                  [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                  [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]], dtype=np.float32)
    return b / 64.0 + 1 / 128


BAYER8 = _bayer8()


# ---------------------------------------------------------------- colour
def hx(h: str, a: int = 255) -> RGBA:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def mix(c1: Sequence[int], c2: Sequence[int], t: float) -> RGBA:
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3)) + (c1[3] if len(c1) > 3 else 255,)


def shade(c: Sequence[int], amount: float) -> RGBA:
    """amount < 0 darkens toward cool violet; > 0 lightens toward warm gold."""
    r, g, b = [v / 255.0 for v in c[:3]]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if amount < 0:
        t = -amount
        target_h = 0.72  # violet-blue
        dh = ((target_h - h + 0.5) % 1.0) - 0.5
        h = (h + dh * 0.18 * t) % 1.0
        l = l * (1 - 0.55 * t)
        s = min(1.0, s * (1 + 0.25 * t))
    else:
        t = amount
        target_h = 0.13  # warm gold
        dh = ((target_h - h + 0.5) % 1.0) - 0.5
        h = (h + dh * 0.12 * t) % 1.0
        l = l + (1 - l) * 0.55 * t
        s = s * (1 - 0.15 * t)
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (int(r * 255), int(g * 255), int(b * 255), c[3] if len(c) > 3 else 255)


def ramp(base: str | Sequence[int], n: int = 5, spread: float = 0.75) -> list[RGBA]:
    """Dark -> light ramp around a base colour (base sits in the middle)."""
    c = hx(base) if isinstance(base, str) else tuple(base)
    if len(c) == 3:
        c = c + (255,)
    mid = (n - 1) / 2
    return [shade(c, (i - mid) / mid * spread) if i != mid else c for i in range(n)]


def alpha(c: Sequence[int], a: int) -> RGBA:
    return (c[0], c[1], c[2], a)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w: int, h: int, fill: Sequence[int] = (0, 0, 0, 0)) -> None:
        self.w, self.h = w, h
        self.a = np.zeros((h, w, 4), dtype=np.uint8)
        self.a[:, :] = fill

    # -- primitives (PIL for shapes, no anti-aliasing)
    def _draw(self) -> tuple[Image.Image, ImageDraw.ImageDraw]:
        img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        return img, ImageDraw.Draw(img)

    def _stamp(self, img: Image.Image) -> None:
        src = np.asarray(img, dtype=np.uint8)
        self.blend_array(src, 0, 0)

    def rect(self, x: int, y: int, w: int, h: int, c: Sequence[int]) -> None:
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        if len(c) > 3 and c[3] < 255:
            patch = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
            patch[:, :] = c
            self.blend_array(patch, x0, y0)
        else:
            self.a[y0:y1, x0:x1] = tuple(c[:3]) + (255,)

    def px(self, x: int, y: int, c: Sequence[int]) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            if len(c) > 3 and c[3] < 255:
                self.rect(x, y, 1, 1, c)
            else:
                self.a[y, x] = tuple(c[:3]) + (255,)

    def _box(self, xs: Sequence[float], ys: Sequence[float], pad: int = 2):
        """A small PIL canvas covering only the shape's bounding box."""
        bx0 = max(0, int(min(xs)) - pad)
        by0 = max(0, int(min(ys)) - pad)
        bx1 = min(self.w, int(max(xs)) + pad + 1)
        by1 = min(self.h, int(max(ys)) + pad + 1)
        if bx1 <= bx0 or by1 <= by0:
            return None
        img = Image.new("RGBA", (bx1 - bx0, by1 - by0), (0, 0, 0, 0))
        return img, ImageDraw.Draw(img), bx0, by0

    def _stamp_at(self, img: Image.Image, x: int, y: int) -> None:
        self.blend_array(np.asarray(img, dtype=np.uint8), x, y)

    def poly(self, pts: Iterable[tuple[float, float]], c: Sequence[int], outline: Sequence[int] | None = None) -> None:
        pts = [(int(round(x)), int(round(y))) for x, y in pts]
        box = self._box([p[0] for p in pts], [p[1] for p in pts])
        if not box:
            return
        img, d, ox, oy = box
        d.polygon([(x - ox, y - oy) for x, y in pts], fill=tuple(c), outline=tuple(outline) if outline else None)
        self._stamp_at(img, ox, oy)

    def ellipse(self, x0: float, y0: float, x1: float, y1: float, c: Sequence[int], outline: Sequence[int] | None = None) -> None:
        box = self._box([x0, x1], [y0, y1])
        if not box:
            return
        img, d, ox, oy = box
        d.ellipse([int(x0) - ox, int(y0) - oy, int(x1) - ox, int(y1) - oy], fill=tuple(c), outline=tuple(outline) if outline else None)
        self._stamp_at(img, ox, oy)

    def line(self, x0: float, y0: float, x1: float, y1: float, c: Sequence[int], width: int = 1) -> None:
        box = self._box([x0, x1], [y0, y1], pad=width + 1)
        if not box:
            return
        img, d, ox, oy = box
        d.line([int(x0) - ox, int(y0) - oy, int(x1) - ox, int(y1) - oy], fill=tuple(c), width=width)
        self._stamp_at(img, ox, oy)

    def arc(self, x0, y0, x1, y1, start, end, c, width=1) -> None:
        box = self._box([x0, x1], [y0, y1], pad=width + 1)
        if not box:
            return
        img, d, ox, oy = box
        d.arc([int(x0) - ox, int(y0) - oy, int(x1) - ox, int(y1) - oy], start, end, fill=tuple(c), width=width)
        self._stamp_at(img, ox, oy)

    # -- compositing
    def blend_array(self, src: np.ndarray, x: int, y: int) -> None:
        h, w = src.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        s = src[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
        d = self.a[y0:y1, x0:x1].astype(np.float32)
        sa = s[..., 3:4] / 255.0
        da = d[..., 3:4] / 255.0
        oa = sa + da * (1 - sa)
        rgb = np.where(oa > 0, (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6), 0)
        out = np.concatenate([rgb, oa * 255.0], axis=-1)
        self.a[y0:y1, x0:x1] = np.clip(out + 0.5, 0, 255).astype(np.uint8)

    def blit(self, other: "Canvas", x: int, y: int, flip: bool = False) -> None:
        src = other.a[:, ::-1] if flip else other.a
        self.blend_array(src, x, y)

    def copy(self) -> "Canvas":
        c = Canvas(self.w, self.h)
        c.a = self.a.copy()
        return c

    def crop(self, x: int, y: int, w: int, h: int) -> "Canvas":
        c = Canvas(w, h)
        c.a = self.a[y:y + h, x:x + w].copy()
        return c

    def mask(self) -> np.ndarray:
        return self.a[..., 3] > 0

    # -- effects
    def outline(self, c: Sequence[int], diagonal: bool = False, only_outside: bool = True) -> None:
        m = self.mask()
        grow = np.zeros_like(m)
        grow[1:, :] |= m[:-1, :]
        grow[:-1, :] |= m[1:, :]
        grow[:, 1:] |= m[:, :-1]
        grow[:, :-1] |= m[:, 1:]
        if diagonal:
            grow[1:, 1:] |= m[:-1, :-1]
            grow[:-1, :-1] |= m[1:, 1:]
            grow[1:, :-1] |= m[:-1, 1:]
            grow[:-1, 1:] |= m[1:, :-1]
        edge = grow & ~m
        self.a[edge] = tuple(c[:3]) + (255,)

    def inner_edge(self) -> np.ndarray:
        """Pixels of the shape that touch transparency."""
        m = self.mask()
        inner = np.zeros_like(m)
        inner[1:, :] |= ~m[:-1, :]
        inner[:-1, :] |= ~m[1:, :]
        inner[:, 1:] |= ~m[:, :-1]
        inner[:, :-1] |= ~m[:, 1:]
        return inner & m

    def recolor_where(self, sel: np.ndarray, c: Sequence[int]) -> None:
        self.a[sel] = tuple(c[:3]) + (self.a[sel][..., 3].mean() if False else 255,)

    def save(self, path: str) -> None:
        Image.fromarray(self.a, "RGBA").save(path)

    def to_image(self) -> Image.Image:
        return Image.fromarray(self.a, "RGBA")


# ---------------------------------------------------------------- noise & texture
def value_noise(w: int, h: int, scale: float, seed: int, octaves: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), dtype=np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        s = scale / (2 ** o)
        gw, gh = int(w / s) + 3, int(h / s) + 3
        grid = rng.random((gh, gw)).astype(np.float32)
        ys = np.arange(h) / s
        xs = np.arange(w) / s
        y0 = np.floor(ys).astype(int)
        x0 = np.floor(xs).astype(int)
        fy = (ys - y0)[:, None]
        fx = (xs - x0)[None, :]
        fy = fy * fy * (3 - 2 * fy)
        fx = fx * fx * (3 - 2 * fx)
        a = grid[y0][:, x0]
        b = grid[y0][:, x0 + 1]
        c = grid[y0 + 1][:, x0]
        d = grid[y0 + 1][:, x0 + 1]
        v = a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy
        out += v * amp
        total += amp
        amp *= 0.5
    return out / total


def dither_levels(v: np.ndarray, levels: int, x0: int = 0, y0: int = 0, matrix: np.ndarray = BAYER4,
                  band: float = 1.0) -> np.ndarray:
    """Quantise v in [0,1] to integer levels [0, levels-1] with ordered dithering.

    band < 1 confines dithering to a narrow strip around each tone boundary,
    giving clean cel-shaded areas with soft, patterned transitions.
    """
    h, w = v.shape
    n = matrix.shape[0]
    ty = (np.arange(h)[:, None] + y0) % n
    tx = (np.arange(w)[None, :] + x0) % n
    thr = 0.5 + (matrix[ty, tx] - 0.5) * band
    scaled = np.clip(v, 0, 1) * (levels - 1)
    base = np.floor(scaled)
    frac = scaled - base
    return np.clip(base + (frac > thr), 0, levels - 1).astype(int)


def paint_levels(cv: Canvas, region: np.ndarray, levels: np.ndarray, palette: Sequence[Sequence[int]], x: int = 0, y: int = 0) -> None:
    """Paint palette[levels] into cv where region is True (arrays sized like the region box at x,y)."""
    h, w = region.shape
    pal = np.array([tuple(p[:3]) + (255,) for p in palette], dtype=np.uint8)
    block = cv.a[y:y + h, x:x + w]
    sub_region = region[:block.shape[0], :block.shape[1]]
    sub_levels = levels[:block.shape[0], :block.shape[1]]
    block[sub_region] = pal[sub_levels[sub_region]]


def gradient_fill(cv: Canvas, x: int, y: int, w: int, h: int, palette: Sequence[Sequence[int]], vertical: bool = True,
                  reverse: bool = False, mask: np.ndarray | None = None, matrix: np.ndarray = BAYER4) -> None:
    if vertical:
        v = np.linspace(0, 1, h)[:, None].repeat(w, 1)
    else:
        v = np.linspace(0, 1, w)[None, :].repeat(h, 0)
    if reverse:
        v = 1 - v
    lv = dither_levels(v, len(palette), x, y, matrix)
    region = mask if mask is not None else np.ones((h, w), dtype=bool)
    paint_levels(cv, region, lv, palette, x, y)


def rng(seed: int) -> random.Random:
    return random.Random(seed)


def sprite_from_mask(mask: np.ndarray, palette: Sequence[Sequence[int]], light: np.ndarray) -> Canvas:
    """Shade a mask with a light field (0..1) using a ramp and dithering."""
    h, w = mask.shape
    cv = Canvas(w, h)
    lv = dither_levels(light, len(palette))
    paint_levels(cv, mask, lv, palette)
    return cv


def sphere_light(w: int, h: int, cx: float, cy: float, rx: float, ry: float, lx: float = -0.6, ly: float = -0.7) -> np.ndarray:
    """Lambert shading of an ellipsoid lit from (lx, ly, lz)."""
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xs + 0.5 - cx) / max(rx, 1e-3)
    ny = (ys + 0.5 - cy) / max(ry, 1e-3)
    nz2 = 1 - nx * nx - ny * ny
    nz = np.sqrt(np.clip(nz2, 0, 1))
    lz = 0.6
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    d = (nx * lx + ny * ly + nz * lz) / ln
    return np.clip(0.5 + 0.6 * d, 0, 1)


def cylinder_light(w: int, h: int, cx: float, rx: float, lx: float = -0.6) -> np.ndarray:
    xs = np.arange(w, dtype=np.float32)[None, :].repeat(h, 0)
    nx = np.clip((xs + 0.5 - cx) / max(rx, 1e-3), -1, 1)
    nz = np.sqrt(1 - nx * nx)
    d = nx * lx + nz * 0.7
    return np.clip(0.45 + 0.55 * d, 0, 1)


def save_json(path: str, data) -> None:
    import json
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
