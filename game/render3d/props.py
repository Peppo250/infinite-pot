"""The voxel prop library: furniture, fires, lamps, trees, stalls and the pot.

Every prop is a small Vol modelled facing +z (toward the camera's left) with
its back at z=0, sitting on y=0. Lights are given in prop-local coordinates.
Scale: one voxel ~ 8 cm; a person is ~19 voxels tall, a chair seat 4 high,
a table top 8 high, a door 24 high.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import vox
from .vox import Vol, hx, shade
from .voxmesh import FLAG_FOLIAGE, FLAG_WATER

WOOD = "#8a5a38"
WOOD_D = "#5e3c26"
WOOD_L = "#b08050"
IRON = "#34323a"
BRASS = "#c9a04a"
CREAM = "#efe6d2"
FLAME = [hx("#fff2b0"), hx("#ffc04a"), hx("#ff7a1e"), hx("#d8401a")]


@dataclass
class Prop:
    vol: Vol
    lights: list = field(default_factory=list)   # dicts: x y z r color i flicker when tag
    seats: list = field(default_factory=list)    # (x, z, facing_deg, height)
    tag: str = ""

    def light(self, x, y, z, r, color, i=1.0, flicker=0.0, when="always", tag="") -> "Prop":
        self.lights.append({"x": x, "y": y, "z": z, "r": r, "color": color, "i": i, "flicker": flicker,
                            "when": when, "tag": tag})
        return self


def _v(sx, sy, sz, seed=0) -> Vol:
    return Vol(sx, sy, sz, seed=seed)


def flame(v: Vol, cx: float, y0: int, cz: float, w: int = 3, h: int = 5, seed: int = 0) -> None:
    """A tapering voxel flame, hot at the core."""
    rng = np.random.default_rng(seed)
    for y in range(h):
        t = y / max(1, h - 1)
        r = (w / 2) * (1 - t * 0.85)
        for x in range(int(cx - w), int(cx + w) + 1):
            for z in range(int(cz - w), int(cz + w) + 1):
                d = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
                if d <= r + rng.uniform(-0.3, 0.3):
                    k = min(3, int(d / max(0.5, r) * 2 + t * 2))
                    v.box(x, y0 + y, z, x + 1, y0 + y + 1, z + 1, FLAME[k], emit=255 - k * 40)


# ====================================================================== furniture
def table(w=14, d=10, h=8, wood=WOOD, cloth: str | None = None, round_=False, seed=1) -> Prop:
    v = _v(w, h + 4, d, seed)
    top = vox.planks(wood, axis="x", width=3, seed=seed)
    if round_:
        v.cylinder(w / 2, d / 2, min(w, d) / 2, h - 1, h, top)
        v.cylinder(w / 2, d / 2, 1.2, 0, h - 1, vox.flat(shade(hx(wood), -0.3), 4))
        v.cylinder(w / 2, d / 2, 3, 0, 1, vox.flat(shade(hx(wood), -0.4), 4))
    else:
        v.box(0, h - 1, 0, w, h, d, top)
        for (x, z) in ((1, 1), (w - 2, 1), (1, d - 2), (w - 2, d - 2)):
            v.box(x, 0, z, x + 1, h - 1, z + 1, vox.flat(shade(hx(wood), -0.3), 4))
        v.box(1, h - 2, 1, w - 1, h - 1, 2, vox.flat(shade(hx(wood), -0.2), 4))
    if cloth:
        v.box(1, h, 1, w - 1, h + 1, d - 1, vox.cloth(cloth, "#f2ece0", 2))
    return Prop(v)


def place_setting(v: Vol, x: int, y: int, z: int, food: str = "#d9973a", mug: bool = True) -> None:
    v.box(x, y, z, x + 3, y + 1, z + 3, vox.flat(CREAM, 3))
    v.box(x + 1, y + 1, z + 1, x + 2, y + 2, z + 2, vox.flat(food, 8))
    if mug:
        v.box(x + 4, y, z, x + 6, y + 2, z + 2, vox.flat("#a87a4a", 4))
        v.box(x + 4, y + 2, z, x + 6, y + 3, z + 2, vox.flat("#f4ead0", 2))


def chair(wood=WOOD, back=True, seed=2) -> Prop:
    """Faces +z: the sitter looks toward +z."""
    v = _v(5, 11, 5, seed)
    m = vox.flat(wood, 6)
    d = vox.flat(shade(hx(wood), -0.3), 4)
    for (x, z) in ((0, 0), (4, 0), (0, 4), (4, 4)):
        v.box(x, 0, z, x + 1, 4, z + 1, d)
    v.box(0, 4, 0, 5, 5, 5, m)
    if back:
        v.box(0, 5, 0, 5, 11, 1, m)
        v.clear(1, 6, 0, 4, 9, 1)
        v.box(2, 6, 0, 3, 9, 1, d)
    return Prop(v, seats=[(2.5, 2.5, 0, 4)])


def stool(wood=WOOD, h=5, seed=3) -> Prop:
    v = _v(4, h, 4, seed)
    d = vox.flat(shade(hx(wood), -0.3), 4)
    for (x, z) in ((0, 0), (3, 0), (0, 3), (3, 3)):
        v.box(x, 0, z, x + 1, h - 1, z + 1, d)
    v.box(0, h - 1, 0, 4, h, 4, vox.flat(wood, 6))
    return Prop(v)


def bench(w=16, wood=WOOD, back=True, iron=False, seed=4) -> Prop:
    v = _v(w, 11, 5, seed)
    m = vox.planks(wood, "x", 2, seed)
    leg = vox.flat(IRON if iron else shade(hx(wood), -0.3), 5)
    for x in (1, w - 2):
        v.box(x, 0, 0, x + 1, 4, 5, leg)
    v.box(0, 4, 0, w, 5, 5, m)
    if back:
        v.box(0, 5, 0, w, 6, 1, leg)
        v.box(0, 7, 0, w, 9, 1, m)
        v.box(1, 5, 0, 2, 9, 1, leg)
        v.box(w - 2, 5, 0, w - 1, 9, 1, leg)
    return Prop(v)


def booth(w=14, color="#7a2e2e", seed=5) -> Prop:
    v = _v(w, 13, 6, seed)
    v.box(0, 0, 0, w, 4, 6, vox.planks(WOOD_D, "x", 3))
    v.box(0, 4, 1, w, 5, 6, vox.cloth(color, None))
    v.box(0, 4, 0, w, 13, 2, vox.cloth(color, shade(hx(color), -0.2) and None))
    v.box(0, 12, 0, w, 13, 3, vox.flat(WOOD_D, 4))
    for x in range(1, w, 3):
        v.box(x, 6, 2, x + 1, 12, 3, vox.flat(shade(hx(color), -0.35), 3))
    return Prop(v)


def barrel(h=11, r=4.2, wood="#8a5a34", tap=False, seed=6) -> Prop:
    v = _v(int(r * 2) + 2, h + 1, int(r * 2) + 3, seed)
    cx = cz = r + 0.5
    for y in range(h):
        bulge = r - 0.7 + math.sin(y / (h - 1) * math.pi) * 0.7
        hoop = y in (1, h // 2 - 1, h // 2 + 1, h - 2)
        mat = vox.flat(IRON, 6) if hoop else vox.planks(wood, "z", 2, seed)
        v.cylinder(cx, cz, bulge, y, y + 1, mat)
    v.cylinder(cx, cz, r - 1.4, h - 1, h, vox.flat(shade(hx(wood), -0.2), 5))
    if tap:
        v.box(int(cx), h // 3, int(cz + r) , int(cx) + 1, h // 3 + 1, int(cz + r) + 2, vox.flat(BRASS, 4))
    return Prop(v)


def crate(s=7, wood="#9a6a3c", seed=7) -> Prop:
    v = _v(s, s, s, seed)
    v.box(0, 0, 0, s, s, s, vox.planks(wood, "x", 2, seed))
    edge = vox.flat(shade(hx(wood), -0.35), 4)
    for (a, b) in ((0, 0), (s - 1, 0), (0, s - 1), (s - 1, s - 1)):
        v.box(a, 0, b, a + 1, s, b + 1, edge)
        v.box(a, b, 0, a + 1, b + 1, s, edge)
        v.box(0, a, b, s, a + 1, b + 1, edge)
    return Prop(v)


def sack(col="#c8b088", seed=8) -> Prop:
    v = _v(7, 8, 6, seed)
    v.sphere(3.5, 3, 3, 3.3, 3.2, 2.8, vox.flat(col, 10))
    v.box(2, 5, 2, 5, 7, 4, vox.flat(shade(hx(col), -0.2), 6))
    v.box(2, 6, 2, 5, 7, 4, vox.flat("#7a5a3a", 4))
    return Prop(v)


def counter(w=30, d=7, h=10, wood=WOOD, top="#d8c8a8", panels=True, seed=9) -> Prop:
    v = _v(w, h, d, seed)
    v.box(0, 0, 0, w, h - 1, d - 1, vox.planks(shade(hx(wood), -0.1) and wood, "x", 2, seed))
    v.box(0, 0, d - 2, w, 1, d - 1, vox.flat(WOOD_D, 3))
    if panels:
        for x in range(2, w - 2, 7):
            v.box(x, 2, d - 1, x + 5, h - 3, d, vox.flat(shade(hx(wood), 0.15), 4))
            v.box(x + 1, 3, d - 1, x + 4, h - 4, d, vox.flat(shade(hx(wood), -0.2), 4))
    v.box(0, h - 1, 0, w, h, d, vox.stone(top, 3, shade(hx(top), -0.15) and "#a89a80"))
    return Prop(v)


def shelf_wall(w=18, h=22, kind="bottles", seed=10) -> Prop:
    """A wall shelf unit (back against z=0) with rows of things."""
    v = _v(w, h, 5, seed)
    wood = vox.flat(WOOD_D, 5)
    v.box(0, 0, 0, 1, h, 5, wood)
    v.box(w - 1, 0, 0, w, h, 5, wood)
    v.box(0, 0, 0, w, h, 1, vox.planks(WOOD, "x", 3))
    rng = np.random.default_rng(seed)
    for y in range(0, h - 1, 6):
        v.box(0, y, 0, w, y + 1, 5, vox.flat(WOOD_L, 5))
        x = 1
        while x < w - 2:
            if kind == "bottles":
                col = hx(rng.choice(["#3a6a4a", "#6a3a2a", "#8a7a3a", "#3a4a6a", "#aa5a2a"]))
                bh = int(rng.integers(3, 5))
                v.box(x, y + 1, 2, x + 1, y + 1 + bh, 3, vox.flat(col, 8))
                v.box(x, y + 1 + bh, 2, x + 1, y + 2 + bh, 3, vox.flat("#c8b090", 3))
                x += int(rng.integers(1, 3))
            elif kind == "books":
                col = hx(rng.choice(["#7a2a2a", "#2a4a6a", "#4a6a3a", "#8a6a2a", "#5a3a5a", "#d8c8a8"]))
                bh = int(rng.integers(3, 6))
                v.box(x, y + 1, 1, x + 1, y + 1 + min(bh, 5), 4, vox.flat(col, 6))
                x += 1
                if rng.random() < 0.08:
                    x += 2
            elif kind == "jars":
                col = hx(rng.choice(["#d89a4a", "#c84a3a", "#e8d070", "#8aa84a", "#f0e8d8"]))
                v.box(x, y + 1, 1, x + 2, y + 4, 3, vox.flat(col, 8))
                v.box(x, y + 4, 1, x + 2, y + 5, 3, vox.flat("#8a6a4a", 3))
                x += 3
            elif kind == "bowls":
                v.box(x, y + 1, 1, x + 3, y + 2, 4, vox.flat(CREAM, 4))
                v.box(x, y + 2, 1, x + 3, y + 3, 4, vox.flat(CREAM, 4))
                x += 4
            else:
                x += 2
    return Prop(v)


def bookshelf(w=14, h=24, seed=11) -> Prop:
    p = shelf_wall(w, h, "books", seed)
    v = p.vol
    v.box(0, h - 1, 0, w, h, 5, vox.flat(WOOD_D, 4))
    return p


def fireplace(w=20, h=30, d=8, stone="#8f877c", seed=12, lit=True) -> Prop:
    v = _v(w, h, d, seed)
    st = vox.stone(stone, 3, "#5a544c", seed)
    v.box(0, 0, 0, w, h, d - 2, st)
    v.box(0, 0, 0, w, 3, d, st)
    v.box(0, 14, 0, w, 16, d, vox.planks(WOOD_D, "x", 2))      # mantel
    v.clear(4, 3, 2, w - 4, 12, d)                             # firebox
    v.box(4, 3, 0, w - 4, 12, 2, vox.flat("#2a2422", 6))
    v.box(5, 3, 2, w - 5, 4, d - 1, vox.flat("#3a2e2a", 6))
    if lit:
        for i, cx in enumerate((w / 2 - 3, w / 2, w / 2 + 3)):
            v.box(int(cx) - 1, 4, 3, int(cx) + 2, 5, 6, vox.flat("#5a3a22", 4))
            flame(v, cx, 5, 4.5, 2, 4 + (i == 1) * 2, seed + i)
        v.box(5, 4, 2, w - 5, 5, d - 1, vox.flat("#ff6a20", 20), emit=180)
    # Mantel clutter: candles, a jar, a little clock.
    v.box(2, 16, 2, 3, 19, 3, vox.flat(CREAM, 2))
    v.box(2, 19, 2, 3, 20, 3, FLAME[1], emit=255)
    v.box(w - 5, 16, 1, w - 2, 20, 4, vox.flat(BRASS, 6))
    v.box(w - 4, 17, 4, w - 3, 19, 4, vox.flat(CREAM, 2))
    p = Prop(v, tag="hearth")
    if lit:
        p.light(w / 2, 8, d + 3, 70, "#ff9a4a", 2.6, 0.6, tag="hearth")
    p.light(2.5, 20.5, 2.5, 14, "#ffcf80", 0.7, 0.4)
    return p


def stove(w=14, h=8, d=9, seed=13) -> Prop:
    v = _v(w, h + 1, d, seed)
    v.box(0, 0, 0, w, h, d, vox.stone("#6e6660", 2, "#4a4440", seed))
    v.box(0, h - 1, 0, w, h, d, vox.flat(IRON, 6))
    v.box(2, 1, d - 1, w - 2, 4, d, vox.flat("#1e1a1a", 4))
    v.box(3, 1, d - 1, w - 3, 3, d, vox.flat("#ff6a20", 20), emit=200)
    p = Prop(v)
    p.light(w / 2, 2, d + 2, 22, "#ff8a3a", 1.0, 0.6)
    return p


def pot(r=5.5, h=8, seed=14) -> Prop:
    """The Infinite Pot: an iron cauldron with a glowing broth. Tag 'pot' lets the scene tint its glow."""
    d = int(r * 2) + 3
    v = _v(d, h + 3, d, seed)
    c = d / 2
    for y in range(h):
        rr = r - (0.0 if 1 < y < h - 1 else 0.8)
        v.cylinder(c, c, rr, y, y + 1, vox.flat("#2e2a30", 8))
    v.cylinder(c, c, r + 0.6, h - 1, h, vox.flat("#4a4450", 6))   # lip
    v.cylinder(c, c, r - 1.2, h - 1, h, vox.flat("#f0b050", 18), emit=230)
    v.cylinder(c, c, r - 2.6, h - 1, h, vox.flat("#ffe090", 12), emit=255)
    # Handles and a ladle.
    v.box(0, h - 3, int(c) - 1, 1, h - 1, int(c) + 1, vox.flat(IRON, 4))
    v.box(d - 1, h - 3, int(c) - 1, d, h - 1, int(c) + 1, vox.flat(IRON, 4))
    v.box(int(c) + 2, h - 1, int(c) - 1, int(c) + 3, h + 3, int(c), vox.flat(WOOD_L, 4))
    p = Prop(v, tag="pot")
    p.light(c, h + 4, c, 46, "#ffb050", 2.0, 0.25, tag="pot")
    return p


def lantern_hang(chain=6, color="#ffcf7a", seed=15) -> Prop:
    v = _v(5, chain + 6, 5, seed)
    v.box(2, 6, 2, 3, chain + 6, 3, vox.flat(IRON, 3))
    v.box(0, 5, 0, 5, 6, 5, vox.flat(IRON, 4))
    v.box(0, 0, 0, 5, 1, 5, vox.flat(IRON, 4))
    for (x, z) in ((0, 0), (4, 0), (0, 4), (4, 4)):
        v.box(x, 1, z, x + 1, 5, z + 1, vox.flat(IRON, 3))
    v.box(1, 1, 1, 4, 5, 4, vox.flat(color, 10), emit=230)
    p = Prop(v)
    p.light(2.5, 3, 2.5, 34, color, 1.4, 0.2, when="always")
    return p


def wall_lamp(color="#ffd08a", seed=16) -> Prop:
    v = _v(4, 7, 5, seed)
    v.box(1, 2, 0, 3, 3, 3, vox.flat(IRON, 3))
    v.box(0, 3, 2, 4, 4, 5, vox.flat(IRON, 3))
    v.box(1, 4, 3, 3, 7, 5, vox.flat(color, 8), emit=230)
    p = Prop(v)
    p.light(2, 5, 4, 30, color, 1.2, 0.15)
    return p


def candle(seed=17) -> Prop:
    v = _v(3, 6, 3, seed)
    v.box(0, 0, 0, 3, 1, 3, vox.flat(BRASS, 4))
    v.box(1, 1, 1, 2, 4, 2, vox.flat(CREAM, 2))
    v.box(1, 4, 1, 2, 5, 2, FLAME[1], emit=255)
    v.box(1, 5, 1, 2, 6, 2, FLAME[0], emit=255)
    p = Prop(v)
    p.light(1.5, 5, 1.5, 16, "#ffbf6a", 0.9, 0.5)
    return p


def chandelier(seed=18) -> Prop:
    v = _v(17, 14, 17, seed)
    v.box(8, 4, 8, 9, 14, 9, vox.flat(IRON, 3))
    ring = vox.flat(WOOD_D, 4)
    for a in range(0, 360, 8):
        x = 8.5 + 7 * math.cos(math.radians(a))
        z = 8.5 + 7 * math.sin(math.radians(a))
        v.box(int(x), 2, int(z), int(x) + 1, 3, int(z) + 1, ring)
    for a in range(0, 360, 60):
        x = int(8.5 + 7 * math.cos(math.radians(a)))
        z = int(8.5 + 7 * math.sin(math.radians(a)))
        v.box(x, 3, z, x + 1, 5, z + 1, vox.flat(CREAM, 2))
        v.box(x, 5, z, x + 1, 6, z + 1, FLAME[1], emit=255)
    for k in range(4):
        a = math.radians(45 + k * 90)
        for t in range(0, 7):
            x = int(8.5 + t * math.cos(a))
            z = int(8.5 + t * math.sin(a))
            v.box(x, 2 + t // 3, z, x + 1, 3 + t // 3, z + 1, vox.flat(IRON, 3))
    p = Prop(v, tag="chandelier")
    p.light(8.5, 5, 8.5, 60, "#ffc070", 1.8, 0.25)
    return p


def rug(w=24, d=16, col="#8a3a3a", col2="#d8b060", seed=19) -> Prop:
    v = _v(w, 1, d, seed)
    v.box(0, 0, 0, w, 1, d, vox.flat(col2, 6))
    v.box(1, 0, 1, w - 1, 1, d - 1, vox.flat(col, 6))
    v.box(3, 0, 3, w - 3, 1, d - 3, vox.flat(shade(hx(col), 0.2), 6))
    for x in range(4, w - 4, 3):
        v.box(x, 0, d // 2, x + 1, 1, d // 2 + 1, vox.flat(col2, 4))
    return Prop(v)


def bed(w=14, d=24, quilt="#6a8aa8", seed=20, cot=False) -> Prop:
    v = _v(w, 14, d, seed)
    v.box(0, 0, 0, w, 5, d, vox.planks(WOOD, "z", 3))
    v.box(1, 5, 1, w - 1, 7, d - 1, vox.flat("#efe8dc", 4))
    v.box(1, 7, 6, w - 1, 8, d - 1, vox.cloth(quilt, shade(hx(quilt), 0.3) and "#e8dcc0", 3))
    v.box(1, 5, 6, w - 1, 7, 7, vox.cloth(quilt, None))
    v.box(2, 7, 1, w - 2, 9, 5, vox.flat("#f6f2ea", 4))  # pillow
    if not cot:
        v.box(0, 0, 0, w, 14, 1, vox.planks(WOOD_D, "x", 2))
        v.box(0, 0, d - 1, w, 8, d, vox.planks(WOOD_D, "x", 2))
    return Prop(v)


def couch(w=20, col="#7a5a8a", seed=21) -> Prop:
    v = _v(w, 11, 8, seed)
    m = vox.cloth(col, None)
    v.box(0, 0, 0, w, 3, 8, vox.flat(WOOD_D, 4))
    v.box(0, 3, 0, w, 5, 8, m)
    v.box(0, 5, 0, w, 11, 3, m)
    v.box(0, 3, 0, 3, 8, 8, m)
    v.box(w - 3, 3, 0, w, 8, 8, m)
    for x in range(3, w - 3, (w - 6) // 2):
        v.box(x, 5, 3, x + 1, 6, 8, vox.flat(shade(hx(col), -0.3), 3))
    v.box(4, 5, 3, 8, 8, 5, vox.flat("#e8c070", 6))  # cushion
    return Prop(v)


def gramophone(seed=22) -> Prop:
    v = _v(9, 16, 9, seed)
    v.box(0, 0, 0, 9, 6, 9, vox.planks(WOOD_D, "x", 2))
    v.box(1, 6, 1, 8, 7, 8, vox.flat("#1a1618", 3))
    v.box(4, 7, 4, 5, 10, 5, vox.flat(BRASS, 4))
    for i in range(6):
        r = 1 + i * 0.7
        v.cylinder(4.5 + i * 0.6, 4.5 + i * 0.6, r, 10 + i, 11 + i, vox.flat(BRASS, 8))
        v.cylinder(4.5 + i * 0.6, 4.5 + i * 0.6, max(0, r - 1), 10 + i, 11 + i, vox.flat("#3a2a1a", 3))
    return Prop(v)


def telescope(seed=23) -> Prop:
    v = _v(10, 18, 10, seed)
    leg = vox.flat(WOOD_D, 4)
    for t in range(10):
        v.box(5 - t // 3, t, 5 - t // 3, 6 - t // 3, t + 1, 6 - t // 3, leg)
        v.box(5 + t // 3, t, 5 - t // 3, 6 + t // 3, t + 1, 6 - t // 3, leg)
        v.box(5, t, 5 + t // 3, 6, t + 1, 6 + t // 3, leg)
    tube = vox.flat(BRASS, 8)
    for t in range(10):
        x = 2 + t * 0.6
        y = 9 + t * 0.85
        v.box(int(x), int(y), 4, int(x) + 2, int(y) + 2, 6, tube)
    return Prop(v)


def easel(seed=24, painting="#5a8aa8") -> Prop:
    v = _v(10, 22, 6, seed)
    leg = vox.flat(WOOD_L, 4)
    for t in range(22):
        v.box(1 + t // 8, t, 3, 2 + t // 8, t + 1, 4, leg)
        v.box(8 - t // 8, t, 3, 9 - t // 8, t + 1, 4, leg)
    v.box(4, 0, 0, 5, 18, 1, leg)
    v.box(1, 8, 4, 9, 9, 5, leg)
    v.box(1, 9, 4, 9, 18, 5, vox.flat("#f2ead8", 3))
    v.box(2, 10, 5, 8, 17, 6, vox.flat(painting, 18))
    v.box(2, 10, 5, 8, 12, 6, vox.flat("#4a7a3a", 12))
    v.box(5, 14, 5, 7, 16, 6, vox.flat("#f4d060", 6))
    return Prop(v)


def notice_board(seed=25) -> Prop:
    v = _v(16, 14, 2, seed)
    v.box(0, 0, 0, 16, 14, 1, vox.flat(WOOD_D, 4))
    v.box(1, 1, 0, 15, 13, 1, vox.flat("#b08a5a", 10))
    rng = np.random.default_rng(seed)
    for _ in range(7):
        x, y = int(rng.integers(1, 12)), int(rng.integers(1, 10))
        w, h = int(rng.integers(2, 5)), int(rng.integers(2, 4))
        v.box(x, y, 1, x + w, y + h, 2, vox.flat(rng.choice(["#f2ead8", "#e8d8b0", "#f4e0c0"]), 6))
        v.box(x + w // 2, y + h - 1, 1, x + w // 2 + 1, y + h, 2, vox.flat("#c83a3a", 3))
    return Prop(v)


def chalkboard(text_rows=3, seed=26) -> Prop:
    v = _v(10, 16, 6, seed)
    for t in range(16):
        v.box(1, t, 1 + t // 6, 2, t + 1, 2 + t // 6, vox.flat(WOOD, 4))
        v.box(8, t, 1 + t // 6, 9, t + 1, 2 + t // 6, vox.flat(WOOD, 4))
    v.box(0, 6, 3, 10, 16, 4, vox.flat(WOOD_D, 4))
    v.box(1, 7, 4, 9, 15, 5, vox.flat("#2a3a32", 6))
    for r in range(text_rows):
        y = 13 - r * 2
        for x in range(2, 8):
            if (x * 7 + r * 3) % 4:
                v.box(x, y, 4, x + 1, y + 1, 5, vox.flat("#e8e4d8", 8))
    return Prop(v)


def tea_urn(seed=27) -> Prop:
    v = _v(7, 13, 7, seed)
    v.cylinder(3.5, 3.5, 3.2, 0, 1, vox.flat(BRASS, 6))
    v.cylinder(3.5, 3.5, 2.8, 1, 10, vox.flat("#b87a3a", 10))
    v.cylinder(3.5, 3.5, 1.6, 10, 12, vox.flat(BRASS, 6))
    v.box(3, 12, 3, 4, 13, 4, vox.flat(BRASS, 3))
    v.box(3, 3, 6, 4, 4, 7, vox.flat(BRASS, 3))
    return Prop(v)


def dessert_case(w=14, seed=28) -> Prop:
    v = _v(w, 12, 7, seed)
    v.box(0, 0, 0, w, 6, 7, vox.planks(WOOD_L, "x", 2))
    v.box(0, 6, 0, w, 7, 7, vox.flat(CREAM, 4))
    glass = vox.flat("#b8d8e0", 6)
    v.box(0, 7, 6, w, 12, 7, glass)
    v.box(0, 11, 0, w, 12, 7, glass)
    for i, x in enumerate(range(1, w - 3, 4)):
        col = ["#f0c8d0", "#c8844a", "#f4e0a0", "#a85a6a"][i % 4]
        v.box(x, 7, 2, x + 3, 9, 5, vox.flat(col, 8))
        v.box(x + 1, 9, 3, x + 2, 10, 4, vox.flat("#d83a3a", 3))
    p = Prop(v)
    p.light(w / 2, 10, 4, 14, "#fff0d0", 0.5)
    return p


def flower_box(w=12, seed=29) -> Prop:
    v = _v(w, 6, 4, seed)
    v.box(0, 0, 0, w, 3, 4, vox.planks(WOOD, "x", 2))
    v.box(1, 3, 1, w - 1, 4, 3, vox.soil())
    rng = np.random.default_rng(seed)
    for x in range(1, w - 1):
        h = int(rng.integers(1, 3))
        v.box(x, 4, 1 + x % 2, x + 1, 4 + h, 2 + x % 2, vox.flat("#4a7a3a", 10), flags=FLAG_FOLIAGE)
        if rng.random() < 0.6:
            v.box(x, 4 + h, 1 + x % 2, x + 1, 5 + h, 2 + x % 2,
                  vox.flat(rng.choice(["#e86a8a", "#f4d04a", "#f0f0f0", "#a87ad8", "#e8603a"]), 6), flags=FLAG_FOLIAGE)
    return Prop(v)


def plant_pot(h=10, seed=30, col="#a8583a") -> Prop:
    v = _v(9, h + 8, 9, seed)
    v.cylinder(4.5, 4.5, 3, 0, 5, vox.flat(col, 8))
    v.cylinder(4.5, 4.5, 2.4, 4, 5, vox.soil())
    rng = np.random.default_rng(seed)
    for _ in range(9):
        a = rng.uniform(0, math.tau)
        L = rng.uniform(3, h)
        for t in np.linspace(0, 1, 8):
            x = 4.5 + math.cos(a) * t * 3.5
            z = 4.5 + math.sin(a) * t * 3.5
            y = 5 + t * L
            v.box(int(x), int(y), int(z), int(x) + 1, int(y) + 1, int(z) + 1, vox.leaves("#4f8a3a", seed), flags=FLAG_FOLIAGE)
    return Prop(v)


def glow_sign(w=20, seed=31, col="#ffd27a") -> Prop:
    v = _v(w, 8, 2, seed)
    v.box(0, 0, 0, w, 8, 1, vox.planks(WOOD_D, "x", 2))
    v.box(1, 1, 1, w - 1, 7, 2, vox.flat("#3a2a24", 3))
    # A bowl-and-steam emblem in warm light.
    for x in range(3, w - 3):
        if x % 2 == 0:
            v.box(x, 3, 1, x + 1, 4, 2, vox.flat(col, 8), emit=230)
    v.box(w // 2 - 3, 4, 1, w // 2 + 3, 5, 2, vox.flat(col, 8), emit=255)
    v.box(w // 2 - 1, 5, 1, w // 2, 7, 2, vox.flat(col, 8), emit=200)
    v.box(w // 2 + 1, 5, 1, w // 2 + 2, 6, 2, vox.flat(col, 8), emit=200)
    p = Prop(v)
    p.light(w / 2, 4, 4, 26, col, 1.1, 0.05)
    return p


def mural(w=26, h=14, seed=32) -> Prop:
    """Clara's mural: the valley, the river, two small figures, a sun."""
    v = _v(w, h, 1, seed)
    v.box(0, 0, 0, w, h, 1, vox.flat("#a8c8e0", 8))
    v.box(0, 0, 0, w, h // 2, 1, vox.grass("#6a9a4a", seed, 0.05))
    v.box(0, 2, 0, w, 4, 1, vox.flat("#4a7aa8", 8))
    for x in range(w):
        hh = int(h * 0.5 + 2 + 2 * math.sin(x * 0.4))
        v.box(x, h // 2, 0, x + 1, hh, 1, vox.flat("#7a8aa8", 8))
    v.sphere(w - 5, h - 4, 0.5, 2, 2, 1, vox.flat("#f4c84a", 6))
    v.box(9, 4, 0, 10, 7, 1, vox.flat("#c84a3a", 2))
    v.box(11, 4, 0, 12, 7, 1, vox.flat("#3a5a8a", 2))
    return Prop(v)


def stage(w=24, d=14, seed=33) -> Prop:
    v = _v(w, 4, d, seed)
    v.box(0, 0, 0, w, 3, d, vox.planks(WOOD_D, "x", 3))
    v.box(0, 3, 0, w, 4, d, vox.planks(WOOD_L, "x", 3))
    v.box(0, 0, d - 1, w, 3, d, vox.flat("#7a2a2a", 6))
    return Prop(v)


def bar_taps(w=10, seed=34) -> Prop:
    v = _v(w, 8, 3, seed)
    v.box(0, 0, 0, w, 1, 3, vox.flat(BRASS, 6))
    for x in range(1, w - 1, 3):
        v.box(x, 1, 1, x + 1, 6, 2, vox.flat(BRASS, 6))
        v.box(x, 6, 1, x + 1, 8, 2, vox.flat("#2a1e1a", 3))
    return Prop(v)


def mugs(n=4, seed=35) -> Prop:
    v = _v(n * 3, 3, 3, seed)
    for i in range(n):
        v.box(i * 3, 0, 0, i * 3 + 2, 2, 2, vox.flat("#a87a4a", 6))
        v.box(i * 3, 2, 0, i * 3 + 2, 3, 2, vox.flat("#f6ecd0", 2))
    return Prop(v)


def pass_window(w=16, seed=36) -> Prop:
    v = _v(w, 18, 3, seed)
    v.box(0, 0, 0, w, 18, 1, vox.planks(WOOD_D, "x", 2))
    v.clear(2, 6, 0, w - 2, 14, 1)
    v.box(0, 5, 0, w, 6, 3, vox.flat(CREAM, 4))
    v.box(2, 6, 1, 5, 7, 3, vox.flat(CREAM, 3))
    v.box(3, 7, 1, 4, 8, 2, vox.flat("#d8973a", 6))
    v.box(w - 1, 15, 2, w, 17, 3, vox.flat(BRASS, 3))
    return Prop(v)


def dish_rack(w=10, seed=37) -> Prop:
    v = _v(w, 10, 5, seed)
    v.box(0, 0, 0, w, 6, 5, vox.flat("#8a8a90", 8))
    v.box(1, 5, 1, w - 1, 6, 4, vox.flat("#5a7a8a", 4), flags=FLAG_WATER)
    for x in range(1, w - 1, 2):
        v.box(x, 6, 2, x + 1, 10, 3, vox.flat(CREAM, 3))
    return Prop(v)


def cellar_door(seed=38) -> Prop:
    v = _v(10, 2, 8, seed)
    v.box(0, 0, 0, 10, 1, 8, vox.planks(WOOD_D, "z", 2))
    v.box(4, 1, 3, 6, 2, 4, vox.flat(IRON, 3))
    return Prop(v)


def coat_rack(seed=39) -> Prop:
    v = _v(6, 20, 6, seed)
    v.box(2, 0, 2, 4, 1, 4, vox.flat(WOOD_D, 3))
    v.box(2, 1, 2, 3, 20, 3, vox.flat(WOOD_D, 3))
    v.box(0, 18, 2, 6, 19, 3, vox.flat(WOOD_D, 3))
    v.box(0, 11, 1, 2, 18, 4, vox.flat("#5a3a4a", 6))
    v.box(4, 13, 2, 6, 18, 4, vox.flat("#3a5a5a", 6))
    return Prop(v)


def clock_tall(seed=40) -> Prop:
    v = _v(7, 26, 5, seed)
    v.box(0, 0, 0, 7, 26, 5, vox.planks(WOOD_D, "z", 2))
    v.box(1, 18, 4, 6, 24, 5, vox.flat(CREAM, 3))
    v.box(3, 20, 4, 4, 23, 5, vox.flat("#1a1a1a", 2))
    v.box(2, 6, 4, 5, 15, 5, vox.flat("#3a2a1a", 3))
    v.box(3, 7, 4, 4, 9, 5, vox.flat(BRASS, 4))
    return Prop(v)


def piano(seed=41) -> Prop:
    v = _v(20, 16, 8, seed)
    v.box(0, 0, 0, 20, 16, 4, vox.planks("#2a1e1e", "x", 2))
    v.box(0, 7, 0, 20, 9, 8, vox.flat("#2a1e1e", 4))
    v.box(1, 9, 4, 19, 10, 8, vox.flat("#f4f0e8", 3))
    for x in range(2, 19, 2):
        v.box(x, 10, 4, x + 1, 11, 6, vox.flat("#141010", 2))
    for (x, z) in ((1, 6), (18, 6)):
        v.box(x, 0, z, x + 1, 7, z + 1, vox.flat("#2a1e1e", 3))
    return Prop(v)


# ====================================================================== outdoor
def tree(h=34, r=11, trunk="#6a4a32", leaf="#4f7a3a", seed=50, blossom: str | None = None) -> Prop:
    w = int(r * 2.6) + 4
    v = _v(w, h + int(r) + 4, w, seed)
    c = w / 2
    bark = vox.flat(trunk, 10)
    for y in range(int(h * 0.65)):
        rr = 2.2 - y / h + (1.2 if y < 2 else 0)
        v.cylinder(c, c, rr, y, y + 1, bark)
    rng = np.random.default_rng(seed)
    # Branches
    for k in range(4):
        a = rng.uniform(0, math.tau)
        for t in range(int(r * 0.7)):
            x = c + math.cos(a) * t * 0.8
            z = c + math.sin(a) * t * 0.8
            y = h * 0.45 + t * 0.6
            v.box(int(x), int(y), int(z), int(x) + 1, int(y) + 1, int(z) + 1, bark)
    lm = vox.leaves(leaf, seed)
    blobs = [(c, h * 0.78, c, r)]
    for _ in range(7):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(r * 0.4, r * 0.8)
        blobs.append((c + math.cos(a) * d, h * 0.62 + rng.uniform(0, r * 0.7), c + math.sin(a) * d, r * rng.uniform(0.5, 0.75)))
    for (x, y, z, rr) in blobs:
        v.sphere(x, y, z, rr, rr * 0.75, rr, lm, flags=FLAG_FOLIAGE)
    if blossom:
        sx, sy, sz = v.shape
        surf = v.solid & (v.flags == FLAG_FOLIAGE)
        pick = surf & (rng.random(surf.shape) < 0.08)
        v.color[pick] = hx(blossom)
    return Prop(v)


def willow(h=34, seed=51) -> Prop:
    p = tree(h, 13, "#5a4434", "#7a9a4a", seed)
    v = p.vol
    rng = np.random.default_rng(seed)
    sx, sy, sz = v.shape
    lm = vox.leaves("#8aaa52", seed + 1)
    # Hanging fronds.
    for _ in range(90):
        x, z = int(rng.integers(2, sx - 2)), int(rng.integers(2, sz - 2))
        col = v.solid[x, :, z]
        if not col.any():
            continue
        top = int(np.nonzero(col)[0].min())
        L = int(rng.integers(6, 16))
        v.box(x, max(2, top - L), z, x + 1, top, z + 1, lm, flags=FLAG_FOLIAGE)
    return p


def bush(w=10, h=6, col="#4a7a3a", seed=52, flowers: str | None = None) -> Prop:
    v = _v(w + 2, h + 2, w + 2, seed)
    v.sphere(w / 2 + 1, h / 2, w / 2 + 1, w / 2, h / 2 + 1, w / 2 * 0.8, vox.leaves(col, seed), flags=FLAG_FOLIAGE)
    v.clear(0, 0, 0, w + 2, 0 + 0, w + 2)
    if flowers:
        rng = np.random.default_rng(seed)
        m = v.solid & (rng.random(v.solid.shape) < 0.07)
        v.color[m] = hx(flowers)
    return Prop(v)


def flowers_patch(w=10, d=6, seed=53) -> Prop:
    v = _v(w, 4, d, seed)
    rng = np.random.default_rng(seed)
    for x in range(w):
        for z in range(d):
            if rng.random() < 0.45:
                h = int(rng.integers(1, 3))
                v.box(x, 0, z, x + 1, h, z + 1, vox.flat("#5a8a3a", 12), flags=FLAG_FOLIAGE)
                if rng.random() < 0.5:
                    v.box(x, h, z, x + 1, h + 1, z + 1, vox.flat(rng.choice(["#f4f0e0", "#f4c84a", "#e88aa8", "#a8b8f0", "#e8603a"]), 6),
                          flags=FLAG_FOLIAGE)
    return Prop(v)


def lamppost(h=30, color="#ffd08a", seed=54) -> Prop:
    v = _v(7, h + 6, 7, seed)
    v.box(2, 0, 2, 5, 2, 5, vox.flat(IRON, 4))
    v.box(3, 2, 3, 4, h, 4, vox.flat(IRON, 4))
    v.box(1, h, 1, 6, h + 1, 6, vox.flat(IRON, 4))
    v.box(2, h + 1, 2, 5, h + 4, 5, vox.flat(color, 10), emit=240)
    v.box(1, h + 4, 1, 6, h + 5, 6, vox.flat(IRON, 4))
    v.box(3, h + 5, 3, 4, h + 6, 4, vox.flat(IRON, 4))
    p = Prop(v, tag="lamp")
    p.light(3.5, h + 2.5, 3.5, 46, color, 1.6, 0.08, when="dusk")
    return p


def pushcart(seed=55, canopy="#b4563a") -> Prop:
    """The tier-0 handcart, with the pot on it."""
    v = _v(24, 26, 12, seed)
    wood = vox.planks(WOOD, "x", 2, seed)
    v.box(0, 5, 1, 22, 12, 11, wood)
    v.box(0, 12, 1, 22, 13, 11, vox.planks(WOOD_L, "x", 2))
    for (x, z) in ((5, 0), (5, 11)):
        for a in range(0, 360, 15):
            wx = x + 4 * math.cos(math.radians(a))
            wy = 5 + 4 * math.sin(math.radians(a))
            v.box(int(wx), int(wy), z, int(wx) + 1, int(wy) + 1, z + 1, vox.flat(WOOD_D, 4))
        v.box(x, 5, z, x + 1, 6, z + 1, vox.flat(IRON, 2))
    v.box(22, 8, 2, 24, 9, 3, vox.flat(WOOD_D, 3))
    v.box(22, 8, 9, 24, 9, 10, vox.flat(WOOD_D, 3))
    # Canopy on poles.
    for (x, z) in ((1, 1), (20, 1), (1, 10), (20, 10)):
        v.box(x, 13, z, x + 1, 23, z + 1, vox.flat(WOOD_D, 3))
    for x in range(0, 22):
        y = 23 + (1 if 4 < x < 17 else 0)
        v.box(x, y, 0, x + 1, y + 1, 12, vox.cloth(canopy, "#efe6d2", 3))
    for x in range(0, 22, 2):
        v.box(x, 22, 11, x + 1, 23, 12, vox.cloth(canopy, None))
    return Prop(v)


def stall_frame(w=34, d=12, canopy="#3a6a8a", seed=56, counter_col=WOOD, counter: bool = True) -> Prop:
    v = _v(w, 30, d + 2, seed)
    if counter:
        v.box(0, 0, d - 6, w, 10, d, vox.planks(counter_col, "x", 2))
        v.box(0, 10, d - 7, w, 11, d + 1, vox.planks(WOOD_L, "x", 2))
    for (x, z) in ((0, 0), (w - 1, 0), (0, d), (w - 1, d)):
        v.box(x, 0, z, x + 1, 26, z + 1, vox.flat(WOOD_D, 4))
    for z in range(0, d + 2):
        y = 26 + (d + 2 - z) // 4
        v.box(0, y, z, w, y + 1, z + 1, vox.cloth(canopy, "#efe6d2", 4))
    for x in range(0, w, 2):
        v.box(x, 25, d + 1, x + 1, 26, d + 2, vox.cloth(canopy, None))
    return Prop(v, tag="canopy")


def produce(seed=57, kinds=("#c83a2a", "#e8a03a", "#5a8a3a", "#e8d04a")) -> Prop:
    v = _v(12, 4, 6, seed)
    rng = np.random.default_rng(seed)
    for i, col in enumerate(kinds):
        x = i * 3
        v.box(x, 0, 0, x + 3, 1, 6, vox.planks(WOOD_L, "z", 2))
        for _ in range(8):
            px, pz = x + int(rng.integers(0, 3)), int(rng.integers(0, 6))
            v.box(px, 1, pz, px + 1, 2 + int(rng.random() < 0.3), pz + 1, vox.flat(col, 14))
    return Prop(v)


def flower_buckets(seed=58) -> Prop:
    v = _v(16, 10, 6, seed)
    rng = np.random.default_rng(seed)
    for i in range(4):
        x = i * 4
        v.cylinder(x + 2, 3, 1.8, 0, 4, vox.flat("#7a8a90", 8))
        col = ["#e86a8a", "#f4d04a", "#f4f0f0", "#a87ad8"][i]
        for _ in range(10):
            px, pz = x + 2 + int(rng.integers(-2, 2)), 3 + int(rng.integers(-2, 2))
            h = int(rng.integers(5, 9))
            v.box(px, 4, pz, px + 1, h, pz + 1, vox.flat("#4a7a3a", 8), flags=FLAG_FOLIAGE)
            v.box(px, h, pz, px + 1, h + 1, pz + 1, vox.flat(col, 8), flags=FLAG_FOLIAGE)
    return Prop(v)


def fence(w=20, seed=59) -> Prop:
    v = _v(w, 8, 1, seed)
    for x in range(0, w, 4):
        v.box(x, 0, 0, x + 1, 8, 1, vox.flat(WOOD, 6))
    v.box(0, 5, 0, w, 6, 1, vox.flat(WOOD, 6))
    v.box(0, 2, 0, w, 3, 1, vox.flat(WOOD, 6))
    return Prop(v)


def swing(seed=60) -> Prop:
    v = _v(18, 26, 6, seed)
    v.box(0, 25, 2, 18, 26, 4, vox.flat(WOOD_D, 4))
    for x in (3, 14):
        v.box(x, 6, 3, x + 1, 25, 4, vox.flat("#c8b090", 3))
    v.box(2, 5, 1, 16, 6, 6, vox.planks(WOOD_L, "x", 2))
    v.box(2, 6, 1, 16, 11, 2, vox.planks(WOOD_L, "x", 2))
    return Prop(v)


def blanket(seed=61) -> Prop:
    v = _v(20, 4, 14, seed)
    v.box(0, 0, 0, 20, 1, 14, vox.cloth("#c84a4a", "#f2ece0", 3))
    v.box(14, 1, 2, 19, 5, 6, vox.planks("#b08050", "x", 1))
    v.box(14, 4, 3, 19, 5, 5, vox.flat("#d8b080", 4))
    v.box(4, 1, 8, 6, 3, 10, vox.flat("#6a2a3a", 6))
    return Prop(v)


def crane(seed=62) -> Prop:
    v = _v(26, 40, 10, seed)
    wood = vox.flat(WOOD_D, 5)
    v.box(3, 0, 3, 7, 36, 7, wood)
    for t in range(0, 24):
        v.box(5 + t, 34 - t // 6, 4, 6 + t, 36 - t // 6, 6, wood)
    v.box(24, 6, 5, 25, 32, 6, vox.flat("#c8b090", 3))
    v.box(21, 2, 2, 27, 7, 8, vox.planks("#9a6a3c", "x", 2))
    return Prop(v)


def barge(w=40, seed=63) -> Prop:
    v = _v(w, 14, 14, seed)
    for y in range(6):
        inset = max(0, 2 - y)
        v.box(inset * 2, y, inset, w - inset * 2, y + 1, 14 - inset, vox.planks("#6a4a32", "x", 2))
    v.clear(2, 3, 2, w - 2, 6, 12)
    v.box(2, 3, 2, w - 2, 4, 12, vox.planks(WOOD_L, "x", 2))
    v.box(8, 4, 3, 16, 10, 11, vox.planks("#8a5a38", "z", 2))
    v.box(8, 10, 3, 16, 11, 11, vox.flat("#5a3a2a", 4))
    for (x, z) in ((20, 4), (26, 5), (22, 8)):
        v.box(x, 4, z, x + 5, 9, z + 4, vox.planks("#9a6a3c", "x", 2))
    v.box(30, 4, 5, 31, 13, 6, vox.flat(WOOD_D, 3))
    p = Prop(v, tag="barge")
    p.light(30.5, 13, 5.5, 26, "#ffc070", 0.9, 0.15, when="dusk")
    return p


def rope_coil(seed=64) -> Prop:
    v = _v(6, 3, 6, seed)
    v.cylinder(3, 3, 2.8, 0, 2, vox.flat("#c8a878", 10))
    v.cylinder(3, 3, 1.2, 1, 2, vox.flat("#8a6a48", 4))
    return Prop(v)


def bollard(seed=65) -> Prop:
    v = _v(4, 5, 4, seed)
    v.cylinder(2, 2, 1.6, 0, 4, vox.flat(IRON, 6))
    v.cylinder(2, 2, 1.9, 4, 5, vox.flat(IRON, 6))
    return Prop(v)


def street_sign(text_col="#f2ead8", board="#3a5a4a", seed=66) -> Prop:
    v = _v(16, 7, 2, seed)
    v.box(0, 0, 0, 16, 7, 1, vox.flat(board, 6))
    v.box(1, 1, 1, 15, 6, 2, vox.flat(shade(hx(board), -0.2), 4))
    for x in range(2, 14):
        if x % 3:
            v.box(x, 3, 1, x + 1, 4, 2, vox.flat(text_col, 4))
    return Prop(v)


def awning(w=20, col="#b4563a", seed=67) -> Prop:
    v = _v(w, 5, 7, seed)
    for z in range(7):
        y = 4 - z // 2
        v.box(0, y, z, w, y + 1, z + 1, vox.cloth(col, "#efe6d2", 3))
    for x in range(0, w, 2):
        v.box(x, 0, 6, x + 1, 1, 7, vox.cloth(col, None))
    return Prop(v)


def window(w=12, h=14, frame=WOOD_D, lit=True, curtains: str | None = "#c85a4a", seed=68) -> Prop:
    """A window set into a wall that runs along x (glass at z=0..1). Emissive panes at night."""
    v = _v(w, h, 2, seed)
    v.box(0, 0, 0, w, h, 2, vox.flat(frame, 4))
    v.box(1, 1, 0, w - 1, h - 1, 1, vox.flat("#ffd890" if lit else "#7a9ab0", 10), emit=180 if lit else 0)
    v.box(w // 2, 1, 0, w // 2 + 1, h - 1, 2, vox.flat(frame, 3))
    v.box(1, h // 2, 0, w - 1, h // 2 + 1, 2, vox.flat(frame, 3))
    if curtains:
        v.box(1, 1, 1, 3, h - 1, 2, vox.cloth(curtains, None))
        v.box(w - 3, 1, 1, w - 1, h - 1, 2, vox.cloth(curtains, None))
    return Prop(v)


def rowboat(seed=69) -> Prop:
    v = _v(20, 5, 8, seed)
    for y in range(4):
        inset = 3 - y
        v.box(inset * 2, y, max(0, inset - 1), 20 - inset * 2, y + 1, 8 - max(0, inset - 1), vox.planks("#7a5236", "x", 2))
    v.clear(3, 2, 2, 17, 4, 6)
    v.box(9, 2, 1, 11, 3, 7, vox.flat(WOOD_L, 3))
    return Prop(v)


def fishing_rod(seed=70) -> Prop:
    v = _v(16, 14, 2, seed)
    for t in range(16):
        v.box(t, int(t * 0.8), 0, t + 1, int(t * 0.8) + 1, 1, vox.flat(WOOD_L, 3))
    return Prop(v)


def bucket(seed=71) -> Prop:
    v = _v(5, 5, 5, seed)
    v.cylinder(2.5, 2.5, 2.2, 0, 4, vox.flat("#8a8a90", 8))
    v.cylinder(2.5, 2.5, 1.4, 3, 4, vox.flat("#4a6a7a", 4), flags=FLAG_WATER)
    return Prop(v)


def desk(w=18, seed=72, papers=True) -> Prop:
    v = _v(w, 12, 9, seed)
    v.box(0, 7, 0, w, 8, 9, vox.planks(WOOD_D, "x", 3))
    v.box(0, 0, 0, 5, 7, 9, vox.planks(WOOD_D, "z", 2))
    v.box(w - 5, 0, 0, w, 7, 9, vox.planks(WOOD_D, "z", 2))
    for y in (2, 5):
        v.box(1, y, 8, 4, y + 1, 9, vox.flat(BRASS, 2))
    if papers:
        v.box(3, 8, 2, 8, 9, 6, vox.flat("#f2ead8", 6))
        v.box(9, 8, 3, 13, 10, 6, vox.planks("#6a2a2a", "x", 1))
        v.box(w - 4, 8, 2, w - 3, 11, 3, vox.flat(CREAM, 2))
        v.box(w - 4, 11, 2, w - 3, 12, 3, FLAME[1], emit=255)
    p = Prop(v, tag="desk")
    if papers:
        p.light(w - 3.5, 11.5, 2.5, 18, "#ffc070", 0.8, 0.5)
    return p


def cabinet(w=12, h=20, seed=73) -> Prop:
    v = _v(w, h, 6, seed)
    v.box(0, 0, 0, w, h, 6, vox.planks(WOOD_D, "z", 2))
    for y in range(2, h - 2, 4):
        v.box(1, y, 6 - 1, w - 1, y + 3, 6, vox.flat(WOOD, 4))
        v.box(w // 2, y + 1, 5, w // 2 + 1, y + 2, 6, vox.flat(BRASS, 2))
    return Prop(v)


def kitchen_wall(w=26, seed=74) -> Prop:
    """Pans and herbs on a rack, for a back wall."""
    v = _v(w, 10, 3, seed)
    v.box(0, 8, 0, w, 9, 2, vox.flat(IRON, 4))
    rng = np.random.default_rng(seed)
    for x in range(1, w - 3, 4):
        if rng.random() < 0.6:
            v.box(x + 1, 6, 1, x + 2, 8, 2, vox.flat(IRON, 2))
            v.box(x, 2, 1, x + 3, 6, 2, vox.flat(rng.choice(["#b87a3a", "#3a3a40", "#c8884a"]), 6))
        else:
            v.box(x + 1, 3, 1, x + 2, 8, 2, vox.flat("#6a8a4a", 12), flags=FLAG_FOLIAGE)
            v.box(x, 2, 1, x + 3, 4, 2, vox.flat("#8aaa5a", 12), flags=FLAG_FOLIAGE)
    return Prop(v)


def bowl_stack(seed=75) -> Prop:
    v = _v(4, 4, 4, seed)
    for y in range(4):
        v.box(0, y, 0, 4, y + 1, 4, vox.flat(CREAM if y % 2 == 0 else "#e8dcc4", 3))
    return Prop(v)


def bread_basket(seed=76) -> Prop:
    v = _v(7, 4, 5, seed)
    v.box(0, 0, 0, 7, 2, 5, vox.planks("#b08a5a", "x", 1))
    for x in (1, 3, 5):
        v.sphere(x + 0.5, 2.5, 2.5, 1.2, 1, 2, vox.flat("#d8a050", 8))
    return Prop(v)


def herb_pots(seed=77) -> Prop:
    v = _v(12, 6, 3, seed)
    for i in range(3):
        x = i * 4
        v.box(x, 0, 0, x + 3, 2, 3, vox.flat("#a8583a", 6))
        v.box(x, 2, 0, x + 3, 5, 3, vox.leaves("#5a9a4a", seed + i), flags=FLAG_FOLIAGE)
    return Prop(v)


def well(seed=78) -> Prop:
    v = _v(14, 22, 14, seed)
    v.cylinder(7, 7, 6.5, 0, 6, vox.stone("#8a8278", 2))
    v.cylinder(7, 7, 5, 4, 6, vox.flat("#2a4a5a", 4), flags=FLAG_WATER)
    v.box(1, 6, 6, 2, 18, 8, vox.flat(WOOD_D, 3))
    v.box(12, 6, 6, 13, 18, 8, vox.flat(WOOD_D, 3))
    for x in range(0, 14):
        y = 18 + min(x, 13 - x) // 2
        v.box(x, y, 3, x + 1, y + 1, 11, vox.roof("#7a3a2e"))
    return Prop(v)


def mailbox(seed=79) -> Prop:
    v = _v(5, 13, 5, seed)
    v.box(2, 0, 2, 3, 8, 3, vox.flat(WOOD_D, 3))
    v.box(0, 8, 0, 5, 13, 5, vox.flat("#b03a2e", 6))
    v.box(1, 11, 5 - 1, 4, 12, 5, vox.flat("#1a1a1a", 2))
    return Prop(v)


def bunting(w=60, seed=80) -> Prop:
    v = _v(w, 6, 1, seed)
    cols = ["#c84a3a", "#e8c04a", "#4a8aa8", "#6aa84a", "#f2ece0"]
    for x in range(w):
        sag = int(3 * math.sin(x / (w - 1) * math.pi))
        y = 5 - sag
        v.box(x, y, 0, x + 1, y + 1, 1, vox.flat("#3a2e2a", 2))
        if x % 4 == 1:
            c = cols[(x // 4) % len(cols)]
            v.box(x, y - 2, 0, x + 2, y, 1, vox.flat(c, 6))
    return Prop(v)


# ====================================================================== wear, mess and mending
def weeds(w=14, d=10, seed=81) -> Prop:
    """Scraggly grass, thistles and dandelions that creep in when nobody pulls them."""
    v = _v(w, 9, d, seed)
    rng = np.random.default_rng(seed)
    for _ in range(int(w * d * 0.45)):
        x, z = int(rng.integers(0, w)), int(rng.integers(0, d))
        edge = min(x, z, w - 1 - x, d - 1 - z)
        h = int(rng.integers(2, 5 + min(3, edge)))
        c = shade(hx(rng.choice(["#5e7a32", "#6e8a3a", "#7a8a40", "#4e6a2e"])), rng.uniform(-0.2, 0.2))
        v.box(x, 0, z, x + 1, h, z + 1, c, flags=FLAG_FOLIAGE)
        if rng.random() < 0.12:
            v.box(x, h, z, x + 1, h + 1, z + 1, hx(rng.choice(["#f4d04a", "#a87ad8", "#f4f0e0"])), flags=FLAG_FOLIAGE)
    return Prop(v)


def litter(w=10, d=8, seed=82) -> Prop:
    """Napkins, a crushed cup, a fish bone, crumbs: what a busy day leaves behind."""
    v = _v(w, 2, d, seed)
    rng = np.random.default_rng(seed)
    for _ in range(int(w * d * 0.12)):
        x, z = int(rng.integers(0, w - 1)), int(rng.integers(0, d - 1))
        c = hx(rng.choice(["#efe8dc", "#d8c8a8", "#c8a070", "#e8e0d0", "#a86a4a", "#f4f0e8"]))
        ww, dd = int(rng.integers(1, 3)), int(rng.integers(1, 3))
        v.box(x, 0, z, x + ww, 1, z + dd, c)
        if rng.random() < 0.15:
            v.box(x, 1, z, x + 1, 2, z + 1, shade(c, -0.2))
    return Prop(v)


def puddle(w=14, d=9, seed=83) -> Prop:
    v = _v(w, 1, d, seed)
    X, Z = np.meshgrid(np.arange(w) + 0.5, np.arange(d) + 0.5, indexing="ij")
    rng = np.random.default_rng(seed)
    r = ((X - w / 2) / (w / 2)) ** 2 + ((Z - d / 2) / (d / 2)) ** 2 + rng.uniform(-0.15, 0.15, X.shape)
    mask = (r < 1.0)[:, None, :]
    v.mask_fill(mask, (0, 0, 0), vox.water("#4a5a5e"), flags=FLAG_WATER)
    return Prop(v)


def spill(w=8, d=6, col="#8a5a2e", seed=84) -> Prop:
    """A sticky stain on the floorboards (soup, cider, something)."""
    v = _v(w, 1, d, seed)
    X, Z = np.meshgrid(np.arange(w) + 0.5, np.arange(d) + 0.5, indexing="ij")
    rng = np.random.default_rng(seed)
    r = ((X - w / 2) / (w / 2)) ** 2 + ((Z - d / 2) / (d / 2)) ** 2 + rng.uniform(-0.3, 0.3, X.shape)
    v.mask_fill((r < 0.9)[:, None, :], (0, 0, 0), vox.flat(col, 10))
    return Prop(v)


def cobweb(s=10, seed=85) -> Prop:
    """Grey threads strung across a corner (modelled against the walls at x=0, z=0)."""
    v = _v(s, s, s, seed)
    c = vox.flat("#d8d8dc", 6)
    for t in range(s):
        v.box(t, s - 1 - t, 0, t + 1, s - t, 1, c)
        v.box(0, s - 1 - t, t, 1, s - t, t + 1, c)
        v.box(t, s - 1, t, t + 1, s, t + 1, c)
    for k in range(2, s, 3):
        for t in range(k):
            v.box(k - t, s - 1, t, k - t + 1, s, t + 1, c)
    return Prop(v)


def leaf_pile(w=14, d=10, seed=86) -> Prop:
    v = _v(w, 4, d, seed)
    rng = np.random.default_rng(seed)
    for _ in range(int(w * d * 0.8)):
        x, z = int(rng.integers(0, w)), int(rng.integers(0, d))
        cx, cz = abs(x - w / 2) / (w / 2), abs(z - d / 2) / (d / 2)
        h = max(1, int(3.5 * (1 - max(cx, cz)) + rng.uniform(-0.5, 0.8)))
        c = hx(rng.choice(["#c8642a", "#e0902e", "#b0442a", "#d8b03a", "#8a5a2a"]))
        v.box(x, 0, z, x + 1, h, z + 1, shade(c, rng.uniform(-0.15, 0.15)), flags=FLAG_FOLIAGE)
    return Prop(v)


def snow_drift(w=16, d=10, seed=87) -> Prop:
    v = _v(w, 4, d, seed)
    X, Z = np.meshgrid(np.arange(w) + 0.5, np.arange(d) + 0.5, indexing="ij")
    hgt = 3.5 * (1 - ((X - w / 2) / (w / 2)) ** 2) * (1 - ((Z - d / 2) / (d / 2)) ** 2)
    for y in range(4):
        v.mask_fill((hgt > y + 0.3)[:, None, :], (0, y, 0), vox.flat("#eef2f8", 6))
    return Prop(v)


def broken_bench(w=18, seed=88) -> Prop:
    """The old bench: a plank missing, one leg gone, sagging."""
    b = bench(w, back=True, seed=seed)
    v = b.vol
    sx, sy, sz = v.shape
    v.clear(w // 2 - 2, 0, 0, w // 2 + 3, sy, sz)
    v.clear(0, 0, 0, 3, 4, sz)
    return Prop(v)


def tarp(w=16, d=22, col="#6a7a5a", seed=89) -> Prop:
    """An oilcloth tarp on two poles over the cot."""
    v = _v(w, 14, d, seed)
    pole = vox.flat(WOOD_D, 3)
    for z in (0, d - 1):
        v.box(0, 0, z, 1, 13, z + 1, pole)
        v.box(w - 1, 0, z, w, 9, z + 1, pole)
    for x in range(w):
        y = 13 - int(x * 4 / w)
        v.box(x, y, 0, x + 1, y + 1, d, vox.cloth(col, "#5a6a4a", 3))
    return Prop(v)


def gravel_path(w=12, d=30, seed=90) -> Prop:
    v = _v(w, 1, d, seed)
    v.box(0, 0, 0, w, 1, d, vox.cobble("#b8ac98", seed))
    v.box(0, 0, 0, 1, 1, d, vox.stone("#8a8070", 2))
    v.box(w - 1, 0, 0, w, 1, d, vox.stone("#8a8070", 2))
    return Prop(v)


def job_prop(kind: str) -> Prop:
    """What a job looks like in the place (each fits in a 6x6 footprint, sitting at its anchor)."""
    if kind == "spill":
        return spill(6, 5, "#9a5a2a", seed=93)
    if kind == "crumbs":
        return litter(7, 6, seed=94)
    if kind == "mud":
        v = _v(8, 1, 8, 95)
        rng = np.random.default_rng(95)
        for i in range(5):
            x, z = int(rng.integers(0, 6)), i + int(rng.integers(0, 2))
            v.box(x, 0, z, x + 2, 1, z + 1, vox.flat("#5a4230", 8))
        return Prop(v)
    if kind in ("dishes", "closing"):
        v = _v(6, 5, 5, 96)
        for i, (x, z) in enumerate(((0, 0), (3, 1), (1, 2))):
            for k in range(2 + i % 2):
                v.box(x, k, z, x + 3, k + 1, z + 3, vox.flat("#e6dccb" if k % 2 == 0 else "#b8a890", 6))
            v.box(x + 1, 2 + i % 2, z + 1, x + 2, 3 + i % 2, z + 2, vox.flat("#8a6a3a", 6))
        return Prop(v)
    if kind == "bins":
        return stack_junk(seed=97)
    return litter(6, 6, seed=98)


def stack_junk(seed=91) -> Prop:
    """An overflowing bin: sacks, a broken crate, peelings."""
    v = _v(10, 10, 8, seed)
    v.box(0, 0, 0, 8, 7, 7, vox.planks("#6a5a4a", "y", 2))
    v.box(1, 1, 1, 7, 7, 6, vox.flat("#3a3028", 3))
    rng = np.random.default_rng(seed)
    for _ in range(14):
        x, z = int(rng.integers(0, 9)), int(rng.integers(0, 7))
        y = int(rng.integers(6, 9))
        v.box(x, y, z, x + 2, y + 1, z + 1, hx(rng.choice(["#c8b088", "#8a6a3a", "#e8d8b0", "#7a8a3a", "#a83a2a"])))
    return Prop(v)
