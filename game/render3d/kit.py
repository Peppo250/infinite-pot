"""Building blocks for dioramas: room shells, windows, ground slabs, houses, rivers."""
from __future__ import annotations

import math
from typing import Optional

import numpy as np

from . import props as P
from . import vox
from .props import Prop
from .scenedef import SceneBuilder
from .vox import hx, shade
from .voxmesh import FLAG_FOLIAGE, FLAG_WATER


# ====================================================================== interiors
def interior(b: SceneBuilder, wall_h: int = 40, floor=None, lower=None, upper=None, beams: bool = True,
             base: str = "#6e665c", t: int = 2) -> None:
    """Floor, two far walls (x=0 and z=0), and invisible shadow-casting front walls and roof.

    The room sits on a stone plinth whose cut faces show at the front, like a dollhouse."""
    SX, SY, SZ = b.size
    g = b.meta["ground"]
    v = b.vol
    v.box(0, 0, 0, SX, g - 1, SZ, vox.stone(base, 3, "#4a443e"))
    v.box(0, g - 1, 0, SX, g, SZ, floor or vox.planks("#8a5a38", "x", 3))
    lower = lower or vox.planks("#6a4630", "y", 2)
    upper = upper or vox.plaster("#dccaa8")
    wain = g + 12
    for (x0, z0, x1, z1) in ((0, 0, SX, t), (0, 0, t, SZ)):
        v.box(x0, g, z0, x1, wall_h, z1, upper)
        v.box(x0, g, z0, x1, wain, z1, lower)
    # Chair rail and skirting.
    v.box(t, wain, t, SX, wain + 1, t + 1, vox.flat("#5a3a26", 3))
    v.box(t, wain, t, t + 1, wain + 1, SZ, vox.flat("#5a3a26", 3))
    v.box(t, g, t, SX, g + 1, t + 1, vox.flat("#4a3020", 3))
    v.box(t, g, t, t + 1, g + 1, SZ, vox.flat("#4a3020", 3))
    if beams:
        bm = vox.flat("#4e3424", 5)
        v.box(0, wall_h - 3, t, SX, wall_h - 1, t + 2, bm)
        v.box(t, wall_h - 3, 0, t + 2, wall_h - 1, SZ, bm)
        for x in range(14, SX, 22):
            v.box(x, g, t, x + 2, wall_h, t + 1, bm)
        for z in range(14, SZ, 22):
            v.box(t, g, z, t + 1, wall_h, z + 2, bm)
    # The cut-away front walls still stand a hand high, so the room reads as a building sliced open.
    v.box(SX - t, g, 0, SX, g + 3, SZ, lower)
    v.box(0, g, SZ - t, SX, g + 3, SZ, lower)
    v.box(SX - t, g + 3, 0, SX, g + 4, SZ, vox.flat("#4a3020", 3))
    v.box(0, g + 3, SZ - t, SX, g + 4, SZ, vox.flat("#4a3020", 3))
    # Shadow-only: front walls and roof, so light enters only through openings.
    b.shadow_box(0, wall_h, 0, SX, wall_h + 2, SZ)
    b.shadow_box(SX - t, g, 0, SX, wall_h, SZ)
    b.shadow_box(0, g, SZ - t, SX, wall_h, SZ)
    b.meta["wall_h"] = wall_h


def window_z(b: SceneBuilder, x0: int, w: int = 14, y0: Optional[int] = None, h: int = 14, front: bool = True,
             curtains: Optional[str] = "#b4563a", sill_plants: bool = False) -> None:
    """A window in the far wall at z=0 (and a matching opening in the invisible front wall so light can pass)."""
    g = b.meta["ground"]
    y0 = g + 14 if y0 is None else y0
    v = b.vol
    SX, SY, SZ = b.size
    v.clear(x0, y0, 0, x0 + w, y0 + h, 3)
    fr = vox.flat("#4a3020", 4)
    v.box(x0 - 1, y0 - 1, 0, x0 + w + 1, y0, 4, fr)
    v.box(x0 - 1, y0 + h, 0, x0 + w + 1, y0 + h + 1, 3, fr)
    v.box(x0 - 1, y0, 0, x0, y0 + h, 3, fr)
    v.box(x0 + w, y0, 0, x0 + w + 1, y0 + h, 3, fr)
    v.box(x0 + w // 2, y0, 0, x0 + w // 2 + 1, y0 + h, 1, fr)
    v.box(x0, y0 + h // 2, 0, x0 + w, y0 + h // 2 + 1, 1, fr)
    if curtains:
        v.box(x0 - 3, y0 - 1, 3, x0, y0 + h + 2, 4, vox.cloth(curtains, None))
        v.box(x0 + w, y0 - 1, 3, x0 + w + 3, y0 + h + 2, 4, vox.cloth(curtains, None))
        v.box(x0 - 3, y0 + h + 2, 3, x0 + w + 3, y0 + h + 3, 4, vox.flat("#3a2a1a", 2))
    if sill_plants:
        for i in range(0, w - 2, 4):
            v.box(x0 + i, y0, 1, x0 + i + 3, y0 + 2, 3, vox.flat("#a8583a", 5))
            v.box(x0 + i, y0 + 2, 1, x0 + i + 3, y0 + 4, 3, vox.leaves("#5a9a4a"), flags=FLAG_FOLIAGE)
    if front:
        # Mirror opening in the shadow-only front wall, slightly larger, lets sun stream across the floor.
        r = v._sl(x0 - 2, y0 - 2, SZ - 2, x0 + w + 2, y0 + h + 2, SZ)
        if r:
            sl, _ = r
            v.solid[sl] = False
            v.flags[sl] = 0
    b.light(x0 + w / 2, y0 + h / 2, 6, 34, "#cfe0ff", 0.9, 0.0, when="day", kind="window")


def window_x(b: SceneBuilder, z0: int, w: int = 14, y0: Optional[int] = None, h: int = 14, front: bool = True,
             curtains: Optional[str] = "#b4563a") -> None:
    g = b.meta["ground"]
    y0 = g + 14 if y0 is None else y0
    v = b.vol
    SX, SY, SZ = b.size
    v.clear(0, y0, z0, 3, y0 + h, z0 + w)
    fr = vox.flat("#4a3020", 4)
    v.box(0, y0 - 1, z0 - 1, 4, y0, z0 + w + 1, fr)
    v.box(0, y0 + h, z0 - 1, 3, y0 + h + 1, z0 + w + 1, fr)
    v.box(0, y0, z0 - 1, 3, y0 + h, z0, fr)
    v.box(0, y0, z0 + w, 3, y0 + h, z0 + w + 1, fr)
    v.box(0, y0, z0 + w // 2, 1, y0 + h, z0 + w // 2 + 1, fr)
    v.box(0, y0 + h // 2, z0, 1, y0 + h // 2 + 1, z0 + w, fr)
    if curtains:
        v.box(3, y0 - 1, z0 - 3, 4, y0 + h + 2, z0, vox.cloth(curtains, None))
        v.box(3, y0 - 1, z0 + w, 4, y0 + h + 2, z0 + w + 3, vox.cloth(curtains, None))
        v.box(3, y0 + h + 2, z0 - 3, 4, y0 + h + 3, z0 + w + 3, vox.flat("#3a2a1a", 2))
    if front:
        r = v._sl(SX - 2, y0 - 2, z0 - 2, SX, y0 + h + 2, z0 + w + 2)
        if r:
            sl, _ = r
            v.solid[sl] = False
            v.flags[sl] = 0
    b.light(6, y0 + h / 2, z0 + w / 2, 34, "#cfe0ff", 0.9, 0.0, when="day", kind="window")


def door_z(b: SceneBuilder, x0: int, w: int = 12, h: int = 24, open_: bool = False) -> None:
    g = b.meta["ground"]
    v = b.vol
    v.clear(x0, g, 0, x0 + w, g + h, 3)
    fr = vox.flat("#4a3020", 4)
    v.box(x0 - 1, g, 0, x0, g + h + 1, 3, fr)
    v.box(x0 + w, g, 0, x0 + w + 1, g + h + 1, 3, fr)
    v.box(x0 - 1, g + h, 0, x0 + w + 1, g + h + 1, 3, fr)
    if not open_:
        v.box(x0, g, 0, x0 + w, g + h, 1, vox.planks("#6a4630", "y", 3))
        v.box(x0 + w - 3, g + h // 2, 1, x0 + w - 2, g + h // 2 + 1, 2, vox.flat(P.BRASS, 2))


def door_x(b: SceneBuilder, z0: int, w: int = 12, h: int = 24, open_: bool = False) -> None:
    g = b.meta["ground"]
    v = b.vol
    v.clear(0, g, z0, 3, g + h, z0 + w)
    fr = vox.flat("#4a3020", 4)
    v.box(0, g, z0 - 1, 3, g + h + 1, z0, fr)
    v.box(0, g, z0 + w, 3, g + h + 1, z0 + w + 1, fr)
    v.box(0, g + h, z0 - 1, 3, g + h + 1, z0 + w + 1, fr)
    if not open_:
        v.box(0, g, z0, 1, g + h, z0 + w, vox.planks("#6a4630", "y", 3))
        v.box(1, g + h // 2, z0 + w - 3, 2, g + h // 2 + 1, z0 + w - 2, vox.flat(P.BRASS, 2))


# ====================================================================== exteriors
def ground(b: SceneBuilder, top=None, depth: Optional[int] = None, soil_col: str = "#6a4a32") -> None:
    """A diorama slab: soil and stone strata with a grass (or given) top."""
    SX, SY, SZ = b.size
    g = b.meta["ground"]
    v = b.vol
    v.box(0, 0, 0, SX, g - 1, SZ, vox.soil(soil_col))
    v.box(0, 0, 0, SX, max(1, g // 3), SZ, vox.stone("#6e665c", 3, "#4a443e"))
    v.box(0, g - 1, 0, SX, g, SZ, top or vox.grass())


def road(b: SceneBuilder, x0, z0, x1, z1, mat=None, raise_: int = 0) -> None:
    g = b.meta["ground"]
    b.vol.box(x0, g - 1, z0, x1, g + raise_, z1, mat or vox.cobble())


def tuft_scatter(b: SceneBuilder, x0, z0, x1, z1, density: float = 0.05, seed: int = 3, col: str = "#5a8a3e") -> None:
    """Little grass tufts and flowers sprinkled on the ground."""
    g = b.meta["ground"]
    rng = np.random.default_rng(seed)
    v = b.vol
    n = int((x1 - x0) * (z1 - z0) * density)
    for _ in range(n):
        x, z = int(rng.integers(x0, x1)), int(rng.integers(z0, z1))
        if v.solid[x, g, z] or not v.solid[x, g - 1, z]:
            continue
        top = v.color[x, g - 1, z]
        if top[1] < top[0]:   # only on green ground
            continue
        h = 1 if rng.random() < 0.8 else 2
        c = shade(hx(col), rng.uniform(-0.2, 0.3))
        v.box(x, g, z, x + 1, g + h, z + 1, c, flags=FLAG_FOLIAGE)
        if rng.random() < 0.18:
            v.box(x, g + h, z, x + 1, g + h + 1, z + 1, hx(rng.choice(["#f4f0e0", "#f4c84a", "#e88aa8", "#a8b8f0"])),
                  flags=FLAG_FOLIAGE)


def house(w: int, d: int, h: int, wall: str = "#dccaa8", roof_col: str = "#8a3a2e", timber: bool = True,
          windows: int = 2, door: bool = True, seed: int = 9, chimney: bool = True, lit: bool = True,
          stone_base: bool = True) -> tuple[Prop, Prop]:
    """A small town house (front face +z). Returns (house, night_windows) - the second is the emissive layer."""
    rh = d // 2 + 3
    v = vox.Vol(w + 2, h + rh + 8, d + 3, seed=seed)
    night = vox.Vol(w + 2, h + rh + 8, d + 3, seed=seed)
    wm = vox.plaster(wall, seed)
    v.box(1, 0, 1, w + 1, h, d + 1, wm)
    if stone_base:
        v.box(1, 0, 1, w + 1, 5, d + 1, vox.stone("#8f877c", 2, "#5e5850", seed))
    if timber:
        tm = vox.flat("#4e3424", 5)
        for x in range(1, w + 1, 7):
            v.box(x, 5, d, x + 1, h, d + 1, tm)
        v.box(1, h - 1, d, w + 1, h, d + 1, tm)
        v.box(1, h // 2 + 2, d, w + 1, h // 2 + 3, d + 1, tm)
        v.box(w, 5, 1, w + 1, h, d + 1, tm)
    # Pitched roof running along x, overhanging.
    rm = vox.roof(roof_col, seed)
    for i in range(rh):
        z0 = i
        z1 = d + 2 - i
        if z1 <= z0:
            break
        v.box(0, h + i, z0, w + 2, h + i + 1, z0 + 1, rm)
        v.box(0, h + i, z1 - 1, w + 2, h + i + 1, z1, rm)
        v.box(1, h + i, z0 + 1, w + 1, h + i + 1, z1 - 1, vox.plaster(shade(hx(wall), -0.1) and wall, seed))
    v.box(0, h + rh - 1, d // 2, w + 2, h + rh, d // 2 + 3, vox.flat(shade(hx(roof_col), -0.3), 4))
    if chimney:
        cx = w - 4
        v.box(cx, h, d // 2 - 2, cx + 3, h + rh + 5, d // 2 + 1, vox.stone("#8a6a5a", 2, "#5a4440", seed))
    # Windows (front, +z face) with emissive glass in the night layer.
    slots = max(1, windows)
    for i in range(slots):
        wx = 1 + int((i + 0.5) * w / slots) - 3
        for wy in ([7] if h < 24 else [7, h // 2 + 5]):
            v.box(wx - 1, wy - 1, d + 1, wx + 6, wy + 7, d + 2, vox.flat("#4a3020", 3))
            v.box(wx, wy, d + 1, wx + 5, wy + 6, d + 2, vox.flat("#3a4a5a", 6))
            v.box(wx + 2, wy, d + 1, wx + 3, wy + 6, d + 2, vox.flat("#4a3020", 3))
            if lit and (i + wy + seed) % 3 != 0:
                night.box(wx, wy, d + 2, wx + 5, wy + 6, d + 3, vox.flat("#ffcf7a", 10), emit=230)
                night.box(wx + 2, wy, d + 2, wx + 3, wy + 6, d + 3, vox.flat("#4a3020", 3))
            v.box(wx - 1, wy - 2, d + 1, wx + 6, wy - 1, d + 3, vox.flat("#5a3a26", 3))
    if door:
        dx = w // 2 - 2 if slots != 2 else w // 2 - 2
        v.box(dx, 0, d + 1, dx + 5, 11, d + 2, vox.planks("#5a3a2a", "y", 2))
        v.box(dx - 1, 11, d + 1, dx + 6, 12, d + 2, vox.flat("#4a3020", 3))
        v.box(dx + 4, 5, d + 2, dx + 5, 6, d + 3, vox.flat(P.BRASS, 2))
    return Prop(v), Prop(night)


def river(b: SceneBuilder, z0: int, z1: int, depth: int = 4, col: str = "#2a5a6a", bank: str = "#7a6a5a",
          x0: int = 0, x1: Optional[int] = None) -> None:
    """Carve a channel across x and fill it with water a voxel below the ground."""
    SX, SY, SZ = b.size
    x1 = SX if x1 is None else x1
    g = b.meta["ground"]
    v = b.vol
    v.clear(x0, g - depth, z0, x1, g, z1)
    v.box(x0, g - depth - 2, z0, x1, g - depth, z1, vox.soil("#4a3a2a"))
    v.box(x0, g - depth, z0, x1, g - 2, z1, vox.flat(shade(hx(col), -0.3), 4))
    v.box(x0, g - 2, z0, x1, g - 1, z1, vox.water(col), flags=FLAG_WATER)
    v.box(x0, g - depth, z0, x1, g, z0 + 1, vox.stone(bank, 2))
    v.box(x0, g - depth, z1 - 1, x1, g, z1, vox.stone(bank, 2))
    b.meta["water"] = {"y": g - 1.5, "z0": z0, "z1": z1}


def cut_edges(b: SceneBuilder) -> None:
    """Expose the strata on the two camera-facing sides by darkening the very edge grass a touch."""
    SX, SY, SZ = b.size
    g = b.meta["ground"]
    c = b.vol.color
    for sl in ((slice(SX - 1, SX), slice(g - 1, g), slice(None)), (slice(None), slice(g - 1, g), slice(SZ - 1, SZ))):
        c[sl] = (c[sl] * 0.85).astype(np.uint8)
