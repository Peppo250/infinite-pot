"""Town dioramas: the Copper Kettle, Market Row, the Hall of Records, the docks,
Willow Bridge, Lantern Hill, the Bistro and the town map."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from . import props as P
from . import vox
from .scenedef import SceneBuilder, scene
from .vox import hx, shade
from .voxmesh import FLAG_FOLIAGE


def _table_with_chairs(b: SceneBuilder, x: int, z: int, idx: int, sides=("n", "s", "w", "e"), cloth=None,
                       seat_spot: str = "", food: bool = True, seats: bool = True, requires=None, w=14, d=10) -> None:
    """A table whose top-left corner is (x, z) with chairs on the chosen sides; registers seats."""
    b.put(P.table(w, d, cloth=cloth, seed=idx + 3), x, z=z, tag=f"table{idx}", requires=requires)
    g = b.meta["ground"]
    if food:
        sv = vox.Vol(w, 3, d, seed=idx)
        P.place_setting(sv, 2, 0, 2, mug=True)
        if w > 10:
            P.place_setting(sv, w - 8, 0, d - 5, food="#c8573a", mug=True)
        b.put(P.Prop(sv), x, g + 8, z, requires=requires)
        b.put(P.candle(seed=idx), x + w // 2 - 1, g + 8, z + d // 2 - 1, requires=requires)
    cands = {
        "n": (x + w // 2 - 2, z - 6, "+z", 0.0),
        "s": (x + w // 2 - 3, z + d + 1, "-z", 180.0),
        "w": (x - 6, z + d // 2 - 3, "+x", 90.0),
        "e": (x + w + 1, z + d // 2 - 2, "-x", 270.0),
    }
    for s in sides:
        cx, cz, face, ang = cands[s]
        b.put(P.chair(seed=idx * 7 + len(s)), cx, z=cz, face=face, requires=requires)
        sx, sz = cx + 2.5, cz + 2.5
        if seats:
            b.seat(sx, sz, ang, table=idx, requires=requires)
        if seat_spot:
            b.spot(seat_spot, sx, sz, ang, "sit")


@scene("tavern")
def tavern() -> SceneBuilder:
    SX, SY, SZ = 112, 60, 92
    b = SceneBuilder("tavern", (SX, SY, SZ), "interior", ground=4, seed=11)
    g = 4
    kit.interior(b, wall_h=46, floor=vox.planks("#7a4e30", "x", 3),
                 lower=vox.planks("#5e3c26", "y", 2), upper=vox.stone("#a89a86", 4, "#7a6e60"))
    v = b.vol
    # Far wall (z=0): notice board, window, the great hearth, window.
    b.put(P.notice_board(), 22, g + 12, 2, hotspot={"id": "notice_board", "label": "Notice board", "action": "notice_board"})
    kit.window_z(b, 42, 14, curtains="#7a2e2e")
    b.put(P.fireplace(24, 32, 9, seed=5), 62, z=2, tag="hearth")
    kit.window_z(b, 92, 12, curtains="#7a2e2e")
    # Left wall (x=0): the bar. Shelves of bottles, barrels, the door at the near end.
    b.put(P.shelf_wall(30, 22, "bottles", seed=3), 2, g + 12, 8, face="+x")
    b.put(P.shelf_wall(16, 16, "jars", seed=4), 2, g + 14, 40, face="+x")
    b.put(P.barrel(tap=True, seed=1), 3, z=56, face="+x")
    b.put(P.barrel(tap=True, seed=2), 3, z=66, face="+x")
    kit.door_x(b, 76, 12)
    b.put(P.counter(46, 7, 11, wood="#6a4026", top="#8a5a36", seed=8), 16, z=8, face="+x", tag="counter")
    b.put(P.bar_taps(10), 17, g + 11, 22, face="+x")
    b.put(P.mugs(4), 18, g + 11, 36, face="+x")
    b.put(P.candle(), 18, g + 11, 46)
    for i, z in enumerate((14, 24, 34, 44)):
        b.put(P.stool(seed=i), 26, z=z)
        b.spot("bar", 28, z + 2, 270.0, "sit")
    b.spot("keeper", 9, 30, 90.0)
    # Hearth corner: rug, a bench by the fire.
    b.put(P.rug(28, 16, "#7a2e2e", "#d8a850"), 60, z=14)
    b.put(P.bench(16, back=False, seed=3), 66, z=24)
    b.spot("hearth", 70, 27, 0.0, "sit")
    # Tables.
    _table_with_chairs(b, 36, 32, 0, ("n", "s", "w", "e"), seat_spot="guest")
    _table_with_chairs(b, 72, 42, 1, ("n", "s", "e"), seat_spot="guest")
    _table_with_chairs(b, 40, 64, 2, ("n", "w", "e"), seat_spot="guest")
    _table_with_chairs(b, 78, 70, 3, ("n", "w"), seat_spot="guest", w=12, d=8)
    # Light from the rafters (the chandeliers themselves sit above the cutaway).
    b.light(50, 40, 40, 64, "#ffc070", 1.5, 0.2, tag="chandelier")
    b.light(74, 40, 62, 60, "#ffc070", 1.3, 0.2, tag="chandelier")
    b.put(P.lantern_hang(6), 9, 30, 20)
    b.put(P.lantern_hang(6), 9, 30, 44)
    b.put(P.wall_lamp(), 30, g + 22, 2)
    b.put(P.wall_lamp(), 2, g + 22, 52, face="+x")
    b.put(P.coat_rack(), 4, z=88, face="+x")
    b.put(P.plant_pot(12, seed=4), 100, z=4)
    b.put(P.crate(7), 4, z=46, face="+x")
    b.put(P.sack(), 9, z=46, face="+x")
    b.walk("door", [[6, 82]])
    b.spot("arrive", 16, 80, 45.0)
    b.particles("dust", box=[10, g + 6, 10, SX - 10, 40, SZ - 10], n=40)
    b.particles("embers", x=74, y=g + 8, z=8)
    b.camera((SX * 0.5, 14, SZ * 0.5), 84)
    b.meta["ambient"]["warmth"] = 0.8
    b.meta["view"] = "square"
    b.meta["music"] = "bar"
    return b
