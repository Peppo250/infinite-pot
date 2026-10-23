"""The business, tier by tier: a handcart on Lamp Street, a kiosk, a market
stall, the shop, the restaurant. Upgrades appear as gated props."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from . import props as P
from . import vox
from .scenedef import SceneBuilder, scene
from .scenes_town import _table_with_chairs
from .vox import hx, shade
from .voxmesh import FLAG_FOLIAGE


def _up(name: str, lo: int, hi: int = 4) -> dict:
    return {"upgrade": name, "tier": [lo, hi]}


MESS_LABEL = {"weeds": "Weeds", "litter": "Litter", "puddle": "A puddle", "leaves": "Fallen leaves", "snow": "Snow",
              "cobweb": "Cobwebs", "spill": "A spill", "junk": "The bins"}


def _mess(b: SceneBuilder, sid: str, kind: str, p: P.Prop, x: int, y: int, z: int, face: str = "+z") -> None:
    """A mess site: shows once it builds up; click it to deal with it."""
    b.put(p, x, y, z, face=face, requires={"mess": sid},
          hotspot={"id": f"tend_{sid}", "label": f"{MESS_LABEL[kind]} (click to tidy)", "action": f"tend:{sid}"})


def _before(b: SceneBuilder, pid: str, label: str, p: P.Prop, x: int, y: int, z: int, face: str = "+z", hot: bool = True) -> None:
    """Something that needs doing (a one-off project): visible until you've done it."""
    b.put(p, x, y, z, face=face, requires={"not_project": pid},
          hotspot={"id": f"proj_{pid}", "label": f"{label} (click to fix)", "action": f"project:{pid}"} if hot else None)


def _after(b: SceneBuilder, pid: str, p: P.Prop, x: int, y: int, z: int, face: str = "+z", extra: dict | None = None) -> None:
    b.put(p, x, y, z, face=face, requires=dict({"project": pid}, **(extra or {})))


def _stains(n: int, w: int, d: int, col: str, seed: int) -> P.Prop:
    """Several scattered flat stains in one prop."""
    v = vox.Vol(w, 1, d, seed=seed)
    rng = np.random.default_rng(seed)
    for _ in range(n):
        sw, sd = int(rng.integers(3, 8)), int(rng.integers(2, 6))
        x, z = int(rng.integers(0, w - sw)), int(rng.integers(0, d - sd))
        s = P.spill(sw, sd, col, seed=int(rng.integers(0, 999)))
        v.blit(s.vol, x, 0, z)
    return P.Prop(v)


def _wall_patch(w: int, h: int, col: str, seed: int) -> P.Prop:
    """A damp stain on plaster (one voxel proud of the wall, facing +z)."""
    v = vox.Vol(w, h, 1, seed=seed)
    X, Y = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5, indexing="ij")
    rng = np.random.default_rng(seed)
    r = ((X - w / 2) / (w / 2)) ** 2 + ((Y - h / 2) / (h / 2)) ** 2 + rng.uniform(-0.25, 0.25, X.shape)
    v.mask_fill((r < 0.95)[:, :, None], (0, 0, 0), vox.flat(col, 12))
    return P.Prop(v)


def _loose_boards(seed: int) -> P.Prop:
    v = vox.Vol(26, 2, 18, seed=seed)
    rng = np.random.default_rng(seed)
    for i in range(4):
        x, z = int(rng.integers(0, 20)), int(rng.integers(0, 15))
        v.box(x, 0, z, x + 6, 1, z + 2, vox.planks("#7a5232", "x", 3))
        if i % 2 == 0:
            v.box(x + 4, 1, z, x + 6, 2, z + 2, vox.flat("#8a6040", 4))
    return P.Prop(v)


def _drape(h: int, col: str, seed: int) -> P.Prop:
    v = vox.Vol(2, h, 3, seed=seed)
    v.box(0, 0, 0, 2, h, 3, vox.cloth(col, "#3a1a1a", 2, seed))
    v.box(0, h - 2, 0, 2, h, 3, vox.flat("#c9a04a", 3))
    return P.Prop(v)


def _drape_z(h: int, col: str, seed: int) -> P.Prop:
    v = vox.Vol(3, h, 2, seed=seed)
    v.box(0, 0, 0, 3, h, 2, vox.cloth(col, "#3a1a1a", 2, seed))
    v.box(0, h - 2, 0, 3, h, 2, vox.flat("#c9a04a", 3))
    return P.Prop(v)


def _street_backdrop(b: SceneBuilder, lane_z0: int, lane_z1: int) -> None:
    """Houses along the far edge and a lamp, the lane in front of them."""
    SX, SY, SZ = b.size
    kit.ground(b, vox.grass("#5e8a40", 4, 0.02))
    kit.road(b, 0, lane_z0, SX, lane_z1, vox.cobble("#857a6c"))
    # A raised pavement at the foot of the houses.
    kit.road(b, 0, 22, SX, lane_z0, vox.stone("#a49a8a", 4, "#7a7064"), raise_=0)
    xs = [(0, 30, "#dccaa8", "#8a3a2e"), (32, 26, "#c8b49a", "#5a5a6a"), (60, 32, "#e2d4b8", "#7a4a2e"),
          (94, 26, "#d4c0a0", "#8a3a2e")]
    for i, (x, w, wall, roof) in enumerate(xs):
        if x + w > SX:
            w = SX - x
        h = 26 + (i % 2) * 8
        house, night = kit.house(w - 2, 18, h, wall, roof, seed=20 + i, windows=2 if w > 24 else 1)
        b.put(house, x, z=1)
        b.put(night, x, z=1, layer="night")


@scene("street")
def street() -> SceneBuilder:
    SX, SY, SZ = 120, 66, 92
    b = SceneBuilder("street", (SX, SY, SZ), "exterior", ground=8, seed=3)
    g = 8
    _street_backdrop(b, 30, 64)
    kit.tuft_scatter(b, 0, 64, SX, SZ, 0.08, seed=4)
    # Tier 0: the handcart and the pot.
    t0 = {"tier": [0, 0]}
    t1 = {"tier": [1, 1]}
    b.put(P.pushcart(), 44, z=40, requires=t0, tag="cart")
    b.put(P.pot(4.5, 6), 50, g + 13, 42, requires=t0, tag="pot", layer="pot",
          hotspot={"id": "pot", "label": "The Pot", "action": "pot"})
    # Tier 1: a kiosk - a proper counter under an awning, stools along it.
    b.put(P.stall_frame(34, 12, canopy="#b4563a", seed=7), 36, z=30, requires=t1, tag="cart")
    b.put(P.pot(5, 7), 38, g + 11, 33, requires=t1, tag="pot", layer="pot",
          hotspot={"id": "pot", "label": "The Pot", "action": "pot"})
    b.put(P.bowl_stack(), 56, g + 11, 37, requires=t1)
    b.put(P.bread_basket(), 62, g + 11, 37, requires=t1)
    with b.movable("stools", "Extra stools", requires=_up("stools", 1, 1)):
        for i, x in enumerate((40, 48, 56, 64)):
            b.put(P.stool(), x, z=46)
            b.seat(x + 2, 48, 180.0)
    # Upgrades.
    with b.movable("chalkboard", "Chalkboard", requires=_up("chalkboard", 0, 1)):
        b.put(P.chalkboard(), 82, z=44, face="-x")
    with b.movable("flower_box", "Flower boxes", requires=_up("flower_box", 0, 1)):
        b.put(P.flower_box(12), 30, z=58)
    b.put(P.tea_urn(), 50, g + 11, 37, requires=_up("tea_urn", 1, 1))
    for x in (38, 52, 66):
        b.put(P.lantern_hang(3), x, g + 23, 28, requires=dict(_up("lanterns", 0, 1)), when="dusk")
    # The cot: where you sleep while the business is a cart.
    bedroll = vox.Vol(10, 3, 18)
    bedroll.box(0, 0, 0, 10, 1, 18, vox.cloth("#6a5a4a"))
    bedroll.box(1, 1, 1, 9, 2, 14, vox.cloth("#8a3a3a", "#d8c8a8", 3))
    bedroll.box(2, 1, 14, 8, 3, 17, vox.flat("#efe8dc", 4))
    b.put(P.Prop(bedroll), 8, g, 24, requires={"housing": "cot", "tier": [0, 1]})
    _after(b, "rig_tarp", P.tarp(14, 22), 6, g, 22, extra={"housing": "cot", "tier": [0, 1]})
    # Street furniture: the old bench (broken until you mend it), a tree, a lamppost, crates.
    _before(b, "mend_bench", "The broken bench", P.broken_bench(18, seed=4), 92, g, 24)
    with b.movable("bench", "Mended bench", requires={"project": "mend_bench"}):
        b.put(P.bench(18, iron=True), 92, z=24)
        for i in range(3):
            b.seat(95 + i * 5, 27, 0.0)
    with b.movable("crates", "Crates"):
        b.put(P.crate(7), 24, z=40)
        b.put(P.crate(6, "#8a6a3c", seed=3), 26, z=47)
        b.put(P.sack(), 30, z=46)
        b.seat(27.5, 43.5, 90.0, y=7)
    # Keeping the place: weeds, litter, puddles, leaves, snow - and the jobs that stay done.
    _mess(b, "street_weeds_a", "weeds", P.weeds(16, 10, seed=1), 6, g, 70)
    _mess(b, "street_weeds_b", "weeds", P.weeds(14, 9, seed=2), 54, g, 76)
    _mess(b, "street_weeds_c", "weeds", P.weeds(12, 8, seed=3), 104, g, 66)
    _mess(b, "street_litter_a", "litter", P.litter(12, 8, seed=4), 60, g, 48)
    _mess(b, "street_litter_b", "litter", P.litter(10, 8, seed=5), 86, g, 38)
    _mess(b, "street_puddle", "puddle", P.puddle(16, 10, seed=6), 14, g, 50)
    _mess(b, "street_leaves", "leaves", P.leaf_pile(16, 10, seed=7), 84, g, 74)
    _mess(b, "street_snow", "snow", P.snow_drift(20, 10, seed=8), 2, g, 32)
    for (x, w) in ((0, 44), (78, 42)):
        _before(b, "clear_verge", "The overgrown verge", P.weeds(w, 10, seed=20 + x), x, g, 82)
        for k in range(0, w - 8, 12):
            _after(b, "clear_verge", P.flowers_patch(10, 6, seed=30 + x + k), x + k, g, 85)
    _before(b, "gravel_path", "The muddy approach", P.spill(12, 26, "#5a4632", seed=9), 64, g, 64)
    _after(b, "gravel_path", P.gravel_path(12, 28), 64, g, 64)
    b.put(P.lamppost(30), 22, z=26, tag="lamp")
    b.put(P.tree(30, 10, seed=5, blossom="#f4c0d0"), 98, z=64, tag="tree")
    b.put(P.bush(10, 6, seed=9, flowers="#e86a8a"), 4, z=66)
    b.put(P.mailbox(), 86, z=24)
    b.put(P.bunting(60), 30, g + 30, 28)
    b.spot("cook", 40, 47, 80.0, requires=t0)
    b.spot("cook", 48, 33, 30.0, requires=t1)
    b.spot("helper", 72, 50, 300.0, requires=t0)
    b.spot("helper", 60, 33, 45.0, requires=t1)
    b.spot("visitor", 64, 58, 300.0)
    b.spot("visitor", 74, 52, 250.0)
    b.spot("arrive", 78, 60, 225.0)
    b.walk("door", [[SX - 2, 46], [SX - 2, 56], [70, SZ - 2]])
    b.walk("queue", [[52, 57], [58, 60], [64, 62], [70, 63], [76, 63], [82, 62]])
    b.particles("dust", box=[10, g + 4, 30, SX - 10, 40, SZ - 10], n=20)
    b.camera((SX * 0.5, 16, SZ * 0.52), 88)
    b.meta.update({"music": "hotel", "view": "town"})
    b.meta["fx"] = {"mist": 0.6}
    return b


@scene("stall")
def stall() -> SceneBuilder:
    SX, SY, SZ = 124, 66, 96
    b = SceneBuilder("stall", (SX, SY, SZ), "exterior", ground=8, seed=4)
    b.meta["surround"] = "town"
    g = 8
    kit.ground(b, vox.cobble("#8a7e6e"))
    # The market square around: the backs of neighbouring stalls and a house.
    house, night = kit.house(36, 18, 30, "#d8c4a4", "#6a5a6a", seed=31)
    b.put(house, 2, z=1)
    b.put(night, 2, z=1, layer="night")
    house, night = kit.house(30, 16, 26, "#e2d0b0", "#8a3a2e", seed=32)
    b.put(house, 84, z=1)
    b.put(night, 84, z=1, layer="night")
    b.put(P.stall_frame(30, 10, canopy="#4a7a5a", seed=3), 44, z=4)
    b.put(P.produce(seed=3), 52, g + 11, 9)
    # Your stall: counter, stove, pot; canopy as an upgrade.
    b.put(P.counter(38, 7, 10, wood="#8a5a38", top="#c8b48c", seed=4), 30, z=44, tag="counter")
    b.put(P.stall_frame(40, 18, canopy="#b4563a", seed=4, counter=False), 29, z=30, requires=_up("canopy", 2))
    b.put(P.stove(12, 8, 8), 36, z=26)
    b.put(P.pot(5.5, 8), 37, g + 8, 25, tag="pot", layer="pot", hotspot={"id": "pot", "label": "The Pot", "action": "pot"})
    b.put(P.shelf_wall(14, 12, "bowls", seed=5), 52, g, 30)
    b.put(P.bread_basket(), 56, g + 10, 46)
    b.put(P.bowl_stack(), 34, g + 10, 46)
    b.put(P.herb_pots(), 60, g + 10, 45)
    with b.movable("chalkboard", "Chalkboard", requires=_up("chalkboard", 0)):
        b.put(P.chalkboard(), 14, z=46, face="+x")
    b.put(P.flower_box(14), 30, g + 10, 50, requires=_up("flower_box", 0))
    b.put(P.tea_urn(), 64, g + 10, 45, requires=_up("tea_urn", 1))
    with b.movable("wash_rack", "Wash basin & rack", requires=_up("wash_rack", 2)):
        b.put(P.dish_rack(10), 20, z=32)
    for x in (32, 46, 60):
        b.put(P.lantern_hang(4), x, g + 22, 47, requires=_up("lanterns", 0), when="dusk")
    # Seating: two long tables with benches.
    for k, (x, z) in enumerate(((22, 64), (62, 66))):
        with b.movable(f"table{k}", "Long table"):
            b.put(P.table(22, 9, seed=k), x, z=z, tag=f"table{k}")
            b.put(P.bench(22, back=False, seed=k), x, z=z - 6)
            b.put(P.bench(22, back=False, seed=k + 2), x, z=z + 10)
            for i in range(2):
                b.seat(x + 5 + i * 10, z - 3.5, 0.0)
                b.seat(x + 5 + i * 10, z + 12.5, 180.0)
    b.put(P.lamppost(30), 100, z=50, tag="lamp")
    b.put(P.tree(30, 10, seed=8), 104, z=74, tag="tree")
    with b.movable("barrel", "Barrel"):
        b.put(P.barrel(seed=5), 14, z=28)
    with b.movable("crate", "Crate"):
        b.put(P.crate(7), 74, z=34)
    # Keeping the place.
    _mess(b, "stall_weeds", "weeds", P.weeds(12, 8, seed=11), 104, g, 86)
    _mess(b, "stall_litter_a", "litter", P.litter(12, 8, seed=12), 40, g, 80)
    _mess(b, "stall_litter_b", "litter", P.litter(10, 8, seed=13), 88, g, 62)
    _mess(b, "stall_puddle", "puddle", P.puddle(16, 10, seed=14), 6, g, 82)
    _mess(b, "stall_junk", "junk", P.stack_junk(seed=15), 4, g, 38)
    _mess(b, "stall_leaves", "leaves", P.leaf_pile(16, 10, seed=16), 84, g, 80)
    _mess(b, "stall_snow", "snow", P.snow_drift(18, 10, seed=17), 2, g, 58)
    _mess(b, "stall_cobweb", "cobweb", P.cobweb(8, seed=18), 52, g + 4, 30)
    _before(b, "scrub_flags", "Grimy flagstones", _stains(9, 70, 30, "#4a4440", seed=19), 18, g, 54)
    sign = vox.Vol(32, 5, 1, seed=20)
    sign.box(0, 0, 0, 32, 5, 1, vox.flat("#2e5a4a", 4))
    sign.box(1, 1, 0, 31, 4, 1, vox.flat("#3a7a5a", 4))
    for i in range(3, 29, 3):
        sign.box(i, 2, 0, i + 2, 3, 1, vox.flat("#f2e2a8", 3))
    stripe = vox.Vol(38, 1, 1, seed=21)
    stripe.box(0, 0, 0, 38, 1, 1, vox.cloth("#c84a3a", "#f2e2a8", 3))
    _after(b, "paint_stall", P.Prop(sign), 33, g + 3, 51)
    _after(b, "paint_stall", P.Prop(stripe), 30, g + 8, 51)
    b.put(P.bunting(70), 20, g + 32, 26)
    b.spot("cook", 44, 41, 20.0)
    b.spot("staff", 54, 40, 45.0)
    b.spot("staff", 25, 40, 60.0)
    b.spot("helper", 64, 40, 45.0)
    b.spot("visitor", 88, 58, 270.0)
    b.spot("arrive", 92, 70, 225.0)
    b.walk("door", [[SX - 2, 56], [SX - 2, 84], [90, SZ - 2]])
    b.walk("queue", [[46, 55], [52, 57], [58, 58], [66, 58], [74, 57], [82, 56], [90, 56]])
    b.camera((SX * 0.5, 16, SZ * 0.5), 90)
    b.meta.update({"music": "hotel", "view": "square"})
    b.meta["fx"] = {"mist": 0.5}
    return b


def _shop_counter(b: SceneBuilder, g: int, x: int, z: int, w: int) -> None:
    b.put(P.counter(w, 7, 11, wood="#7a4e30", top="#d8c8a8", seed=5), x, z=z, tag="counter")
    b.put(P.bowl_stack(), x + 3, g + 11, z + 1)
    b.put(P.bread_basket(), x + w - 10, g + 11, z + 1)


@scene("shop")
def shop() -> SceneBuilder:
    SX, SY, SZ = 112, 60, 92
    b = SceneBuilder("shop", (SX, SY, SZ), "interior", ground=4, seed=5)
    g = 4
    kit.interior(b, 44, floor=vox.planks("#9a6a42", "x", 3), lower=vox.planks("#4a6a5a", "y", 2),
                 upper=vox.plaster("#e4d6b8"))
    # Kitchen along the far wall: stove, the pot, shelves, pans.
    b.put(P.stove(16, 9, 9), 30, z=3)
    b.put(P.pot(6, 8), 31, g + 9, 2, tag="pot", layer="pot", hotspot={"id": "pot", "label": "The Pot", "action": "pot"})
    b.put(P.kitchen_wall(28), 26, g + 16, 2)
    b.put(P.shelf_wall(18, 14, "jars", seed=6), 52, g + 14, 2)
    b.put(P.cabinet(14, 12), 52, z=3)
    b.put(P.dish_rack(10), 68, z=3, requires=_up("dishwasher", 3))
    b.put(P.pass_window(16), 80, z=2, requires=_up("pass_window", 3))
    _shop_counter(b, g, 22, 22, 50)
    b.put(P.tea_urn(), 66, g + 11, 23, requires=_up("tea_urn", 1))
    with b.movable("dessert_case", "Dessert cabinet", requires=_up("dessert_case", 3)):
        b.put(P.dessert_case(14), 74, z=22)
    with b.movable("chalkboard", "Chalkboard", requires=_up("chalkboard", 0)):
        b.put(P.chalkboard(), 92, z=14, face="-x")
    # Left wall: the street window (hotspot), the door, a mural.
    kit.window_x(b, 30, 18, curtains="#b4563a")
    b.meta["hotspots"].append({"id": "window", "label": "Lamp Street", "action": "", "box": [0, g + 12, 30, 3, g + 30, 48]})
    kit.door_x(b, 70, 12)
    b.put(P.flower_box(16), 3, g + 12, 31, face="+x", requires=_up("flower_box", 0))
    b.put(P.mural(24, 13), 0, g + 15, 52, face="+x", requires={"flag": "clara_mural"})
    b.put(P.glow_sign(20), 0, g + 31, 28, face="+x", requires=_up("glow_sign", 3))
    for x in (30, 60, 90):
        b.light(x, 38, 46, 56, "#ffcf8a", 1.2, 0.1, tag="lanterns", requires=_up("lanterns", 0))
        b.put(P.lantern_hang(3), x - 2, 33, 4, requires=_up("lanterns", 0))
    b.light(56, 38, 56, 70, "#ffe2b8", 0.9, 0.0)
    # Dining room: tables and booths.
    for k, (x, z, sides) in enumerate(((28, 46, ("n", "s", "w")), (56, 50, ("n", "s", "e")), (30, 72, ("n", "e")),
                                       (70, 74, ("n", "w")))):
        with b.movable(f"table{k}", "Table"):
            _table_with_chairs(b, x, z, k, sides, w=12, d=9)
    # Booths along the right far wall (x large, z small) appear with the upgrade.
    with b.movable("booths", "Cosy booth", requires=_up("booths", 3)):
        b.put(P.booth(16, "#7a2e2e"), 92, z=34, face="-x")
        b.put(P.table(10, 14, seed=9), 81, z=35)
        b.seat(94.5, 38, 270.0)
        b.seat(94.5, 46, 270.0)
    with b.movable("plant", "Potted plant"):
        b.put(P.plant_pot(12), 100, z=80)
    with b.movable("coat_rack", "Coat rack"):
        b.put(P.coat_rack(), 4, z=84, face="+x")
    # Keeping the place.
    _mess(b, "shop_spill_a", "spill", P.spill(9, 6, "#8a5a2e", seed=31), 44, g, 62)
    _mess(b, "shop_spill_b", "spill", P.spill(8, 6, "#6a3a4a", seed=32), 84, g, 64)
    _mess(b, "shop_litter", "litter", P.litter(10, 8, seed=33), 18, g, 58)
    _mess(b, "shop_cobweb_a", "cobweb", P.cobweb(10, seed=34), 2, g + 30, 2)
    _mess(b, "shop_cobweb_b", "cobweb", P.cobweb(8, seed=35), 2, g + 32, 56)
    _mess(b, "shop_junk", "junk", P.stack_junk(seed=36), 6, g, 6)
    _before(b, "fix_boards", "Loose floorboards", _loose_boards(37), 40, g, 58)
    _before(b, "limewash", "Damp stains", _wall_patch(12, 9, "#a8a488", seed=38), 60, g + 24, 2, hot=True)
    _before(b, "limewash", "Damp stains", _wall_patch(9, 7, "#9a9a80", seed=39), 86, g + 18, 2, hot=False)
    # The cot in the back room corner (while you live above the shop).
    bed = P.bed(12, 22, quilt="#8a6a4a", cot=True)
    b.put(bed, 96, z=2, requires={"housing": "cot"})
    b.spot("cook", 37, 16, 45.0)
    b.spot("staff", 52, 16, 45.0)
    b.spot("staff", 70, 30, 30.0)
    b.spot("helper", 26, 16, 60.0)
    b.spot("apprentice", 60, 14, 45.0)
    b.spot("visitor", 84, 56, 300.0)
    b.spot("arrive", 12, 76, 60.0)
    b.walk("door", [[4, 76], [4, 80]])
    b.walk("queue", [[46, 34], [40, 36], [32, 37], [24, 38], [16, 40], [12, 46], [12, 54], [12, 62], [12, 70]])
    b.particles("dust", box=[8, g + 6, 8, SX - 8, 40, SZ - 8], n=30)
    b.camera((SX * 0.5, 14, SZ * 0.5), 84)
    b.meta.update({"music": "hotel", "view": "street"})
    b.meta["ambient"]["warmth"] = 0.7
    return b


@scene("restaurant")
def restaurant() -> SceneBuilder:
    SX, SY, SZ = 136, 66, 108
    b = SceneBuilder("restaurant", (SX, SY, SZ), "interior", ground=4, seed=6)
    g = 4
    kit.interior(b, 50, floor=vox.planks("#6e4630", "x", 4), lower=vox.planks("#5a2e2a", "y", 2),
                 upper=vox.plaster("#ead8b8"))
    # Far wall: the open kitchen, the hearth, the pot on its plinth.
    b.put(P.fireplace(24, 32, 9, seed=7), 8, z=2, tag="hearth")
    b.put(P.stove(18, 9, 10), 38, z=3)
    b.put(P.pot(7, 9), 39, g + 9, 2, tag="pot", layer="pot", hotspot={"id": "pot", "label": "The Pot", "action": "pot"})
    b.put(P.kitchen_wall(30), 36, g + 18, 2)
    b.put(P.shelf_wall(20, 16, "jars", seed=8), 70, g + 14, 2)
    b.put(P.cabinet(16, 12), 70, z=3)
    b.put(P.pass_window(18), 92, z=2, requires=_up("pass_window", 3))
    kit.window_z(b, 114, 14, curtains="#5a2e2a")
    b.put(P.counter(62, 7, 11, wood="#5a3424", top="#e8dcc4", seed=9), 30, z=24, tag="counter")
    b.put(P.tea_urn(), 82, g + 11, 25, requires=_up("tea_urn", 1))
    with b.movable("dessert_case", "Dessert cabinet", requires=_up("dessert_case", 3)):
        b.put(P.dessert_case(16), 96, z=24)
    # Left wall: windows, the door, the mural, the stage.
    kit.window_x(b, 34, 16, curtains="#5a2e2a")
    kit.door_x(b, 88, 12)
    b.put(P.mural(26, 14), 0, g + 18, 56, face="+x", requires={"flag": "clara_mural"})
    b.put(P.glow_sign(22), 0, g + 36, 32, face="+x", requires=_up("glow_sign", 3))
    with b.movable("stage", "Musicians' corner", requires=_up("stage", 4)):
        b.put(P.stage(22, 18), 3, z=58)
        b.put(P.piano(), 3, g + 4, 62, face="+x")
        b.spot("musician", 12, 66, 90.0, y=4)
    b.put(P.cellar_door(), 112, g, 40, requires=_up("cellar", 4))
    with b.movable("cellar_barrel", "Cider barrel", requires=_up("cellar", 4)):
        b.put(P.barrel(seed=9), 122, z=36)
    with b.movable("appetizers", "Small plates bar", requires=_up("appetizers", 4)):
        b.put(P.table(16, 8, cloth="#efe6d2", seed=4), 108, z=58)
        sv = vox.Vol(16, 3, 8)
        for i in range(3):
            P.place_setting(sv, 1 + i * 5, 0, 2, food=["#d86a4a", "#e8c050", "#7aa84a"][i], mug=False)
        b.put(P.Prop(sv), 108, g + 9, 58)
    for (x, z) in ((40, 50), (80, 50), (40, 84), (86, 84)):
        b.light(x, 44, z, 60, "#ffc888", 1.3, 0.15, tag="chandelier")
    b.put(P.wall_lamp(), 60, g + 24, 2)
    b.put(P.wall_lamp(), 2, g + 26, 50, face="+x")
    # Dining room.
    for k, (x, z, sides) in enumerate(((36, 44, ("n", "s", "w", "e")), (70, 46, ("n", "s", "e")), (38, 76, ("n", "s", "e")),
                                       (72, 80, ("n", "s", "w", "e")))):
        with b.movable(f"table{k}", "Table"):
            _table_with_chairs(b, x, z, k, sides, cloth="#efe6d2")
    with b.movable("booths", "Cosy booth", requires=_up("booths", 3)):
        b.put(P.booth(18, "#5a2e2a"), 118, z=70, face="-x")
        b.put(P.table(10, 16, cloth="#efe6d2", seed=12), 108, z=71)
        for z in (74, 82):
            b.seat(119.5, z, 270.0)
    with b.movable("plant_a", "Potted plant"):
        b.put(P.plant_pot(14, seed=6), 126, z=96)
    with b.movable("plant_b", "Potted plant"):
        b.put(P.plant_pot(12, seed=7), 4, z=98)
    # Keeping the place.
    _mess(b, "rest_spill_a", "spill", P.spill(9, 6, "#8a5a2e", seed=41), 52, g, 64)
    _mess(b, "rest_spill_b", "spill", P.spill(8, 6, "#6a2a3a", seed=42), 92, g, 66)
    _mess(b, "rest_spill_c", "spill", P.spill(10, 7, "#8a6a2e", seed=43), 60, g, 98)
    _mess(b, "rest_litter", "litter", P.litter(10, 8, seed=44), 100, g, 92)
    _mess(b, "rest_cobweb_a", "cobweb", P.cobweb(10, seed=45), 2, g + 36, 2)
    _mess(b, "rest_cobweb_b", "cobweb", P.cobweb(8, seed=46), 2, g + 38, 80)
    _mess(b, "rest_junk", "junk", P.stack_junk(seed=47), 124, g, 8)
    _before(b, "wax_floors", "Scuffed floors", _stains(10, 80, 50, "#3a2a22", seed=48), 26, g, 40)
    for zz in (31, 51):
        _after(b, "curtains", _drape(24, "#7a1e2a", seed=zz), 2, g + 12, zz)
    for xx in (111, 128):
        _after(b, "curtains", _drape_z(22, "#7a1e2a", seed=xx), xx, g + 13, 2)
    b.spot("cook", 47, 21, 30.0)
    for (x, z) in ((60, 16), (74, 18), (100, 36), (26, 40)):
        b.spot("staff", x, z, 45.0)
    b.spot("helper", 34, 16, 60.0)
    b.spot("apprentice", 66, 14, 45.0)
    b.spot("visitor", 100, 52, 300.0)
    b.spot("arrive", 12, 92, 60.0)
    b.walk("door", [[4, 94], [4, 98]])
    b.walk("queue", [[56, 35], [48, 37], [40, 38], [32, 38], [28, 42], [28, 50], [28, 58], [28, 66], [28, 74], [28, 82]])
    b.particles("dust", box=[8, g + 6, 8, SX - 8, 44, SZ - 8], n=30)
    b.particles("embers", x=20, y=g + 8, z=8)
    b.camera((SX * 0.5, 14, SZ * 0.5), 100)
    b.meta.update({"music": "hotel", "view": "square"})
    b.meta["ambient"]["warmth"] = 0.85
    return b
