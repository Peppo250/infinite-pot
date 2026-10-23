"""Authoring and loading voxel dioramas.

A scene is one big static volume (meshed once, with baked AO), any number of
"gated" props that appear only when the game says so (upgrades, furniture,
flags), and metadata in world units:

    lights    [{x y z r color i flicker when tag requires?}]
    spots     {name: [[x, z, angle_deg, pose], ...]}       pose: stand | sit
    seats     [{x z angle table requires?}]                customers' chairs
    walk      {door: [[x, z]...], queue: [[x, z]...]}
    hotspots  [{id label action box:[x0 y0 z0 x1 y1 z1] requires?}]
    particles [{kind x y z ...}]
    camera    {target:[x y z], zoom}
    ground    floor height actors stand on

Coordinates: x east, z south, y up; the camera looks from +x+z toward the
origin, so the walls at x=0 and z=0 are the far walls.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Callable, Optional

import numpy as np

from . import nav, voxmesh
from .props import Prop
from .vox import Vol
from .voxmesh import FLAG_SHADOW_ONLY

FACE_K = {"+z": 0, "-x": 1, "-z": 2, "+x": 3}
FACE_ANGLE = {"+z": 0.0, "+x": 90.0, "-z": 180.0, "-x": 270.0}


def _rot_point(x: float, z: float, sx: int, sz: int, k: int) -> tuple[float, float, int, int]:
    """Rotate a continuous point inside an sx*sz footprint by k quarter turns (matching np.rot90 axes (0, 2))."""
    for _ in range(k % 4):
        x, z = sz - z, x
        sx, sz = sz, sx
    return x, z, sx, sz


class SceneBuilder:
    def __init__(self, sid: str, size: tuple, kind: str = "interior", ground: int = 3, seed: int = 1) -> None:
        self.sid = sid
        self.vol = Vol(*size, seed=seed)
        self.size = size
        self.gated: list[tuple[dict, Vol, tuple, str]] = []
        self.meta: dict = {
            "id": sid, "size": list(size), "kind": kind, "ground": ground,
            "lights": [], "spots": {}, "seats": [], "walk": {}, "hotspots": [], "particles": [],
            "camera": {"target": [size[0] / 2, ground + 8, size[2] / 2], "zoom": 80.0},
            "ambient": {"interior": kind == "interior"}, "fx": {}, "tags": {}, "water": None,
        }

    # ---------------------------------------------------------------- placing things
    def put(self, p: Prop, x: int, y: Optional[int] = None, z: int = 0, face: str = "+z",
            requires: Optional[dict] = None, tag: str = "", hotspot: Optional[dict] = None,
            when: Optional[str] = None, lights: bool = True, layer: str = "") -> tuple:
        """Place a prop's footprint corner at (x, y, z) after turning it to face `face`. Returns its world box."""
        y = self.meta["ground"] if y is None else y
        k = FACE_K[face]
        sx, sy, sz = p.vol.shape
        if k % 2:
            fx, fz = sz, sx
        else:
            fx, fz = sx, sz
        if layer:
            # Emissive layers (windows lit at night) are drawn as their own mesh with a time-gated glow.
            requires = dict(requires or {}, _layer=layer)
        if requires:
            self.gated.append((requires, p.vol, (x, y, z), k, tag or p.tag))
        else:
            self.vol.blit(p.vol, x, y, z, rotate=k)
        if lights:
            for L in p.lights:
                lx, lz, _, _ = _rot_point(L["x"], L["z"], sx, sz, k)
                e = dict(L)
                e["x"], e["y"], e["z"] = x + lx, y + L["y"], z + lz
                if when:
                    e["when"] = when
                if requires:
                    e["requires"] = requires
                if tag and not e.get("tag"):
                    e["tag"] = tag
                self.meta["lights"].append(e)
        box = [x, y, z, x + fx, y + sy, z + fz]
        t = tag or p.tag
        if t:
            self.meta["tags"].setdefault(t, [])
            entry = {"box": box}
            if requires:
                entry["requires"] = requires
            self.meta["tags"][t].append(entry)
        if hotspot:
            hs = dict(hotspot)
            hs.setdefault("box", box)
            if requires:
                hs["requires"] = requires
            self.meta["hotspots"].append(hs)
        return tuple(box)

    def light(self, x, y, z, r, color, i=1.0, flicker=0.0, when="always", tag="", kind="point", requires=None) -> None:
        e = {"x": x, "y": y, "z": z, "r": r, "color": color, "i": i, "flicker": flicker, "when": when, "tag": tag, "kind": kind}
        if requires:
            e["requires"] = requires
        self.meta["lights"].append(e)

    def spot(self, name: str, x: float, z: float, angle: float = 45.0, pose: str = "stand", y: float = 0.0,
             requires: Optional[dict] = None) -> None:
        """A place for someone: [x, z, angle, pose, y, requires?] (y lifts them onto a stage or a step)."""
        e = [x, z, angle, pose, y]
        if requires:
            e.append(requires)
        self.meta["spots"].setdefault(name, []).append(e)

    def seat(self, x: float, z: float, angle: float, table: int = -1, requires: Optional[dict] = None, y: float = 0.0) -> None:
        s = {"x": x, "z": z, "angle": angle, "table": table, "y": y}
        if requires:
            s["requires"] = requires
        self.meta["seats"].append(s)

    def walk(self, name: str, pts: list) -> None:
        self.meta["walk"][name] = [list(p) for p in pts]

    def particles(self, kind: str, **kw) -> None:
        e = {"kind": kind}
        e.update(kw)
        self.meta["particles"].append(e)

    def camera(self, target, zoom: float) -> None:
        self.meta["camera"] = {"target": list(target), "zoom": zoom}

    # ---------------------------------------------------------------- shadow-only shells
    def shadow_box(self, x0, y0, z0, x1, y1, z1) -> None:
        """Invisible geometry that still casts shadows (roofs, front walls of interiors)."""
        r = self.vol._sl(x0, y0, z0, x1, y1, z1)
        if not r:
            return
        sl, _ = r
        empty = ~self.vol.solid[sl]
        self.vol.solid[sl] |= empty
        self.vol.flags[sl][empty] = FLAG_SHADOW_ONLY

    # ---------------------------------------------------------------- output
    def compile(self) -> dict:
        d = self.vol.as_dict()
        g = self.meta["ground"]
        out = {
            "static": voxmesh.mesh(d),
            "shadow": voxmesh.mesh(d, select="shadow"),
            "nav": nav.floor_grid(self.vol.solid, self.vol.flags, g),
            "gated": [],
        }
        for (req, v, (x, y, z), k, tag) in self.gated:
            s, c, e, f = v.solid, v.color, v.emit, v.flags
            for _ in range(k % 4):
                s, c, e, f = (np.rot90(a, 1, axes=(0, 2)) for a in (s, c, e, f))
            data = voxmesh.mesh({"solid": np.ascontiguousarray(s), "color": np.ascontiguousarray(c),
                                 "emit": np.ascontiguousarray(e), "flags": np.ascontiguousarray(f)}, origin=(x, y, z))
            fp = nav.footprint(np.ascontiguousarray(s), np.ascontiguousarray(f), (x, y, z), g, self.size)
            out["gated"].append({"requires": req, "mesh": data, "tag": tag, "nav": fp})
        out["meta"] = self.meta
        return out


# ====================================================================== registry + cache
BUILDERS: dict[str, Callable[[], SceneBuilder]] = {}


def scene(sid: str):
    def deco(fn):
        BUILDERS[sid] = fn
        return fn
    return deco


def _source_hash() -> str:
    here = os.path.dirname(__file__)
    h = hashlib.sha1()
    for name in sorted(os.listdir(here)):
        if name.endswith(".py") and name in ("vox.py", "voxmesh.py", "props.py", "scenedef.py", "kit.py", "nav.py") \
                or name.startswith("scenes_"):
            with open(os.path.join(here, name), "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:12]


def cache_dir() -> str:
    from ..render import assets
    d = os.path.join(assets.GEN, "vox")
    os.makedirs(d, exist_ok=True)
    return d


_LOADED: dict[str, dict] = {}


def load(sid: str) -> dict:
    """Compiled scene (meshes + meta), built on first use and cached on disk."""
    if sid in _LOADED:
        return _LOADED[sid]
    _register()
    ver = _source_hash()
    path = os.path.join(cache_dir(), f"{sid}.npz")
    data = None
    if os.path.exists(path):
        try:
            z = np.load(path, allow_pickle=False)
            meta = json.loads(str(z["meta"]))
            if meta.get("_ver") == ver:
                gated = []
                for i, g in enumerate(meta.pop("_gated")):
                    gated.append({"requires": g["requires"], "tag": g["tag"], "mesh": z[f"g{i}"], "nav": z[f"gn{i}"]})
                data = {"static": z["static"], "shadow": z["shadow"], "nav": z["nav"], "gated": gated, "meta": meta}
        except Exception:
            data = None
    if data is None:
        data = BUILDERS[sid]().compile()
        meta = dict(data["meta"])
        meta["_ver"] = ver
        meta["_gated"] = [{"requires": g["requires"], "tag": g["tag"]} for g in data["gated"]]
        arrays = {"static": data["static"], "shadow": data["shadow"], "nav": data["nav"], "meta": np.array(json.dumps(meta))}
        for i, g in enumerate(data["gated"]):
            arrays[f"g{i}"] = g["mesh"]
            arrays[f"gn{i}"] = g["nav"]
        try:
            np.savez_compressed(path, **arrays)
        except OSError:
            pass
        data["meta"] = {k: v for k, v in meta.items() if k != "_gated"}
    _LOADED[sid] = data
    return data


def _register() -> None:
    if BUILDERS:
        return
    from . import scenes_biz, scenes_home, scenes_town, scenes_world  # noqa: F401


def all_ids() -> list[str]:
    _register()
    return sorted(BUILDERS)
