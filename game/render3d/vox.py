"""Voxel modelling: a volume you can carve, fill and texture voxel by voxel.

Every voxel is a texel: materials pick a colour per voxel (plank grain,
mortar lines, moss, grass blades) so surfaces read as pixel textures while
the renderer lights them as real geometry.
"""
from __future__ import annotations

import math
from typing import Callable, Optional

import numpy as np

from .voxmesh import FLAG_FOLIAGE, FLAG_SHADOW_ONLY, FLAG_WATER

Color = tuple[int, int, int]


def hx(h: str) -> Color:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def shade(c: Color, k: float) -> Color:
    """k<0 darkens toward cool violet, k>0 lightens toward warm gold."""
    r, g, b = c
    if k < 0:
        t = -k
        return (int(r * (1 - 0.55 * t) + 20 * t), int(g * (1 - 0.55 * t) + 14 * t), int(b * (1 - 0.45 * t) + 34 * t))
    t = k
    return (int(r + (255 - r) * 0.5 * t), int(g + (240 - g) * 0.45 * t), int(b + (200 - b) * 0.35 * t))


class Vol:
    def __init__(self, sx: int, sy: int, sz: int, seed: int = 0) -> None:
        self.shape = (sx, sy, sz)
        self.solid = np.zeros((sx, sy, sz), dtype=bool)
        self.color = np.zeros((sx, sy, sz, 3), dtype=np.uint8)
        self.emit = np.zeros((sx, sy, sz), dtype=np.uint8)
        self.flags = np.zeros((sx, sy, sz), dtype=np.uint8)
        self.rng = np.random.default_rng(seed)

    # ------------------------------------------------------------ data
    def as_dict(self) -> dict:
        return {"solid": self.solid, "color": self.color, "emit": self.emit, "flags": self.flags}

    def save(self, path: str, **meta) -> None:
        np.savez_compressed(path, solid=self.solid, color=self.color, emit=self.emit, flags=self.flags)

    @classmethod
    def load(cls, path: str) -> "Vol":
        d = np.load(path)
        v = cls(*d["solid"].shape)
        v.solid, v.color, v.emit, v.flags = d["solid"], d["color"], d["emit"], d["flags"]
        return v

    def _sl(self, x0, y0, z0, x1, y1, z1):
        sx, sy, sz = self.shape
        x0, x1 = max(0, int(x0)), min(sx, int(x1))
        y0, y1 = max(0, int(y0)), min(sy, int(y1))
        z0, z1 = max(0, int(z0)), min(sz, int(z1))
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return None
        return (slice(x0, x1), slice(y0, y1), slice(z0, z1)), (x0, y0, z0)

    # ------------------------------------------------------------ painting
    def box(self, x0, y0, z0, x1, y1, z1, mat: "Material | Color", emit: int = 0, flags: int = 0) -> None:
        r = self._sl(x0, y0, z0, x1, y1, z1)
        if not r:
            return
        sl, origin = r
        self.solid[sl] = True
        shp = self.solid[sl].shape
        self.color[sl] = _mat(mat).sample(origin, shp, self.rng)
        self.emit[sl] = emit
        self.flags[sl] = flags

    def clear(self, x0, y0, z0, x1, y1, z1) -> None:
        r = self._sl(x0, y0, z0, x1, y1, z1)
        if r:
            sl, _ = r
            self.solid[sl] = False
            self.emit[sl] = 0
            self.flags[sl] = 0

    def mask_fill(self, mask: np.ndarray, origin: tuple, mat, emit: int = 0, flags: int = 0) -> None:
        """Fill voxels where `mask` (local array) is True, placed at origin."""
        ox, oy, oz = origin
        mx, my, mz = mask.shape
        r = self._sl(ox, oy, oz, ox + mx, oy + my, oz + mz)
        if not r:
            return
        sl, (x0, y0, z0) = r
        sub = mask[x0 - ox:x0 - ox + sl[0].stop - sl[0].start, y0 - oy:y0 - oy + sl[1].stop - sl[1].start,
                   z0 - oz:z0 - oz + sl[2].stop - sl[2].start]
        cols = _mat(mat).sample((x0, y0, z0), sub.shape, self.rng)
        self.solid[sl] |= sub
        self.color[sl][sub] = cols[sub]
        self.emit[sl][sub] = emit
        self.flags[sl][sub] = flags

    def cylinder(self, cx, cz, r, y0, y1, mat, emit=0, flags=0, axis: str = "y") -> None:
        x0, x1 = int(cx - r - 1), int(cx + r + 2)
        z0, z1 = int(cz - r - 1), int(cz + r + 2)
        X, Z = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(z0, z1) + 0.5, indexing="ij")
        disk = (X - cx) ** 2 + (Z - cz) ** 2 <= r * r
        mask = np.repeat(disk[:, None, :], int(y1 - y0), 1)
        self.mask_fill(mask, (x0, int(y0), z0), mat, emit, flags)

    def sphere(self, cx, cy, cz, rx, ry=None, rz=None, mat=(255, 255, 255), emit=0, flags=0) -> None:
        ry = ry or rx
        rz = rz or rx
        x0, y0, z0 = int(cx - rx - 1), int(cy - ry - 1), int(cz - rz - 1)
        X, Y, Z = np.meshgrid(np.arange(x0, int(cx + rx + 2)) + 0.5, np.arange(y0, int(cy + ry + 2)) + 0.5,
                              np.arange(z0, int(cz + rz + 2)) + 0.5, indexing="ij")
        m = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 + ((Z - cz) / rz) ** 2 <= 1
        self.mask_fill(m, (x0, y0, z0), mat, emit, flags)

    def blit(self, other: "Vol", ox: int, oy: int, oz: int, rotate: int = 0) -> None:
        """Paste another volume (rotate in quarter turns about y)."""
        s, c, e, f = other.solid, other.color, other.emit, other.flags
        for _ in range(rotate % 4):
            s, c, e, f = (np.rot90(a, 1, axes=(0, 2)) for a in (s, c, e, f))
        mx, my, mz = s.shape
        r = self._sl(ox, oy, oz, ox + mx, oy + my, oz + mz)
        if not r:
            return
        sl, (x0, y0, z0) = r
        lx = slice(x0 - ox, x0 - ox + sl[0].stop - sl[0].start)
        ly = slice(y0 - oy, y0 - oy + sl[1].stop - sl[1].start)
        lz = slice(z0 - oz, z0 - oz + sl[2].stop - sl[2].start)
        m = s[lx, ly, lz]
        self.solid[sl] |= m
        self.color[sl][m] = c[lx, ly, lz][m]
        self.emit[sl][m] = e[lx, ly, lz][m]
        self.flags[sl][m] = f[lx, ly, lz][m]

    def paint_top(self, mat, y: int, x0=0, z0=0, x1=None, z1=None) -> None:
        """Recolour the existing voxels in one layer."""
        sx, sy, sz = self.shape
        r = self._sl(x0, y, z0, x1 or sx, y + 1, z1 or sz)
        if not r:
            return
        sl, origin = r
        m = self.solid[sl]
        cols = _mat(mat).sample(origin, m.shape, self.rng)
        self.color[sl][m] = cols[m]


# ====================================================================== materials
class Material:
    def __init__(self, fn: Callable[[np.ndarray, np.ndarray, np.ndarray, np.random.Generator], np.ndarray]) -> None:
        self.fn = fn

    def sample(self, origin: tuple, shape: tuple, rng: np.random.Generator) -> np.ndarray:
        X, Y, Z = np.meshgrid(np.arange(shape[0]) + origin[0], np.arange(shape[1]) + origin[1],
                              np.arange(shape[2]) + origin[2], indexing="ij")
        out = self.fn(X, Y, Z, rng)
        return np.clip(out, 0, 255).astype(np.uint8)


def _mat(m) -> Material:
    if isinstance(m, Material):
        return m
    return flat(m, 6)


def _hash(X, Y, Z, s: int = 0) -> np.ndarray:
    h = (X * 73856093) ^ (Y * 19349663) ^ (Z * 83492791) ^ (s * 2654435761 & 0xFFFFFFFF)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def _col(c: Color, shape) -> np.ndarray:
    return np.broadcast_to(np.array(c, dtype=np.float32), shape + (3,)).copy()


def flat(c, jitter: int = 6) -> Material:
    c = hx(c) if isinstance(c, str) else c

    def fn(X, Y, Z, rng):
        base = _col(c, X.shape)
        n = (_hash(X, Y, Z, 1) - 0.5) * 2 * jitter
        return base + n[..., None]
    return Material(fn)


def planks(c="#8a5a38", axis: str = "x", width: int = 3, seed: int = 1) -> Material:
    """Floorboards running along `axis`; seams between boards, staggered end joints, grain."""
    c = hx(c)

    def fn(X, Y, Z, rng):
        across = Z if axis == "x" else X
        along = X if axis == "x" else Z
        board = across // width
        tone = (_hash(board, board * 3, board * 7, seed) - 0.5) * 34
        grain = np.sin(along * 0.9 + board * 2.1) * 6 + (_hash(X, Y, Z, seed + 9) - 0.5) * 10
        col = _col(c, X.shape) + (tone + grain)[..., None]
        seam = (across % width) == 0
        joint = ((along + (_hash(board, 0, 0, seed + 2) * 37).astype(int)) % 23) == 0
        col[seam | joint] *= 0.68
        return col
    return Material(fn)


def stone(c="#8f877c", block: int = 4, mortar: str = "#5e5850", seed: int = 3) -> Material:
    """Coursed stone: bricks with mortar lines and per-stone tone."""
    c, mc = hx(c), hx(mortar)

    def fn(X, Y, Z, rng):
        course = Y // block
        off = (course % 2) * (block + 1)
        hpos = X + Z
        brick = (hpos + off) // (block * 2)
        tone = (_hash(brick, course, 0, seed) - 0.5) * 40
        col = _col(c, X.shape) + tone[..., None] + ((_hash(X, Y, Z, seed + 5) - 0.5) * 16)[..., None]
        mortar_m = ((Y % block) == 0) | (((hpos + off) % (block * 2)) == 0)
        col[mortar_m] = np.array(mc, dtype=np.float32) + ((_hash(X, Y, Z, seed + 6)[mortar_m] - 0.5) * 10)[..., None]
        return col
    return Material(fn)


def plaster(c="#dccaa8", seed: int = 4) -> Material:
    c = hx(c)

    def fn(X, Y, Z, rng):
        n = _hash(X // 2, Y // 2, Z // 2, seed) * 14 + _hash(X, Y, Z, seed + 1) * 8 - 11
        return _col(c, X.shape) + n[..., None]
    return Material(fn)


def cobble(c="#7e7468", seed: int = 5) -> Material:
    c = hx(c)

    def fn(X, Y, Z, rng):
        cx, cz = (X + (Z // 3) % 2) // 3, Z // 3
        tone = (_hash(cx, 0, cz, seed) - 0.5) * 46
        edge = ((X + (Z // 3) % 2) % 3 == 0) | (Z % 3 == 0)
        col = _col(c, X.shape) + tone[..., None] + ((_hash(X, Y, Z, seed + 3) - 0.5) * 10)[..., None]
        col[edge] *= 0.62
        return col
    return Material(fn)


def grass(c="#5a8a3e", seed: int = 6, flowers: float = 0.012) -> Material:
    c = hx(c)
    petals = [hx(x) for x in ("#f5f0e0", "#f5c84a", "#e88aa8", "#a8b8f0")]

    def fn(X, Y, Z, rng):
        n = _hash(X, Y, Z, seed)
        patch = _hash(X // 5, 0, Z // 5, seed + 1)
        col = _col(c, X.shape) + ((n - 0.5) * 30 + (patch - 0.5) * 26)[..., None]
        f = _hash(X, Y, Z, seed + 2) < flowers
        idx = (_hash(X, Y, Z, seed + 3) * 4).astype(int) % 4
        for i, p in enumerate(petals):
            sel = f & (idx == i)
            col[sel] = p
        return col
    return Material(fn)


def soil(c="#6a4a32", seed: int = 7) -> Material:
    c = hx(c)

    def fn(X, Y, Z, rng):
        n = _hash(X, Y, Z, seed)
        col = _col(c, X.shape) + ((n - 0.5) * 34)[..., None]
        pebble = n > 0.94
        col[pebble] = np.array(hx("#8f877c"), dtype=np.float32)
        return col
    return Material(fn)


def roof(c="#8a3a2e", seed: int = 8) -> Material:
    c = hx(c)

    def fn(X, Y, Z, rng):
        row = Y
        tile = (X + (row % 2) * 2) // 4
        tone = (_hash(tile, row, Z // 4, seed) - 0.5) * 36
        col = _col(c, X.shape) + tone[..., None]
        col[(X + (row % 2) * 2) % 4 == 0] *= 0.75
        return col
    return Material(fn)


def leaves(c="#4f7a3a", seed: int = 9) -> Material:
    c = hx(c)

    def fn(X, Y, Z, rng):
        n = _hash(X, Y, Z, seed)
        col = _col(c, X.shape) + ((n - 0.5) * 50)[..., None] + (Y * 0.6)[..., None]
        return col
    return Material(fn)


def water(c="#2a5a6a") -> Material:
    return flat(c, 4)


def cloth(c: str, stripe: Optional[str] = None, period: int = 4, seed: int = 10) -> Material:
    c = hx(c)
    s = hx(stripe) if stripe else None

    def fn(X, Y, Z, rng):
        col = _col(c, X.shape) + ((_hash(X, Y, Z, seed) - 0.5) * 8)[..., None]
        if s is not None:
            m = ((X + Z) // period) % 2 == 1
            col[m] = np.array(s, dtype=np.float32)
        return col
    return Material(fn)


def metal(c="#3c3a42") -> Material:
    return flat(c, 10)
