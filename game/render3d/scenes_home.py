"""Home: the rented room, the cottage (furnished as you buy things), its porch."""
from __future__ import annotations

import numpy as np

from . import kit
from . import props as P
from . import vox
from .scenedef import SceneBuilder, scene


def _furn(name: str) -> dict:
    return {"furniture": name}


@scene("room")
def room() -> SceneBuilder:
    SX, SY, SZ = 72, 52, 64
    b = SceneBuilder("room", (SX, SY, SZ), "interior", ground=4, seed=31)
    g = 4
    kit.interior(b, 40, floor=vox.planks("#8a6a4a", "x", 3), lower=vox.planks("#5a4a3a", "y", 2),
                 upper=vox.plaster("#d8c8b0"), beams=True)
    with b.movable("bed", "Bed"):
        b.put(P.bed(14, 24, quilt="#6a7a9a"), 4, z=3, tag="bed")
    kit.window_z(b, 30, 14, curtains="#8a6a4a", sill_plants=True)
    with b.movable("desk", "Desk"):
        b.put(P.desk(16, seed=5), 50, z=3)
        b.put(P.chair(seed=5), 55, z=13, face="-z")
    with b.movable("cabinet", "Cabinet"):
        b.put(P.cabinet(10, 22), 2, z=40, face="+x")
    kit.door_x(b, 28, 10)
    with b.movable("rug", "Rug", kind="flat"):
        b.put(P.rug(20, 14, "#6a5a7a", "#c8a050"), 24, z=26)
    with b.movable("crate", "Crate & candle"):
        b.put(P.crate(6), 60, z=44)
        b.put(P.candle(), 60, g + 6, 44)
    b.spot("home", 34, 34, 45.0)
    b.spot("arrive", 10, 32, 90.0)
    b.walk("door", [[4, 33]])
    b.particles("dust", box=[6, g + 6, 6, SX - 6, 34, SZ - 6], n=20)
    b.camera((SX * 0.5, 14, SZ * 0.5), 66)
    b.meta.update({"music": "home", "view": "square"})
    b.meta["ambient"]["warmth"] = 0.55
    return b


@scene("cottage")
def cottage() -> SceneBuilder:
    SX, SY, SZ = 108, 56, 88
    b = SceneBuilder("cottage", (SX, SY, SZ), "interior", ground=4, seed=32)
    g = 4
    kit.interior(b, 44, floor=vox.planks("#9a6e48", "x", 3), lower=vox.stone("#8a7e70", 3, "#6a6056"),
                 upper=vox.plaster("#e8dcc0"))
    b.put(P.fireplace(22, 30, 9, seed=9), 40, z=2, tag="hearth")
    kit.window_z(b, 14, 14, curtains="#8a5a7a", sill_plants=True)
    kit.window_z(b, 78, 14, curtains="#8a5a7a")
    kit.door_x(b, 66, 12)
    kit.window_x(b, 30, 14, curtains="#8a5a7a")
    # Furniture that arrives as you buy it (and humbler stand-ins before).
    with b.movable("bed", "Four-poster bed", requires=_furn("bed")):
        b.put(P.bed(16, 26, quilt="#b45a5a"), 86, z=50, face="-x")
    mattress = vox.Vol(14, 3, 24)
    mattress.box(0, 0, 0, 14, 2, 24, vox.cloth("#c8b8a0"))
    mattress.box(2, 2, 1, 12, 3, 5, vox.flat("#efe8dc", 4))
    with b.movable("bed", "Mattress", requires={"not_furniture": "bed"}):
        b.put(P.Prop(mattress), 90, z=54)
    with b.movable("couch", "Velvet couch", requires=_furn("couch")):
        b.put(P.couch(22, "#6a5a8a"), 36, z=30)
        b.spot("couch", 42, 36, 0.0, "sit")
        b.spot("couch", 50, 36, 0.0, "sit")
    with b.movable("couch", "Old bench", requires={"not_furniture": "couch"}):
        b.put(P.bench(18, seed=3), 38, z=32)
        b.spot("couch", 42, 36, 0.0, "sit")
        b.spot("couch", 50, 36, 0.0, "sit")
    with b.movable("rug", "Hearth rug", requires=_furn("rug"), kind="flat"):
        b.put(P.rug(30, 20, "#8a4a3a", "#e0b860"), 34, z=42)
    with b.movable("table", "Dining table", requires=_furn("table")):
        b.put(P.table(14, 10, seed=6), 12, z=58)
        b.put(P.chair(seed=7), 16, z=52)
        b.put(P.chair(seed=8), 16, z=69, face="-z")
    with b.movable("bookshelf", "Bookshelf", requires=_furn("bookshelf")):
        b.put(P.bookshelf(16, 28), 2, z=8, face="+x")
    with b.movable("gramophone", "Gramophone", requires=_furn("gramophone")):
        b.put(P.gramophone(), 66, z=6)
    with b.movable("telescope", "Telescope", requires=_furn("telescope")):
        b.put(P.telescope(), 92, z=6)
    with b.movable("plants_a", "Window garden", requires=_furn("plants")):
        b.put(P.plant_pot(14, seed=3), 4, z=50)
    with b.movable("plants_b", "Window garden", requires=_furn("plants")):
        b.put(P.plant_pot(10, seed=5), 98, z=36)
    b.put(P.herb_pots(), 14, g + 14, 3, requires=_furn("plants"))
    b.put(P.mural(24, 14), 0, g + 18, 46, face="+x", requires={"flag": "clara_mural"})
    with b.movable("coat_rack", "Coat rack"):
        b.put(P.coat_rack(), 4, z=80, face="+x")
    b.light(54, 36, 50, 56, "#ffcf90", 0.8, 0.15)
    b.spot("home", 56, 52, 45.0)
    b.spot("spouse", 64, 46, 225.0)
    b.spot("arrive", 12, 72, 90.0)
    b.walk("door", [[4, 72]])
    b.particles("dust", box=[6, g + 6, 6, SX - 6, 36, SZ - 6], n=24)
    b.particles("embers", x=51, y=g + 8, z=8)
    b.camera((SX * 0.5, 14, SZ * 0.5), 82)
    b.meta.update({"music": "home", "view": "valley"})
    b.meta["ambient"]["warmth"] = 0.85
    return b


@scene("porch")
def porch() -> SceneBuilder:
    SX, SY, SZ = 112, 66, 92
    b = SceneBuilder("porch", (SX, SY, SZ), "exterior", ground=8, seed=33)
    g = 8
    kit.ground(b, vox.grass("#5a8a40", 13, 0.04))
    # The cottage front, the porch deck, the swing.
    house, night = kit.house(64, 24, 30, "#e8dcc0", "#7a4a2e", seed=34, windows=2)
    b.put(house, 6, z=1)
    b.put(night, 6, z=1, layer="night")
    b.vol.box(4, g - 1, 26, 74, g + 1, 50, vox.planks("#9a6e48", "x", 3))
    for x in (6, 38, 70):
        b.vol.box(x, g + 1, 47, x + 2, g + 26, 49, vox.flat("#6a4a32", 4))
    # The porch roof only shades (the camera looks in under it).
    b.shadow_box(4, g + 26, 26, 76, g + 28, 50)
    b.put(P.swing(), 40, g + 1, 30, tag="swing")
    b.spot("swing", 46, 33, 0.0, "sit")
    b.spot("swing", 52, 33, 0.0, "sit")
    b.put(P.lantern_hang(4), 20, g + 18, 44, when="dusk")
    b.put(P.plant_pot(10, seed=8), 10, z=30)
    b.put(P.fence(30), 76, z=62)
    b.put(P.fence(30), 4, z=62)
    road = vox.planks("#b09a7a", "z", 2)
    kit.road(b, 34, 50, 46, SZ, vox.stone("#a49a8a", 3))
    b.put(P.tree(34, 12, seed=17), 84, z=6)
    for (x, z, s) in ((8, 70, 1), (56, 72, 2), (88, 74, 3)):
        b.put(P.flowers_patch(16, 10, seed=s), x, z=z)
    b.put(P.mailbox(), 50, z=66)
    kit.tuft_scatter(b, 0, 50, SX, SZ, 0.06, seed=14)
    b.spot("path", 40, 70, 225.0)
    b.spot("arrive", 40, 80, 225.0)
    b.walk("door", [[40, SZ - 2]])
    b.particles("fireflies", n=24)
    b.camera((SX * 0.5, 18, SZ * 0.5), 88)
    b.meta.update({"music": "romance", "view": "valley"})
    b.meta["fx"] = {"mist": 1.2, "dof": 0.5}
    return b
