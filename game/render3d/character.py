"""Voxel people built from the `look` data in content/characters.py.

Parts (each its own small volume with a pivot) so limbs can swing:
    head (with hair, face and accessories; one per expression), torso (with
    outfit details and skirt), arm_l, arm_r, leg_l, leg_r.
Local space: feet at y=0, facing +z, centred on x=0,z=0.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from . import vox
from .vox import Vol, hx, shade

EXPRESSIONS = ("neutral", "happy", "laugh", "sad", "angry", "surprised", "shy", "thoughtful")


@dataclass
class Part:
    vol: Vol
    offset: tuple          # where the volume's (0,0,0) sits relative to the pivot
    pivot: tuple           # pivot in character local space


@dataclass
class Body:
    parts: dict = field(default_factory=dict)
    height: float = 21.0
    leg_len: float = 6.0
    child: bool = False


def _dims(look: dict) -> dict:
    child = look.get("build") == "child"
    wide = 1 if look.get("build") in ("round", "broad") else 0
    if child:
        return dict(leg=4, torso=5, head=7, tw=6, td=4, wide=0, child=True)
    h = max(-1, min(1, look.get("height", 0)))
    return dict(leg=6 + max(0, h), torso=7, head=8, tw=6 + wide * 2, td=4 + wide, wide=wide, child=False)


def _c(look, key, default="#888888"):
    return hx(look.get(key, default))


def build(look: dict, expr: str = "neutral") -> Body:
    d = _dims(look)
    skin = _c(look, "skin")
    top = _c(look, "top")
    top2 = _c(look, "top2")
    bottom = _c(look, "bottom")
    shoes = hx("#3a2a24") if look.get("outfit") != "chef_coat" else hx("#1c1c22")
    leg, torso_h, head = d["leg"], d["torso"], d["head"]
    tw, td = d["tw"], d["td"]
    body = Body(child=d["child"], leg_len=leg)

    # ---------------------------------------------------------------- legs
    long_skirt = look.get("outfit") in ("smock", "pinafore", "shawl")
    for side, name in ((-1, "leg_l"), (1, "leg_r")):
        lw = tw // 2 - (0 if d["wide"] else 0)
        v = Vol(lw, leg, 3, seed=hash(name) & 0xff)
        v.box(0, 2, 0, lw, leg, 3, vox.flat(bottom, 5))
        v.box(0, 0, 0, lw, 2, 3, vox.flat(shoes, 4))
        v.box(0, 0, 3 - 1, lw, 1, 3, vox.flat(shade(shoes, 0.3), 3))
        x0 = -lw if side < 0 else 0
        body.parts[name] = Part(v, (x0, -leg, -1.5), (0.0, float(leg), 0.0))

    # ---------------------------------------------------------------- torso
    tv = Vol(tw + 2, torso_h + 4, td + 2, seed=7)
    tv.box(1, 0, 1, tw + 1, torso_h, td + 1, vox.flat(top, 5))
    # Shoulders rounded: trim the top corners.
    tv.clear(1, torso_h - 1, 1, 2, torso_h, td + 1)
    tv.clear(tw, torso_h - 1, 1, tw + 1, torso_h, td + 1)
    o = look.get("outfit", "")
    fz = td  # front layer z index (inside the volume, +1 offset)
    if o == "apron":
        tv.box(2, 0, td, tw, torso_h - 2, td + 2, vox.flat(top2, 4))
        tv.box(2, torso_h - 2, td, 3, torso_h, td + 2, vox.flat(top2, 4))
        tv.box(tw - 1, torso_h - 2, td, tw, torso_h, td + 2, vox.flat(top2, 4))
    elif o == "waistcoat":
        tv.box(1, 0, td, tw // 2, torso_h - 1, td + 2, vox.flat(top2, 4))
        tv.box(tw // 2 + 2, 0, td, tw + 1, torso_h - 1, td + 2, vox.flat(top2, 4))
        for y in range(1, torso_h - 2, 2):
            tv.box(tw // 2, y, td + 1, tw // 2 + 1, y + 1, td + 2, vox.flat("#d9b45a", 2))
    elif o == "coat":
        tv.box(tw // 2, 0, td, tw // 2 + 1, torso_h, td + 2, vox.flat(shade(top, -0.4), 3))
        tv.box(tw // 2 - 1, torso_h - 2, td, tw // 2 + 2, torso_h, td + 2, vox.flat(top2, 3))
    elif o == "cardigan":
        tv.box(tw // 2, 0, td, tw // 2 + 1, torso_h, td + 2, vox.flat(top2, 3))
    elif o == "chef_coat":
        for y in range(1, torso_h - 1, 2):
            tv.box(tw // 2 - 1, y, td + 1, tw // 2, y + 1, td + 2, vox.flat("#c8c8c8", 2))
            tv.box(tw // 2 + 2, y, td + 1, tw // 2 + 3, y + 1, td + 2, vox.flat("#c8c8c8", 2))
        tv.box(2, torso_h - 1, 1, tw, torso_h + 1, td + 1, vox.flat(top2, 3))
    elif o == "suit":
        tv.box(tw // 2, torso_h - 4, td, tw // 2 + 2, torso_h, td + 2, vox.flat("#e9e4d8", 3))
        tv.box(tw // 2, torso_h - 4, td + 1, tw // 2 + 2, torso_h - 2, td + 2, vox.flat(look.get("accent", "#7a2a2a"), 3))
    elif o == "postbag":
        for y in range(torso_h):
            x = 1 + int(y * tw / torso_h)
            tv.box(x, y, td, x + 1, y + 1, td + 2, vox.flat(top2, 3))
        tv.box(0, 0, 1, 2, 3, td + 1, vox.flat(top2, 3))
    elif o == "shawl":
        tv.box(0, torso_h - 3, 0, tw + 2, torso_h, td + 2, vox.flat(top2, 5))
    elif o in ("smock", "pinafore"):
        tv.box(1, torso_h - 2, 1, tw + 1, torso_h, td + 1, vox.flat(top2, 4))
        if o == "pinafore":
            tv.box(2, 0, td, tw, torso_h - 2, td + 2, vox.flat(top2, 4))
    if "pocketwatch" in look.get("extra", []):
        tv.box(2, 2, td + 1, 3, 3, td + 2, vox.flat("#e8c050", 2))
    body.parts["torso"] = Part(tv, (-(tw + 2) / 2, 0, -(td + 2) / 2), (0.0, float(leg), 0.0))

    # Skirt / apron skirt / coat tails hang from the torso over the thighs.
    if long_skirt or o in ("apron", "coat"):
        sl = leg - (1 if long_skirt else 3) if not d["child"] else leg - 1
        sv = Vol(tw + 4, max(1, sl), td + 4, seed=8)
        for y in range(sl):
            grow = (sl - y) // 2
            mat = vox.flat(bottom if o == "smock" else (top2 if o in ("apron", "pinafore") else top), 4)
            if o == "apron":
                sv.box(2, y, td + 1, tw + 2, y + 1, td + 3, mat)
            else:
                g = min(2, 2 - grow // 2)
                sv.box(g, y, g, tw + 4 - g, y + 1, td + 4 - g, mat)
        body.parts["skirt"] = Part(sv, (-(tw + 4) / 2, -sl, -(td + 4) / 2), (0.0, float(leg), 0.0))

    # ---------------------------------------------------------------- arms
    arm_len = torso_h - (1 if not d["child"] else 0)
    for side, name in ((-1, "arm_l"), (1, "arm_r")):
        v = Vol(2, arm_len, 2, seed=3)
        v.box(0, 2, 0, 2, arm_len, 2, vox.flat(top, 5))
        v.box(0, 0, 0, 2, 2, 2, vox.flat(skin, 4))
        x = -(tw / 2) - 2 if side < 0 else tw / 2
        body.parts[name] = Part(v, (0.0, -arm_len, -1.0), (x, float(leg + torso_h - 0.5), 0.0))

    # ---------------------------------------------------------------- head
    hv = head_volume(look, expr, head)
    pad = 2
    body.parts["head"] = Part(hv, (-(head + 2 * pad) / 2, -1, -(head + 2 * pad) / 2), (0.0, float(leg + torso_h), 0.0))
    body.height = leg + torso_h + head + 1
    return body


def head_volume(look: dict, expr: str, n: int) -> Vol:
    """An n^3 head in a volume padded by 2 voxels for hair and hats, extra height for buns and toques."""
    pad = 2
    S = n + 2 * pad
    H = n + 12
    v = Vol(S, H, S, seed=11)
    skin = _c(look, "skin")
    hair = _c(look, "hair")
    eyes = _c(look, "eyes")
    st = look.get("hair_style", "short_messy")
    ex = look.get("extra", [])
    x0, z0, y0 = pad, pad, 1
    x1, z1, y1 = pad + n, pad + n, 1 + n
    # Head block with softened edges.
    v.box(x0, y0, z0, x1, y1, z1, vox.flat(skin, 3))
    for (cx, cz) in ((x0, z0), (x1 - 1, z0), (x0, z1 - 1), (x1 - 1, z1 - 1)):
        v.clear(cx, y1 - 1, cz, cx + 1, y1, cz + 1)
        v.clear(cx, y0, cz, cx + 1, y0 + 1, cz + 1)
    # Neck.
    v.box(pad + n // 2 - 1, 0, pad + n // 2 - 1, pad + n // 2 + 1, 1, pad + n // 2 + 1, vox.flat(shade(skin, -0.2), 2))
    fz = z1 - 1           # face layer
    ey = y0 + n // 2 - 1  # eye row (lower of the two)
    cx = pad + n // 2     # face centre column (between voxels cx-1 and cx)

    def px(x, y, col, z=None):
        z = fz if z is None else z
        if 0 <= x < S and 0 <= y < H and 0 <= z < S:
            v.solid[x, y, z] = True
            v.color[x, y, z] = col
            v.flags[x, y, z] = 0

    hair_m = _hair_mat(hair, y0, n)
    hair_dark = shade(hair, -0.3)
    # ---- hair: crown always covers the top; style decides sides, back, fringe.
    v.box(x0 - 1, y1 - 2, z0 - 1, x1 + 1, y1 + 1, z1 + 1, hair_m)
    v.box(x0 - 1, y0 + 2, z0 - 1, x1 + 1, y1, z0 + 2, hair_m)  # back of head
    sides_to = {"long_wavy": y0 - 3, "long_straight": y0 - 2, "sleek_bob": y0 + 1, "pigtails": y0 + 3, "curly": y0 + 2,
                "short_messy": y0 + 3, "bun": y0 + 4, "bun_low": y0 + 3, "ponytail": y0 + 4, "slick": y0 + 4,
                "side_part": y0 + 4, "bald_sides": y0 + 3}.get(st, y0 + 3)
    if st != "bald_sides":
        v.box(x0 - 1, max(0, sides_to), z0 - 1, x0, y1, z1 - 2, hair_m)
        v.box(x1, max(0, sides_to), z0 - 1, x1 + 1, y1, z1 - 2, hair_m)
    else:
        v.clear(x0 - 1, y1 - 2, z0 - 1, x1 + 1, y1 + 1, z1 + 1)
        v.box(x0 - 1, y0 + 2, z0, x0, y0 + 5, z1 - 2, hair_m)
        v.box(x1, y0 + 2, z0, x1 + 1, y0 + 5, z1 - 2, hair_m)
    if st in ("long_wavy", "long_straight"):
        v.box(x0 - 1, 0, z0 - 1, x1 + 1, y1, z0 + 2, hair_m)
        v.box(x0 - 1, 0, z0 - 1, x1 + 1, 1, z0 + 3, vox.flat(hair_dark, 6))
    # Fringe across the forehead.
    fringe_rows = {"sleek_bob": 2, "pigtails": 2, "short_messy": 1, "curly": 1, "long_wavy": 1, "long_straight": 1}.get(st, 1)
    if st != "bald_sides":
        v.box(x0, y1 - fringe_rows, z1 - 1, x1, y1, z1 + 1, hair_m)
        if st in ("long_wavy", "long_straight", "side_part"):
            # A side part: the hair sweeps down over one temple.
            v.box(x0, y1 - fringe_rows - 1, z1 - 1, cx - 1, y1, z1 + 1, hair_m)
        if st == "short_messy":
            for xx in range(x0, x1, 2):
                px(xx, y1 - fringe_rows - 1, hair, z1)
    if st == "curly":
        rng = np.random.default_rng(3)
        for _ in range(40):
            xx, yy, zz = rng.integers(x0 - 2, x1 + 2), rng.integers(y1 - 3, y1 + 2), rng.integers(z0 - 2, z1)
            if 0 <= xx < S and 0 <= zz < S:
                v.box(xx, yy, zz, xx + 1, yy + 1, zz + 1, hair_m)
    if st == "bun":
        v.sphere(pad + n / 2, y1 + 2, pad + n / 2 - 1, 2.6, 2.2, 2.6, hair_m)
    if st == "bun_low":
        v.sphere(pad + n / 2, y0 + 3, z0 - 1.5, 2.4, 2.4, 2.0, hair_m)
    if st == "ponytail":
        v.box(cx - 1, y0, z0 - 3, cx + 1, y1 - 1, z0 - 1, hair_m)
    if st == "pigtails":
        v.box(x0 - 3, y0 - 1, cx - 1, x0 - 1, y0 + 4, cx + 1, hair_m)
        v.box(x1 + 1, y0 - 1, cx - 1, x1 + 3, y0 + 4, cx + 1, hair_m)
    if st == "slick":
        v.box(x0, y1 - 1, z0, x1, y1 + 1, z1, vox.flat(shade(hair, 0.2), 4))

    # ---- face
    line = shade(skin, -0.85)
    white = (246, 241, 232)
    blush = (int(skin[0] * 0.6 + 255 * 0.4), int(skin[1] * 0.55 + 110 * 0.45), int(skin[2] * 0.55 + 140 * 0.45))
    lx, rx = cx - 3, cx + 1      # left eye columns lx..lx+1, right rx..rx+1
    if n <= 7:
        lx, rx = cx - 3, cx + 1
    closed = expr in ("happy", "laugh", "shy")
    for ex_x in (lx, rx):
        if expr == "surprised":
            px(ex_x, ey, white)
            px(ex_x + 1, ey, eyes)
            px(ex_x, ey + 1, white)
            px(ex_x + 1, ey + 1, eyes)
        elif closed:
            px(ex_x, ey, line)
            px(ex_x + 1, ey, line)
        elif expr == "sad":
            px(ex_x, ey, eyes)
            px(ex_x + 1, ey, eyes if ex_x == lx else white)
        else:
            px(ex_x, ey, eyes if ex_x == rx or expr != "thoughtful" else white)
            px(ex_x + 1, ey, white if ex_x == lx else eyes)
            px(ex_x, ey + 1, eyes)
            px(ex_x + 1, ey + 1, eyes)
            px(ex_x + (1 if ex_x == lx else 0), ey + 1, (255, 255, 255))
    # Brows.
    by = ey + 2 if expr != "surprised" else ey + 3
    bc = shade(hair, -0.2)
    for ex_x, side in ((lx, -1), (rx, 1)):
        inner, outer = (ex_x + 1, ex_x) if side < 0 else (ex_x, ex_x + 1)
        if expr in ("angry",):
            px(inner, by - 1 if by - 1 > ey + 1 else by, bc)
            px(outer, by, bc)
        elif expr in ("sad", "shy"):
            px(inner, by, bc)
            px(outer, by - 1 if by - 1 > ey + 1 else by, bc)
        elif expr == "thoughtful" and side > 0:
            px(inner, by + 1, bc)
            px(outer, by + 1, bc)
        else:
            px(inner, by, bc)
            px(outer, by, bc)
    # Cheeks.
    if expr in ("happy", "laugh", "shy") or "freckles" in ex:
        px(lx - 1 if lx - 1 >= x0 else lx, ey - 1, blush)
        px(rx + 2 if rx + 2 < x1 else rx + 1, ey - 1, blush)
    if "freckles" in ex:
        px(lx, ey - 1, shade(skin, -0.3))
        px(rx + 1, ey - 1, shade(skin, -0.3))
    # Mouth.
    my = ey - 2
    lip = (int(skin[0] * 0.6 + 160 * 0.4), int(skin[1] * 0.5 + 60 * 0.5), int(skin[2] * 0.5 + 70 * 0.5))
    dark = (70, 26, 34)
    if expr == "neutral":
        px(cx - 1, my, lip)
        px(cx, my, lip)
    elif expr in ("happy", "shy"):
        px(cx - 2, my + 1 if expr == "happy" else my, lip)
        px(cx - 1, my, lip)
        px(cx, my, lip)
        px(cx + 1, my + 1 if expr == "happy" else my, lip)
    elif expr == "laugh":
        for xx in (cx - 2, cx - 1, cx, cx + 1):
            px(xx, my, dark)
        px(cx - 1, my - 1, dark)
        px(cx, my - 1, (200, 80, 90))
    elif expr == "sad":
        px(cx - 2, my - 1, lip)
        px(cx - 1, my, lip)
        px(cx, my, lip)
        px(cx + 1, my - 1, lip)
    elif expr == "angry":
        for xx in (cx - 2, cx - 1, cx, cx + 1):
            px(xx, my, dark)
    elif expr == "surprised":
        px(cx - 1, my, dark)
        px(cx, my, dark)
        px(cx - 1, my - 1, dark)
        px(cx, my - 1, dark)
    elif expr == "thoughtful":
        px(cx, my, lip)
        px(cx + 1, my + 1, lip)

    # ---- facial hair and accessories (one layer proud of the face)
    if "beard_full" in ex or "beard_white" in ex:
        bcol = hair if "beard_white" not in ex else hx("#d8d4cc")
        bm = vox.flat(bcol, 8)
        v.box(x0, y0, z1, x1, my + 2, z1 + 1, bm)
        v.box(x0, y0, z1 - 3, x0 + 1, ey, z1, bm)
        v.box(x1 - 1, y0, z1 - 3, x1, ey, z1, bm)
        v.box(x0 + 1, y0 - 1, z1 - 2, x1 - 1, y0, z1 + 1, bm)
        v.clear(cx - 1, my, z1, cx + 1, my + 1, z1 + 1)
        if expr == "laugh":
            px(cx - 1, my, dark, z1)
            px(cx, my, dark, z1)
    if "moustache" in ex:
        mc = hair
        for xx in (cx - 2, cx - 1, cx, cx + 1):
            px(xx, my + 1, mc, z1)
        px(cx - 3, my + 2, mc, z1)
        px(cx + 2, my + 2, mc, z1)
    if "sideburns" in ex:
        v.box(x0 - 1, ey - 2, z1 - 3, x0, ey + 1, z1 - 1, vox.flat(hair, 4))
        v.box(x1, ey - 2, z1 - 3, x1 + 1, ey + 1, z1 - 1, vox.flat(hair, 4))
    gold = hx("#d9b45a")
    if any(g in ex for g in ("glasses", "glasses_round", "spectacles_half")):
        frame = hx("#2a1e22") if "glasses" in ex else hx("#b08a3a")
        for ex_x in (lx, rx):
            outer = ex_x - 1 if ex_x == lx else ex_x + 2
            px(outer, ey + 1, frame, z1)
            if "spectacles_half" in ex:
                px(ex_x, ey, frame, z1)
                px(ex_x + 1, ey, frame, z1)
            else:
                px(ex_x, ey + 2, frame, z1)
                px(ex_x + 1, ey + 2, frame, z1)
        px(cx - 1, ey + 1, frame, z1)
        px(cx, ey + 1, frame, z1)
    if "monocle" in ex:
        for (dx, dy) in ((2, 0), (2, 1), (0, 2), (1, 2)):
            px(rx + dx, ey + dy, gold, z1)
        px(rx + 2, ey - 1, gold, z1)
        px(rx + 2, ey - 2, gold, z1 - 1)
    if "earrings" in ex:
        px(x0 - 1, ey - 2, gold, z1 - 3)
        px(x1, ey - 2, gold, z1 - 3)
    if "flower_pin" in ex:
        petal = _c(look, "accent")
        for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
            px(x1 - 2 + dx, y1 - 1 + dy, petal, z1)
        px(x1 - 1, y1, (245, 210, 90), z1 + 1)
    if "paint_smudge" in ex:
        px(rx + 1, ey - 2, (74, 120, 200))
    if "bandana" in ex:
        v.box(x0 - 1, y1 - 3, z0 - 1, x1 + 1, y1 - 1, z1 + 1, vox.flat(_c(look, "accent"), 5))
        v.box(x0, y1 - 3, z0 - 3, x0 + 2, y1 - 2, z0 - 1, vox.flat(_c(look, "accent"), 5))
    if "cap" in ex or "cap_post" in ex:
        cc = hx("#5a5a62") if "cap" in ex else _c(look, "accent")
        v.box(x0 - 1, y1 - 1, z0 - 1, x1 + 1, y1 + 2, z1 + 1, vox.flat(cc, 5))
        v.box(x0, y1 - 1, z1 + 1, x1, y1, z1 + 2, vox.flat(shade(cc, -0.3), 3))
    if "toque" in ex:
        white_m = vox.flat("#f4f2ec", 6)
        v.box(x0 - 1, y1 - 1, z0 - 1, x1 + 1, y1 + 2, z1 + 1, white_m)
        v.sphere(pad + n / 2, y1 + 5, pad + n / 2, n / 2 + 1.2, 3.6, n / 2 + 1.2, white_m)
    return v


def _hair_mat(c, y0: int, n: int) -> vox.Material:
    """Hair: darker toward the nape, strand stripes, a sheen band near the crown."""
    base = np.array(c, dtype=np.float32)

    def fn(X, Y, Z, rng):
        t = np.clip((Y - y0) / max(1, n), -0.4, 1.2)
        k = 0.72 + 0.28 * t
        strand = ((X + Z) % 3 == 0) * -10.0 + (vox._hash(X, Y, Z, 21) - 0.5) * 10
        col = base[None, None, None, :] * k[..., None] + strand[..., None]
        sheen = (Y == y0 + n - 2) & ((X + Z) % 4 < 2)
        col[sheen] += 22
        return col
    return vox.Material(fn)


@lru_cache(maxsize=None)
def body_for(key: str, expr: str = "neutral") -> Body:
    from ..content import characters as C
    if key.startswith("player_"):
        look = C.PLAYER_LOOKS[int(key.split("_")[1]) % len(C.PLAYER_LOOKS)]
    elif key.startswith("folk_"):
        from .folk import folk_look
        look = folk_look(int(key.split("_")[1]))
    else:
        look = C.get(key).look
    return build(look, expr)
