"""The world beyond the diorama: a coarse ring of land around every scene.

Each diorama is a sharp little model; around it the ground carries on (the
lane keeps going, the river keeps flowing, the grass turns to fields) and
fills with trees, hedges and the backs of houses, built from big voxels.
The shader hazes and the post pass blurs all of it, so it reads as the town
out of focus around the place you are, instead of a void.

Two grids keep it cheap: fine voxels in a band hugging the diorama (where the
blur is still light), chunky ones further out.

Styles:  "land"   exteriors: continue the edges outward
         "street" interiors: the building sits in a cobbled street
         "table"  the town map: a model on a walnut table
         "none"
"""
from __future__ import annotations

import numpy as np

from . import voxmesh
from .voxmesh import FLAG_FOLIAGE, FLAG_SHADOW_ONLY, FLAG_WATER

NEAR = 28      # width of the fine band (world units)
TABLE = 30     # how far the map's table top reaches past the model
RING = 120     # how far the land runs out from the diorama
S_NEAR, S_FAR = 2, 4


def _hash2(x: np.ndarray, z: np.ndarray, seed: int) -> np.ndarray:
    h = (x.astype(np.int64) * 73856093) ^ (z.astype(np.int64) * 19349663) ^ (seed * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def _value_noise(x: np.ndarray, z: np.ndarray, cell: float, seed: int) -> np.ndarray:
    """Smooth 0..1 noise on a lattice of `cell` units."""
    fx, fz = x / cell, z / cell
    ix, iz = np.floor(fx).astype(np.int64), np.floor(fz).astype(np.int64)
    tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b = _hash2(ix, iz, seed), _hash2(ix + 1, iz, seed)
    c, d = _hash2(ix, iz + 1, seed), _hash2(ix + 1, iz + 1, seed)
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz


def _edge_tops(solid, color, flags, g: int):
    """For every column, the highest ground-level voxel (below g): height, colour, water flag."""
    sx, sy, sz = solid.shape
    band = solid[:, :g, :] & ((flags[:, :g, :] & FLAG_SHADOW_ONLY) == 0)
    any_ = band.any(axis=1)
    top = np.where(any_, g - 1 - np.argmax(band[:, ::-1, :], axis=1), 0)
    xi, zi = np.meshgrid(np.arange(sx), np.arange(sz), indexing="ij")
    col = color[xi, top, zi].astype(np.float32)
    wat = (flags[xi, top, zi] & FLAG_WATER) > 0
    return top, col, wat


def _box_blur(a: np.ndarray, r: int) -> np.ndarray:
    """Mean over a (2r+1)^2 window on the first two axes (edges clamped)."""
    if r <= 0:
        return a.astype(np.float32)
    x = np.pad(a.astype(np.float32), ((r, r), (r, r), (0, 0)), mode="edge")
    c = np.cumsum(np.cumsum(x, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0), (0, 0)))
    k = 2 * r + 1
    out = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return out / (k * k)


GRASS = np.array([88, 128, 62], np.float32)
GRASS2 = np.array([110, 142, 70], np.float32)
FIELD = np.array([176, 160, 92], np.float32)
PLOUGH = np.array([120, 92, 64], np.float32)
COBBLE = np.array([128, 118, 106], np.float32)
PAVE = np.array([150, 142, 128], np.float32)
WALNUT = np.array([92, 60, 40], np.float32)


class _Ring:
    def __init__(self, size: tuple, g: int, seed: int, S: int, dmin: float, dmax: int) -> None:
        sx, sy, sz = size
        self.S = S
        self.sx, self.sz, self.g = sx, sz, g
        self.ox = self.oz = -dmax
        self.oy = g % S
        self.nx = (sx + 2 * dmax + S - 1) // S
        self.nz = (sz + 2 * dmax + S - 1) // S
        self.ny = (g + 56) // S + 1
        self.solid = np.zeros((self.nx, self.ny, self.nz), dtype=bool)
        self.color = np.zeros((self.nx, self.ny, self.nz, 3), dtype=np.uint8)
        self.emit = np.zeros((self.nx, self.ny, self.nz), dtype=np.uint8)
        self.flags = np.zeros((self.nx, self.ny, self.nz), dtype=np.uint8)
        self.rng = np.random.default_rng(seed + S)
        self.seed = seed
        i, k = np.meshgrid(np.arange(self.nx), np.arange(self.nz), indexing="ij")
        self.wx = self.ox + (i + 0.5) * S
        self.wz = self.oz + (k + 0.5) * S
        dx = np.maximum(np.maximum(-self.wx, self.wx - sx), 0)
        dz = np.maximum(np.maximum(-self.wz, self.wz - sz), 0)
        self.dist = np.hypot(dx, dz)
        cheb = np.maximum(dx, dz)
        diorama = (self.wx >= 0) & (self.wx < sx) & (self.wz >= 0) & (self.wz < sz)
        # Cells this grid leaves empty: the diorama itself and the other grid's band.
        self.inside = diorama | (cheb < dmin) | (cheb >= dmax)
        self.height = np.zeros((self.nx, self.nz), dtype=np.int32)   # top in ring voxels (exclusive)
        self.road = np.zeros((self.nx, self.nz), dtype=bool)
        self.water = np.zeros((self.nx, self.nz), dtype=bool)
        self.town = False

    # ------------------------------------------------------------ ground
    def columns(self, top_world: np.ndarray, col: np.ndarray) -> None:
        """Fill ground columns up to top_world (world units, exclusive) with per-cell colours."""
        h = np.clip(np.round((top_world - self.oy) / self.S).astype(np.int32), 1, self.ny - 1)
        h[self.inside] = 0
        self.height = h
        ys = np.arange(self.ny)[None, :, None]
        fill = ys < h[:, None, :]
        self.solid |= fill
        c = np.clip(col, 0, 255).astype(np.uint8)
        self.color[:] = np.where(fill[..., None], c[:, None, :, :], self.color)
        # The soil under the top layer is darker, for the few walls that show (riverbanks, terraces).
        under = ys < (h[:, None, :] - 1)
        self.color[:] = np.where(under[..., None], (self.color * 0.7).astype(np.uint8), self.color)

    def tint_noise(self, col: np.ndarray, k: float = 0.09) -> np.ndarray:
        n = _hash2(np.floor(self.wx).astype(np.int64), np.floor(self.wz).astype(np.int64), self.seed + 5)
        return col * (1 - k + 2 * k * n)[..., None]

    # ------------------------------------------------------------ objects
    def _free(self, i: int, k: int, w: int, d: int) -> bool:
        if i < 0 or k < 0 or i + w > self.nx or k + d > self.nz:
            return False
        sl = (slice(i, i + w), slice(k, k + d))
        return not (self.inside[sl].any() or self.road[sl].any() or self.water[sl].any())

    def _max_h(self, i: int, k: int) -> float:
        """Tall things only where they can't hide the diorama: behind it, or far out in front.

        In front (toward the camera) everything is out of focus and close to the lens, so it stays low
        and sparse: big blurred blobs there read as smudges, not scenery."""
        x, z = self.wx[i, k], self.wz[i, k]
        if x < -4 or z < -4:
            return 99.0
        d = self.dist[i, k]
        if d < 40:
            return 0.0
        return max(0.0, (d - 40) * 0.35)

    def box(self, i0, y0, k0, i1, y1, k1, c, flags: int = 0, jitter: float = 0.08) -> None:
        i0, k0 = max(0, i0), max(0, k0)
        i1, k1 = min(self.nx, i1), min(self.nz, k1)
        y0, y1 = max(0, y0), min(self.ny, y1)
        if i1 <= i0 or k1 <= k0 or y1 <= y0:
            return
        shp = (i1 - i0, y1 - y0, k1 - k0)
        n = self.rng.uniform(1 - jitter, 1 + jitter, shp)[..., None]
        self.solid[i0:i1, y0:y1, k0:k1] = True
        self.color[i0:i1, y0:y1, k0:k1] = np.clip(np.array(c, np.float32) * n, 0, 255).astype(np.uint8)
        self.flags[i0:i1, y0:y1, k0:k1] = flags

    def tree(self, i: int, k: int) -> None:
        y = int(self.height[i, k])
        rng = self.rng
        trunk = int(rng.integers(2, 4))
        r = int(rng.integers(2, 4))
        leaf = np.array(rng.choice([[70, 112, 52], [84, 124, 58], [62, 100, 50], [96, 128, 60]]), np.float32)
        self.box(i, y, k, i + 1, y + trunk + 1, k + 1, (92, 66, 46))
        cy = y + trunk + r - 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if dx * dx + dz * dz + (dy * 1.2) ** 2 <= r * r + rng.uniform(-0.8, 0.6):
                        c = leaf * (0.82 + 0.08 * dy / r + rng.uniform(-0.06, 0.06))
                        self.box(i + dx, cy + dy, k + dz, i + dx + 1, cy + dy + 1, k + dz + 1, c, FLAG_FOLIAGE, 0.0)

    def bush(self, i: int, k: int, flowers: bool) -> None:
        y = int(self.height[i, k])
        rng = self.rng
        w, d = int(rng.integers(1, 3)), int(rng.integers(1, 3))
        c = np.array([74, 116, 54], np.float32) * rng.uniform(0.85, 1.1)
        self.box(i, y, k, i + w, y + 1, k + d, c, FLAG_FOLIAGE)
        if flowers:
            fc = rng.choice([[232, 106, 138], [244, 200, 74], [240, 236, 224], [168, 184, 240]])
            a, b = i + int(rng.integers(0, w)), k + int(rng.integers(0, d))
            self.box(a, y, b, a + 1, y + 1, b + 1, fc, FLAG_FOLIAGE, 0.0)

    def house(self, i: int, k: int, w: int, d: int) -> None:
        y = int(self.height[i:i + w, k:k + d].max())
        rng = self.rng
        h = int(rng.integers(4, 7))
        wall = np.array(rng.choice([[220, 202, 168], [200, 180, 154], [226, 212, 184], [212, 192, 160]]), np.float32)
        roof = np.array(rng.choice([[138, 58, 46], [90, 90, 106], [122, 74, 46], [110, 52, 44]]), np.float32)
        self.box(i, y, k, i + w, y + 1, k + d, (143, 135, 124))
        self.box(i, y + 1, k, i + w, y + h, k + d, wall)
        # Windows on the two camera-facing sides, a few of them lit.
        for wy in range(y + 2, y + h - 1, 2):
            for xi in range(i + 1, i + w - 1, 2):
                lit = rng.random() < 0.3
                self.box(xi, wy, k + d - 1, xi + 1, wy + 1, k + d, (255, 207, 122) if lit else (58, 74, 90), 0, 0.0)
                if lit:
                    self.emit[xi, wy, k + d - 1] = 110
            for zi in range(k + 1, k + d - 1, 2):
                self.box(i + w - 1, wy, zi, i + w, wy + 1, zi + 1, (58, 74, 90), 0, 0.0)
        # A pitched roof along x.
        for s in range(d // 2 + 1):
            self.box(i, y + h + s, k + s, i + w, y + h + s + 1, k + d - s, roof * (0.9 + 0.05 * s))
        if rng.random() < 0.6:
            cx = i + w - 2
            self.box(cx, y + h, k + d // 2, cx + 1, y + h + d // 2 + 2, k + d // 2 + 1, (138, 106, 90))

    def fence(self, i: int, k: int, n: int, along_x: bool) -> None:
        y = int(self.height[i, k])
        for t in range(n):
            ii, kk = (i + t, k) if along_x else (i, k + t)
            if 0 <= ii < self.nx and 0 <= kk < self.nz and not self.inside[ii, kk] and not self.road[ii, kk]:
                self.box(ii, y, kk, ii + 1, y + 1, kk + 1, (122, 90, 60))

    def lamp(self, i: int, k: int) -> None:
        y = int(self.height[i, k])
        top = y + max(2, 12 // self.S)
        self.box(i, y, k, i + 1, top, k + 1, (52, 50, 58), 0, 0.0)
        self.box(i, top, k, i + 1, top + 1, k + 1, (255, 208, 138), 0, 0.0)
        self.emit[i, top, k] = 200

    def mesh(self) -> tuple[np.ndarray, np.ndarray]:
        """(land, glow): lamps and lit windows are their own mesh, so they only shine after dusk."""
        glow = self.emit > 0
        base = {"solid": self.solid & ~glow, "color": self.color, "emit": np.zeros_like(self.emit), "flags": self.flags}
        lit = {"solid": glow, "color": self.color, "emit": self.emit, "flags": np.zeros_like(self.flags)}
        o = (self.ox, self.oy, self.oz)
        return voxmesh.mesh(base, origin=o, scale=self.S), voxmesh.mesh(lit, origin=o, scale=self.S)


def _ground(R: _Ring, style: str, vol, size: tuple, g: int, seed: int) -> None:
    wx, wz, dist = R.wx, R.wz, R.dist
    lo_n = _value_noise(wx, wz, 26.0, seed)
    hi_n = _value_noise(wx, wz, 9.0, seed + 1)
    if style == "table":
        # A walnut table top just under the model's base: fine grain, a darker bevelled rim, and the
        # table's edge dropping away into the dark room.
        grain = _value_noise(wx * 0.25, wz * 4.0, 3.0, seed + 7)[..., None]
        col = WALNUT * (0.86 + 0.18 * grain)
        cheb = np.maximum(np.maximum(-wx, wx - size[0]), np.maximum(-wz, wz - size[2]))
        rim = (cheb > TABLE - 4)[..., None]
        col = np.where(rim, col * 0.72, col)
        R.columns(np.full(wx.shape, g - 1.0, np.float32), col)
        return
    if style == "land":
        top, ecol, ewat = _edge_tops(vol.solid, vol.color, vol.flags, g)
        # Smooth the edge before carrying it outward: single odd voxels (a flower, a cobble, a tuft) would
        # otherwise be stretched into long straight streaks across the land.
        ecol = _box_blur(ecol, 7)
        wat_s = _box_blur(ewat.astype(np.float32)[..., None], 4)[..., 0] > 0.5
        top_s = np.round(_box_blur(top.astype(np.float32)[..., None], 4)[..., 0])
        ex = np.clip(wx, 0, size[0] - 1).astype(np.int64)
        ez = np.clip(wz, 0, size[2] - 1).astype(np.int64)
        base = ecol[ex, ez]
        etop = top_s[ex, ez].astype(np.float32) + 1.0
        R.water = wat_s[ex, ez] & ~R.inside
        sat = base.max(-1) - base.min(-1)
        greenish = (base[..., 1] > base[..., 0] + 4) & (base[..., 1] > base[..., 2])
        R.road = (~greenish) & (~R.water) & (sat < 48) & (dist < 60) & ~R.inside
        # Roads and grass take on their own texture a few steps out, then the land becomes meadow and fields.
        lane = COBBLE * (0.9 + 0.2 * hi_n[..., None])
        own = np.where(R.road[..., None], lane, np.where((hi_n > 0.55)[..., None], GRASS2, GRASS))
        near = np.clip(dist / 16.0, 0, 1)[..., None]
        col = base * (1 - near) + (base * 0.45 + own * 0.55) * near
        meadow = np.where((lo_n > 0.62)[..., None], np.where((hi_n > 0.5)[..., None], FIELD, PLOUGH), GRASS)
        meadow = meadow * 0.55 + np.where((hi_n > 0.55)[..., None], GRASS2, GRASS) * 0.45
        fade = np.clip((dist - np.where(R.road, 30.0, 12.0)) / 36.0, 0, 1)[..., None]
        col = col * (1 - fade) + meadow * fade
        col = np.where(R.water[..., None], base, col)
        col = R.tint_noise(col, 0.06)
        # Gentle rolling land far away (behind only); rivers keep their channel.
        roll = np.clip((dist - 36) / 60, 0, 1) * (lo_n * 8 - 2) * ((wx < 0) | (wz < 0))
        tops = np.where(R.water | R.road, etop, np.maximum(etop, g + roll))
        R.columns(tops, col)
        wcols = R.water & ~R.inside
        if wcols.any():
            ii, kk = np.nonzero(wcols)
            hh = np.maximum(R.height[ii, kk] - 1, 0)
            R.flags[ii, hh, kk] = FLAG_WATER
        return
    if style == "town":
        # A town square: cobbles carrying on all round (smoothed from the edge), then gardens.
        _top, ecol, _w = _edge_tops(vol.solid, vol.color, vol.flags, g)
        ecol = _box_blur(ecol, 7)
        ex = np.clip(wx, 0, size[0] - 1).astype(np.int64)
        ez = np.clip(wz, 0, size[2] - 1).astype(np.int64)
        base = ecol[ex, ez]
        # Paving slabs: a gentle checker so the square still reads as stone when it's out of focus.
        slab = ((np.floor(wx / 8.0) + np.floor(wz / 8.0)) % 2)[..., None]
        stone = COBBLE * (0.88 + 0.1 * slab + 0.12 * hi_n[..., None])
        near = np.clip(dist / 14.0, 0, 1)[..., None]
        col = base * (1 - near) + (base * 0.4 + stone * 0.6) * near
        green = np.where((hi_n > 0.55)[..., None], GRASS2, GRASS)
        fade = np.clip((dist - 40.0) / 20.0, 0, 1)[..., None]
        col = R.tint_noise(col * (1 - fade) + green * fade, 0.06)
        R.road = (dist < 40) & ~R.inside
        R.columns(np.full(wx.shape, float(g), np.float32), col)
        return
    # "street": a cobbled street right around the building, a pavement band, then grass and gardens.
    col = np.where((dist < 7)[..., None], PAVE, np.where((dist < 26)[..., None], COBBLE, GRASS))
    col = np.where(((dist >= 26) & (hi_n > 0.6))[..., None], GRASS2, col)
    col = R.tint_noise(col, 0.12)
    R.road = (dist < 26) & ~R.inside
    R.columns(np.full(wx.shape, float(g), np.float32), col)


def _scatter(R: _Ring) -> None:
    """Houses and trees behind, hedges and flowers in front, a few lamps along the lanes."""
    rng = R.rng
    dist = R.dist
    step = 4
    for i in range(0, R.nx - 3, step):
        for k in range(0, R.nz - 3, step):
            ii = i + int(rng.integers(0, step))
            kk = k + int(rng.integers(0, step))
            if ii >= R.nx or kk >= R.nz or R.inside[ii, kk] or R.water[ii, kk]:
                continue
            d = dist[ii, kk]
            mh = R._max_h(ii, kk)
            back = mh > 50
            if R.road[ii, kk]:
                # Lanes stay clear, except a town square gets its ring of houses behind.
                if R.town and back and 10 < d < 40 and rng.random() < 0.5:
                    w, dd = int(rng.integers(3, 5)), int(rng.integers(3, 5))
                    if not R.inside[ii:ii + w, kk:kk + dd].any() and ii + w <= R.nx and kk + dd <= R.nz:
                        R.house(ii, kk, w, dd)
                continue
            roll = rng.random()
            if back and d < 80 and roll < 0.16:
                w, dd = int(rng.integers(3, 5)), int(rng.integers(3, 5))
                if R._free(ii, kk, w, dd):
                    R.house(ii, kk, w, dd)
                    continue
            if (back or mh > 16) and roll < 0.5:
                if R._free(ii - 2, kk - 2, 5, 5):
                    R.tree(ii, kk)
                    continue
            if not back and R.town:
                continue
            if mh > 1 and roll < (0.68 if back else 0.6):
                R.bush(ii, kk, flowers=back and rng.random() < 0.4)
            elif mh > 1 and roll < (0.72 if back else 0.62):
                R.fence(ii, kk, int(rng.integers(2, 5)), bool(rng.random() < 0.5))
    edge = R.road & ~R.inside & (dist < NEAR + 6)
    ii, kk = np.nonzero(edge)
    for n in range(0, len(ii), 7):
        i, k = ii[n], kk[n]
        for (di, dk) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, c = i + di, k + dk
            if 0 <= a < R.nx and 0 <= c < R.nz and not R.road[a, c] and not R.inside[a, c] and R._max_h(a, c) > 8:
                R.lamp(a, c)
                break


def build(vol, meta: dict) -> tuple[np.ndarray, np.ndarray]:
    """The surrounding land for a compiled diorama, as (land, glow) meshes in world units."""
    style = meta.get("surround", "street" if meta.get("kind") == "interior" else "land")
    empty = np.zeros((0, 11), dtype=np.float32)
    if style == "none":
        return empty, empty
    size = tuple(meta["size"])
    g = int(meta["ground"])
    seed = sum(ord(c) for c in meta["id"]) * 7 + 3
    if style == "table":
        top = _Ring(size, g, seed, S_NEAR, 0, TABLE)
        _ground(top, style, vol, size, g, seed)
        return top.mesh()
    near = _Ring(size, g, seed, S_NEAR, 0, NEAR)
    _ground(near, style, vol, size, g, seed)
    far = _Ring(size, g, seed, S_FAR, NEAR, RING)
    far.town = style == "town"
    _ground(far, style, vol, size, g, seed)
    _scatter(far)
    (a, ag), (b, bg) = near.mesh(), far.mesh()

    def cat(*ms):
        ms = [m for m in ms if len(m)]
        return np.concatenate(ms, 0) if ms else empty
    return cat(a, b), cat(ag, bg)
