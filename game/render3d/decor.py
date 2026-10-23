"""Decor you buy and place yourself: each catalog id becomes a small movable piece.

The catalog (names, prices, effects) lives in balance.json under "decor"; this
module only knows how each piece looks.
"""
from __future__ import annotations

from typing import Callable

import numpy as np

from . import nav, voxmesh
from . import props as P
from . import vox
from .voxmesh import FLAG_SHADOW_ONLY


def _group(*parts: tuple) -> P.Prop:
    """Combine (prop, x, y, z) parts into one prop."""
    sx = max(p.vol.shape[0] + x for p, x, y, z in parts)
    sy = max(p.vol.shape[1] + y for p, x, y, z in parts)
    sz = max(p.vol.shape[2] + z for p, x, y, z in parts)
    v = vox.Vol(sx, sy, sz)
    out = P.Prop(v)
    for p, x, y, z in parts:
        v.blit(p.vol, x, y, z)
        for L in p.lights:
            out.lights.append(dict(L, x=L["x"] + x, y=L["y"] + y, z=L["z"] + z))
    return out


def _side_table() -> P.Prop:
    return _group((P.table(8, 8, seed=41), 0, 0, 0), (P.candle(seed=4), 3, 8, 3))


def _crates() -> P.Prop:
    return _group((P.crate(7), 0, 0, 0), (P.crate(6, "#8a6a3c", seed=3), 8, 0, 1), (P.crate(6, seed=5), 1, 7, 1))


def _reading_lamp() -> P.Prop:
    p = P.lamppost(13, "#ffd8a0")
    for L in p.lights:
        L["when"] = "always"
        L["r"] = 30
        L["i"] = 1.0
    return p


LOOKS: dict[str, Callable[[], P.Prop]] = {
    "fern": lambda: P.plant_pot(12, seed=3),
    "lemon_tree": lambda: P.plant_pot(17, seed=8, col="#c87a4a"),
    "flower_tub": lambda: P.flower_buckets(seed=12),
    "barrel": lambda: P.barrel(seed=4),
    "crates": _crates,
    "bench": lambda: P.bench(16, seed=6),
    "lamp_post": lambda: P.lamppost(18, "#ffcf8a"),
    "side_table": _side_table,
    "armchair": lambda: P.couch(11, "#8a4a3a", seed=9),
    "reading_lamp": _reading_lamp,
    "tall_clock": lambda: P.clock_tall(seed=3),
    "easel": lambda: P.easel(seed=7, painting="#a86a5a"),
    "rug_small": lambda: P.rug(16, 12, "#4a5a7a", "#d8b060", seed=8),
    "bookcase": lambda: P.bookshelf(12, 20, seed=13),
    "coat_rack": lambda: P.coat_rack(seed=8),
}

_CACHE: dict[tuple, dict] = {}


def movable(did: str, ground: int, label: str = "") -> dict:
    """A decor piece as a movable (same shape as a compiled scene movable)."""
    key = (did, ground)
    if key in _CACHE:
        return _CACHE[key]
    p = LOOKS.get(did, LOOKS["fern"])()
    v = p.vol
    sx, sy, sz = v.shape
    lo = 2
    hi = max(lo + 1, nav.CLEARANCE)
    band = v.solid[:, lo:hi, :] & ((v.flags[:, lo:hi, :] & FLAG_SHADOW_ONLY) == 0)
    mask = band.any(axis=1)
    mesh = voxmesh.mesh(v.as_dict(), floor_ao=True)
    info = {"key": "", "label": label or did, "requires": None, "flat": sy <= 2, "origin": [0, ground, 0],
            "size": [sx, sy, sz], "seats": [], "spots": {}, "lights": [dict(L) for L in p.lights], "hotspots": [],
            "tags": {}, "decor": did}
    out = {"info": info, "mesh": mesh, "mask": mask}
    _CACHE[key] = out
    return out


def all_looks() -> list[str]:
    return sorted(LOOKS)
