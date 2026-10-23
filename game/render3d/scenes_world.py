"""Around Oakhaven: Market Row, the Hall of Records, the docks, Willow Bridge,
Lantern Hill, the Bistro, and the town map."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from . import props as P
from . import vox
from .scenedef import SceneBuilder, scene
from .scenes_town import _table_with_chairs


# ====================================================================== Market Row
@scene("market")
def market() -> SceneBuilder:
    SX, SY, SZ = 124, 70, 100
    b = SceneBuilder("market", (SX, SY, SZ), "exterior", ground=8, seed=21)
    b.meta["surround"] = "town"
    g = 8
    kit.ground(b, vox.cobble("#8c8070"))
    for i, (x, w, wall, roof, h) in enumerate(((0, 34, "#dcc8a4", "#7a3a2e", 30), (36, 28, "#c8b8a0", "#4a5a6a", 36),
                                               (66, 30, "#e4d4b4", "#8a5a2e", 28), (98, 26, "#d0bc9c", "#6a3a3a", 34))):
        house, night = kit.house(w - 2, 18, h, wall, roof, seed=40 + i, windows=2 if w > 26 else 1)
        b.put(house, x, z=1)
        b.put(night, x, z=1, layer="night")
    # Vale Blooms: Clara's flower stall.
    b.put(P.stall_frame(30, 10, canopy="#c86a8a", seed=21), 10, z=34, tag="vale_blooms",
          hotspot={"id": "vale_blooms", "label": "Vale Blooms", "action": ""})
    b.put(P.flower_buckets(seed=1), 12, g + 11, 38)
    b.put(P.flower_buckets(seed=2), 24, z=48)
    b.put(P.flowers_patch(10, 6, seed=3), 30, g + 11, 38)
    b.spot("stallkeeper", 24, 36, 45.0)
    # Trinkets & Treasures: the gift stall.
    b.put(P.stall_frame(28, 10, canopy="#4a6a9a", seed=22), 76, z=34,
          hotspot={"id": "gift_stall", "label": "Trinkets & Treasures", "action": "shop_gifts"})
    tv = vox.Vol(24, 4, 6, seed=5)
    rng = np.random.default_rng(5)
    for x in range(0, 24, 3):
        col = str(rng.choice(["#d9b45a", "#a8c8e0", "#c84a5a", "#6a8a4a", "#efe6d2", "#8a5aa8"]))
        tv.box(x, 0, 1, x + 2, int(rng.integers(1, 4)), 4, vox.flat(col, 8))
    b.put(P.Prop(tv), 78, g + 11, 38)
    b.put(P.crate(7), 106, z=46)
    # Produce stall and the well in the middle.
    b.put(P.stall_frame(26, 10, canopy="#6a8a3a", seed=23), 44, z=22)
    b.put(P.produce(seed=7), 50, g + 11, 26)
    b.put(P.sack(), 46, z=36)
    b.put(P.sack("#b8a07a", seed=3), 52, z=37)
    b.put(P.well(), 54, z=60)
    b.put(P.bench(16, iron=True), 18, z=74)
    b.put(P.lamppost(30), 40, z=62, tag="lamp")
    b.put(P.lamppost(30), 96, z=70, tag="lamp")
    b.put(P.tree(30, 10, seed=12, blossom="#f4d0e0"), 2, z=78)
    b.put(P.barrel(seed=4), 72, z=50)
    b.put(P.bunting(100), 10, g + 34, 30)
    for (x, z, a) in ((32, 58, 300.0), (70, 56, 20.0), (86, 58, 330.0), (44, 80, 80.0)):
        b.spot("browse", x, z, a)
    b.spot("arrive", 104, 84, 225.0)
    b.walk("door", [[SX - 2, 84]])
    b.particles("dust", box=[10, g + 4, 30, SX - 10, 40, SZ - 10], n=20)
    b.camera((SX * 0.5, 16, SZ * 0.52), 92)
    b.meta.update({"music": "home", "view": "square"})
    b.meta["fx"] = {"mist": 0.5}
    return b


# ====================================================================== Hall of Records
@scene("archive")
def archive() -> SceneBuilder:
    SX, SY, SZ = 96, 64, 80
    b = SceneBuilder("archive", (SX, SY, SZ), "interior", ground=4, seed=22)
    g = 4
    kit.interior(b, 52, floor=vox.stone("#8a7e70", 6, "#6a6056"), lower=vox.planks("#4a3424", "y", 2),
                 upper=vox.stone("#b8aa94", 5, "#8a7e6e"))
    for x in (4, 22, 58, 76):
        b.put(P.bookshelf(16, 34, seed=x), x, z=2)
    kit.window_z(b, 40, 14, y0=g + 20, h=20, curtains="#3a4a6a")
    for z in (8, 26):
        b.put(P.bookshelf(16, 30, seed=z + 3), 2, z=z, face="+x")
    kit.door_x(b, 56, 12)
    b.put(P.desk(20, seed=4), 36, z=34, tag="desk")
    b.put(P.chair(seed=4), 43, z=27)
    b.spot("desk", 45.5, 29.5, 0.0, "sit")
    b.put(P.cabinet(12, 22), 82, z=40, face="-x")
    b.put(P.clock_tall(), 84, z=60, face="-x")
    b.put(P.rug(30, 18, "#3a4a6a", "#c8a050"), 30, z=50)
    lad = vox.Vol(6, 30, 3)
    for y in range(0, 30, 3):
        lad.box(0, y, 1, 6, y + 1, 2, vox.flat(P.WOOD_L, 3))
    lad.box(0, 0, 1, 1, 30, 2, vox.flat(P.WOOD_L, 3))
    lad.box(5, 0, 1, 6, 30, 2, vox.flat(P.WOOD_L, 3))
    b.put(P.Prop(lad), 26, z=7)
    for i in range(3):
        b.put(P.crate(6, "#8a6a4a", seed=i), 66 + i * 2, g + i * 6, 32)
    b.put(P.candle(), 70, g + 18, 32)
    b.light(48, 40, 40, 60, "#ffd8a0", 0.9, 0.1)
    b.spot("shelves", 30, 16, 200.0)
    b.spot("arrive", 12, 62, 60.0)
    b.walk("door", [[4, 62]])
    b.particles("dust", box=[8, g + 6, 8, SX - 8, 48, SZ - 8], n=50)
    b.camera((SX * 0.5, 16, SZ * 0.5), 80)
    b.meta.update({"music": "home", "view": "square"})
    b.meta["ambient"]["warmth"] = 0.5
    return b


# ====================================================================== Willowrun Docks
@scene("docks")
def docks() -> SceneBuilder:
    SX, SY, SZ = 128, 70, 104
    b = SceneBuilder("docks", (SX, SY, SZ), "exterior", ground=10, seed=23)
    g = 10
    kit.ground(b, vox.planks("#7a5a3e", "x", 3), soil_col="#5a4a3a")
    kit.river(b, 70, SZ, depth=8, col="#24505e", bank="#6a6258")
    for x in range(4, SX, 12):
        b.vol.box(x, 1, 69, x + 2, g, 71, vox.flat("#4a3424", 4))
    wh, night = kit.house(56, 22, 30, "#8a6a52", "#4a4a52", timber=True, seed=51, windows=3)
    b.put(wh, 2, z=1)
    b.put(night, 2, z=1, layer="night")
    b.put(P.crane(), 70, z=40)
    b.put(P.barge(44), 60, g - 6, 78, tag="barge")
    b.put(P.rowboat(), 20, g - 4, 84)
    # Victoria's ledger desk under an awning.
    b.put(P.awning(24, "#2e4a5e"), 84, g + 22, 22)
    b.put(P.desk(18, seed=9), 88, z=22, tag="ledger_desk")
    b.put(P.chair(seed=9), 95, z=15)
    b.spot("desk", 97.5, 17.5, 0.0, "sit")
    for (x, z, s) in ((62, 20, 7), (69, 22, 6), (64, 27, 7), (20, 44, 7), (27, 46, 7)):
        b.put(P.crate(s, seed=x), x, z=z)
    b.put(P.barrel(seed=11), 112, z=40)
    b.put(P.barrel(seed=12), 112, z=50)
    b.put(P.rope_coil(), 44, z=62)
    for x in (30, 90):
        b.put(P.bollard(), x, z=64)
    b.put(P.lamppost(30, "#ffc070"), 52, z=56, tag="lamp")
    b.put(P.lamppost(30, "#ffc070"), 118, z=62, tag="lamp")
    b.spot("work", 40, 52, 300.0)
    b.spot("arrive", 110, 60, 225.0)
    b.walk("door", [[SX - 2, 58]])
    b.particles("dust", box=[10, g + 4, 10, SX - 10, 40, 68], n=10)
    b.camera((SX * 0.5, 16, SZ * 0.5), 96)
    b.meta.update({"music": "home", "view": "river"})
    b.meta["fx"] = {"mist": 1.2}
    return b


# ====================================================================== Willow Bridge
@scene("riverside")
def riverside() -> SceneBuilder:
    SX, SY, SZ = 124, 70, 104
    b = SceneBuilder("riverside", (SX, SY, SZ), "exterior", ground=10, seed=24)
    g = 10
    kit.ground(b, vox.grass("#5a8a3e", 9, 0.03))
    kit.river(b, 40, 66, depth=7, col="#2a5a6a")
    # The stone bridge arching over.
    br = vox.Vol(20, 14, 34, seed=3)
    st = vox.stone("#a49888", 2, "#7a7064")
    for z in range(34):
        t = z / 33
        arch = int(5 * math.sin(t * math.pi))
        br.box(0, arch, z, 20, 4 + arch, z + 1, st)
        br.box(0, 4 + arch, z, 2, 7 + arch, z + 1, st)
        br.box(18, 4 + arch, z, 20, 7 + arch, z + 1, st)
    br.clear(2, 0, 8, 18, 4, 26)
    b.put(P.Prop(br, tag="bridge"), 52, g - 3, 36)
    b.put(P.willow(36, seed=4), 4, z=4, tag="willow")
    b.put(P.tree(28, 9, seed=5), 96, z=4)
    b.put(P.bench(16, seed=6), 20, z=72, tag="rosie_bench",
          hotspot={"id": "rosie_bench", "label": "Rosie's bench", "action": ""})
    plaque = vox.Vol(4, 3, 1)
    plaque.box(0, 0, 0, 4, 3, 1, vox.flat(P.BRASS, 4))
    b.put(P.Prop(plaque), 26, g + 7, 72)
    b.spot("bench", 25, 75.5, 0.0, "sit")
    b.spot("bench", 31, 75.5, 0.0, "sit")
    b.put(P.easel(), 84, z=78, face="-z")
    b.spot("easel", 88, 88, 180.0)
    b.put(P.bucket(), 110, z=70)
    b.spot("fishing", 104, 68, 180.0)
    for (x, z, s) in ((40, 80, 1), (70, 88, 2), (6, 90, 3)):
        b.put(P.flowers_patch(12, 8, seed=s), x, z=z)
    b.put(P.bush(10, 6, seed=7, flowers="#f4d04a"), 106, z=86)
    b.put(P.lamppost(28), 46, z=70, tag="lamp")
    kit.tuft_scatter(b, 0, 0, SX, 40, 0.06, seed=8)
    kit.tuft_scatter(b, 0, 66, SX, SZ, 0.06, seed=9)
    b.spot("arrive", 98, 94, 225.0)
    b.walk("door", [[SX - 2, 94]])
    b.particles("fireflies", n=20)
    b.camera((SX * 0.5, 16, SZ * 0.5), 94)
    b.meta.update({"music": "romance", "view": "valley"})
    b.meta["fx"] = {"mist": 1.6, "dof": 0.5}
    return b


# ====================================================================== Lantern Hill
@scene("hilltop")
def hilltop() -> SceneBuilder:
    SX, SY, SZ = 120, 72, 100
    b = SceneBuilder("hilltop", (SX, SY, SZ), "exterior", ground=22, seed=25)
    g = 22
    v = b.vol
    # The hill rises toward the near corner and falls away to the valley at the back.
    X, Z = np.meshgrid(np.arange(SX), np.arange(SZ), indexing="ij")
    t = np.clip((X / SX) * 0.62 + (Z / SZ) * 0.62, 0, 1.0)
    hgt = (8 + (g - 8) * np.sqrt(t) + np.sin(X * 0.15) * 1.0 + np.cos(Z * 0.12) * 1.0).astype(int)
    hgt = np.clip(hgt, 6, g)
    Y = np.arange(SY)[None, :, None]
    v.solid[:] = Y < hgt[:, None, :]
    v.color[:] = vox.soil("#6a4a32").sample((0, 0, 0), v.shape, v.rng)
    top = v.solid & ~np.concatenate([v.solid[:, 1:, :], np.zeros((SX, 1, SZ), bool)], 1)
    gc = vox.grass("#5e8a42", 11, 0.03).sample((0, 0, 0), v.shape, v.rng)
    v.color[top] = gc[top]
    # The crest: a flat terrace of grass where people sit and look out.
    v.box(40, g - 6, 46, SX, g, SZ, vox.soil("#6a4a32"))
    v.box(40, g - 1, 46, SX, g, SZ, vox.grass("#5e8a42", 12, 0.03))
    # The valley below: a miniature town glimmering beyond the edge.
    for i, (x, z) in enumerate(((6, 4), (20, 2), (34, 6), (4, 20), (10, 36), (50, 3), (66, 5), (4, 54))):
        hv = vox.Vol(8, 10, 8, seed=60 + i)
        hv.box(0, 0, 0, 8, 6, 7, vox.plaster(["#dccaa8", "#c8b49a", "#e2d4b8"][i % 3]))
        for k in range(4):
            hv.box(0, 6 + k, k, 8, 7 + k, 7 - k, vox.roof(["#8a3a2e", "#5a5a6a"][i % 2]))
        nv = vox.Vol(8, 10, 8, seed=60 + i)
        nv.box(2, 2, 7, 4, 4, 8, vox.flat("#ffcf7a", 6), emit=255)
        nv.box(5, 2, 7, 6, 4, 8, vox.flat("#ffcf7a", 6), emit=255)
        y = int(hgt[min(SX - 1, x + 4), min(SZ - 1, z + 3)])
        b.put(P.Prop(hv), x, y, z)
        b.put(P.Prop(nv), x, y, z, layer="night")
    b.put(P.tree(40, 14, seed=13), 72, g, 14, tag="oak")
    b.put(P.lamppost(26, "#ffc070"), 100, g, 58, tag="lantern")
    b.put(P.blanket(), 60, g, 66)
    b.spot("crest", 62, 62, 225.0, "sit")
    b.spot("crest", 69, 58, 225.0, "sit")
    b.spot("blanket", 70, 72, 225.0, "sit")
    b.spot("arrive", 100, 84, 225.0)
    b.walk("door", [[SX - 2, 88]])
    kit.tuft_scatter(b, 40, 46, SX, SZ, 0.05, seed=12)
    b.particles("fireflies", n=24, box=[30, g, 30, SX - 10, g + 20, SZ - 10])
    b.camera((SX * 0.55, g + 4, SZ * 0.6), 84)
    # Title: the whole crest in view, the couple right of centre, room on the left for the menu.
    b.meta["camera_title"] = {"target": [46, g + 4, 76], "zoom": 104}
    b.meta.update({"music": "romance", "view": "hilltop"})
    b.meta["fx"] = {"mist": 0.8, "dof": 0.35}
    return b


# ====================================================================== Bistro Gourmet
@scene("bistro")
def bistro() -> SceneBuilder:
    SX, SY, SZ = 104, 60, 88
    b = SceneBuilder("bistro", (SX, SY, SZ), "interior", ground=4, seed=26)
    g = 4

    def checker(X, Y, Z, rng):
        base = np.where(((X // 4) + (Z // 4)) % 2 == 0, 225.0, 40.0)
        n = vox._hash(X, Y, Z, 3) * 10
        return np.stack([base + n, base + n, base + n * 1.1], -1)
    kit.interior(b, 48, floor=vox.Material(checker), lower=vox.planks("#2a1e22", "y", 2), upper=vox.plaster("#efe6dc"))
    b.put(P.counter(40, 7, 11, wood="#2a1e22", top="#e8e4dc", seed=26), 20, z=18, tag="pass")
    b.put(P.stove(16, 9, 9), 24, z=3)
    b.put(P.kitchen_wall(30), 20, g + 18, 2)
    b.put(P.shelf_wall(20, 20, "bottles", seed=27), 64, g + 12, 2)
    kit.window_z(b, 86, 12, curtains="#7a1e2a")
    kit.window_x(b, 30, 16, curtains="#7a1e2a")
    kit.door_x(b, 64, 12)
    b.spot("chef", 34, 15, 45.0)
    _table_with_chairs(b, 30, 40, 0, ("n", "s"), cloth="#f6f2ea", seat_spot="guest")
    _table_with_chairs(b, 60, 40, 1, ("n", "e"), cloth="#f6f2ea", seat_spot="guest")
    _table_with_chairs(b, 12, 32, 2, ("e",), cloth="#f6f2ea", seat_spot="window_table", w=10, d=10)
    _table_with_chairs(b, 40, 66, 3, ("n", "w", "e"), cloth="#f6f2ea")
    for (x, z) in ((40, 40), (70, 60)):
        b.light(x, 40, z, 56, "#ffe2b0", 1.3, 0.1, tag="chandelier")
    b.put(P.plant_pot(14, seed=9, col="#2a2a2a"), 90, z=70)
    b.put(P.wall_lamp("#ffe8c0"), 50, g + 24, 2)
    b.spot("arrive", 12, 70, 60.0)
    b.walk("door", [[4, 70]])
    b.particles("dust", box=[8, g + 6, 8, SX - 8, 40, SZ - 8], n=20)
    b.camera((SX * 0.5, 14, SZ * 0.5), 80)
    b.meta.update({"music": "hotel", "view": "square"})
    b.meta["ambient"]["warmth"] = 0.6
    return b


# ====================================================================== The town map
def _mini(w, d, h, wall, roof, seed):
    v = vox.Vol(w, h + d // 2 + 3, d, seed=seed)
    v.box(0, 0, 0, w, h, d, vox.plaster(wall))
    for k in range(d // 2 + 1):
        v.box(0, h + k, k, w, h + k + 1, d - k, vox.roof(roof))
    nv = vox.Vol(w, h + 2, d + 1, seed=seed)
    for x in range(1, w - 1, 3):
        v.box(x, 2, d - 1, x + 1, 4, d, vox.flat("#3a4a5a", 3))
        nv.box(x, 2, d, x + 1, 4, d + 1, vox.flat("#ffcf7a", 4), emit=255)
    return P.Prop(v), P.Prop(nv)


@scene("map")
def town_map() -> SceneBuilder:
    """Oakhaven in miniature: a tabletop model of the valley; click a place to go there."""
    SX, SY, SZ = 150, 50, 120
    b = SceneBuilder("map", (SX, SY, SZ), "exterior", ground=6, seed=27)
    g = 6
    kit.ground(b, vox.grass("#6a9a4a", 5, 0.02))
    kit.river(b, 74, 86, depth=3, col="#3a6a7a")
    road = vox.cobble("#a49888")
    for (x0, z0, x1, z1) in ((10, 40, 140, 46), (70, 10, 76, 110), (30, 46, 36, 74), (110, 46, 116, 74)):
        kit.road(b, x0, z0, x1, z1, road)
    b.vol.box(68, g, 72, 78, g + 1, 88, vox.planks("#8a6a4a", "z", 1))
    places = [
        ("home", "Home", 14, 14, 16, 12, 10, "#e2d4b8", "#7a4a2e"),
        ("tavern", "The Copper Kettle", 40, 18, 22, 16, 14, "#c8a888", "#8a3a2e"),
        ("market", "Market Row", 82, 18, 26, 14, 10, "#e8d8b8", "#4a6a9a"),
        ("archive", "Hall of Records", 118, 14, 22, 18, 18, "#b8aa94", "#4a4a5a"),
        ("shop", "Your Shop", 40, 52, 20, 14, 12, "#e4d6b8", "#b4563a"),
        ("bistro", "Bistro Gourmet", 116, 52, 20, 14, 12, "#efe6dc", "#2a2a32"),
        ("docks", "Willowrun Docks", 100, 92, 30, 14, 12, "#8a6a52", "#4a4a52"),
        ("riverside", "Willow Bridge", 40, 94, 16, 10, 0, "", ""),
        ("hilltop", "Lantern Hill", 8, 92, 24, 22, 0, "", ""),
    ]
    for i, (loc, label, x, z, w, d, h, wall, roof) in enumerate(places):
        req = {"flag": "rival_arrived"} if loc == "bistro" else None
        hs = {"id": f"go_{loc}", "label": label, "action": f"travel:{loc}"}
        if loc == "riverside":
            b.put(P.willow(16, seed=31), x, z=z, hotspot=hs)
        elif loc == "hilltop":
            hv = vox.Vol(w, 12, d, seed=33)
            for k in range(12):
                hv.box(k, k, k, w - k // 2, k + 1, d - k // 2, vox.grass("#5e8a42", 33 + k, 0.04))
            b.put(P.Prop(hv), x, z=z, hotspot=hs)
            b.put(P.lamppost(8, "#ffc070"), x + 12, g + 11, z + 10)
        else:
            house, night = _mini(w, d, h, wall, roof, 70 + i)
            b.put(house, x, z=z, hotspot=hs, requires=req)
            b.put(night, x, z=z, layer="night", requires=req)
        b.spot(f"marker_{loc}", x + w / 2, z + d + 2, 45.0)
    for (x, z, s) in ((60, 30, 1), (100, 34, 2), (20, 60, 3), (130, 80, 4), (60, 104, 5), (90, 60, 6)):
        b.put(P.tree(14, 5, seed=80 + s), x, z=z)
    b.camera((SX * 0.5, 10, SZ * 0.52), 124)
    b.meta.update({"music": "", "view": "valley"})
    b.meta["fx"] = {"mist": 0.0, "dof": 0.15, "ring_blur": 0.25}
    b.meta["surround"] = "table"
    b.meta["backdrop"] = "#1c120e"
    return b
