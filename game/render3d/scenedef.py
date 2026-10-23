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
    movables  furniture the player can pick up and rearrange: each is its own small
              mesh whose seats, spots and lights travel with it (see movable())
    camera    {target:[x y z], zoom}
    ground    floor height actors stand on

Coordinates: x east, z south, y up; the camera looks from +x+z toward the
origin, so the walls at x=0 and z=0 are the far walls.
"""
from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from typing import Callable, Optional

import numpy as np

from . import nav, surround, voxmesh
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
        self.movables: list[dict] = []
        self._rec: Optional[dict] = None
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
        if self._rec is not None:
            # Inside a movable group: remember it; the group becomes one piece of furniture.
            box = (x, y, z, x + fx, y + sy, z + fz)
            self._rec["puts"].append((p, x, y, z, k, tag or p.tag, hotspot, when, lights, box))
            return box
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
        if self._rec is not None:
            self._rec["lights"].append(e)
            return
        if requires:
            e["requires"] = requires
        self.meta["lights"].append(e)

    def spot(self, name: str, x: float, z: float, angle: float = 45.0, pose: str = "stand", y: float = 0.0,
             requires: Optional[dict] = None) -> None:
        """A place for someone: [x, z, angle, pose, y, requires?] (y lifts them onto a stage or a step)."""
        e = [x, z, angle, pose, y]
        if self._rec is not None:
            self._rec["spots"].setdefault(name, []).append(e)
            return
        if requires:
            e.append(requires)
        self.meta["spots"].setdefault(name, []).append(e)

    def seat(self, x: float, z: float, angle: float, table: int = -1, requires: Optional[dict] = None, y: float = 0.0) -> None:
        s = {"x": x, "z": z, "angle": angle, "table": table, "y": y}
        if self._rec is not None:
            self._rec["seats"].append(s)
            return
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

    # ---------------------------------------------------------------- movable furniture
    @contextmanager
    def movable(self, key: str, label: str, requires: Optional[dict] = None, kind: str = ""):
        """Everything put/seat/spot/light inside the block becomes one piece of furniture the player can move.

        `key` names its place in the saved layout; two movables may share a key when only one of them
        can be visible at a time (a bed and the mattress it replaces)."""
        rec = {"key": key, "label": label, "requires": requires, "kind": kind,
               "puts": [], "seats": [], "spots": {}, "lights": []}
        self._rec = rec
        try:
            yield rec
        finally:
            self._rec = None
            if rec["puts"]:
                self.movables.append(rec)

    def _finish_movable(self, rec: dict, idx: int) -> dict:
        boxes = [p[-1] for p in rec["puts"]]
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        z0 = min(b[2] for b in boxes)
        x1 = max(b[3] for b in boxes)
        y1 = max(b[4] for b in boxes)
        z1 = max(b[5] for b in boxes)
        v = Vol(x1 - x0, y1 - y0, z1 - z0, seed=idx)
        lights, hotspots, tags = [], [], {}
        for (p, x, y, z, k, tag, hotspot, when, use_lights, box) in rec["puts"]:
            v.blit(p.vol, x - x0, y - y0, z - z0, rotate=k)
            sx, sy, sz = p.vol.shape
            if use_lights:
                for L in p.lights:
                    lx, lz, _, _ = _rot_point(L["x"], L["z"], sx, sz, k)
                    e = dict(L)
                    e["x"], e["y"], e["z"] = x + lx - x0, y + L["y"] - y0, z + lz - z0
                    if when:
                        e["when"] = when
                    lights.append(e)
            lb = [box[0] - x0, box[1] - y0, box[2] - z0, box[3] - x0, box[4] - y0, box[5] - z0]
            if tag:
                tags.setdefault(tag, []).append({"box": lb})
            if hotspot:
                hs = dict(hotspot)
                hs["box"] = lb
                hotspots.append(hs)
        for L in rec["lights"]:
            e = dict(L)
            e["x"], e["y"], e["z"] = L["x"] - x0, L["y"] - y0, L["z"] - z0
            lights.append(e)
        seats = [dict(s, x=s["x"] - x0, z=s["z"] - z0) for s in rec["seats"]]
        spots = {n: [[e[0] - x0, e[1] - z0] + list(e[2:]) for e in lst] for n, lst in rec["spots"].items()}
        g = self.meta["ground"]
        # Columns that block walking: anything in the body band (rugs and low clutter don't).
        lo = max(0, g - y0 + 2)
        hi = max(lo + 1, g - y0 + nav.CLEARANCE)
        band = v.solid[:, lo:hi, :] & ((v.flags[:, lo:hi, :] & FLAG_SHADOW_ONLY) == 0)
        mask = band.any(axis=1)
        flat = rec["kind"] == "flat" or (y1 - y0) <= 2
        # Bake contact AO against the floor it stands on.
        mesh = voxmesh.mesh(v.as_dict(), floor_ao=(y0 <= g))
        info = {"key": rec["key"], "label": rec["label"], "requires": rec["requires"], "flat": bool(flat),
                "origin": [x0, y0, z0], "size": [x1 - x0, y1 - y0, z1 - z0], "seats": seats, "spots": spots,
                "lights": lights, "hotspots": hotspots, "tags": tags}
        return {"info": info, "mesh": mesh, "mask": mask}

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
        out["movables"] = [self._finish_movable(r, i) for i, r in enumerate(self.movables)]
        out["ring"], out["ring_glow"] = surround.build(self.vol, self.meta)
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
    from ..render import assets
    if assets.FROZEN:
        # No sources in a packaged build: use the version stamped when the dioramas were baked.
        try:
            with open(os.path.join(assets.GEN, "vox2", "VERSION"), encoding="utf-8") as fh:
                return fh.read().strip()
        except OSError:
            return "frozen"
    here = os.path.dirname(__file__)
    h = hashlib.sha1()
    for name in sorted(os.listdir(here)):
        if name.endswith(".py") and name in ("vox.py", "voxmesh.py", "props.py", "scenedef.py", "kit.py", "nav.py",
                                             "surround.py") or name.startswith("scenes_"):
            with open(os.path.join(here, name), "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:12]


def cache_dir() -> str:
    """Where baked dioramas are written. A packaged build may sit in a read-only folder, so it writes to
    the user's local app data; the dioramas baked into the package are read from bundled_dir()."""
    from ..render import assets
    if assets.FROZEN:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "InfinitePot", "cache", "vox2")
    else:
        d = os.path.join(assets.GEN, "vox2")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return d


def bundled_dir() -> str:
    from ..render import assets
    return os.path.join(assets.GEN, "vox2")


def stamp_version() -> None:
    """Record the source hash next to the baked meshes (read by packaged builds)."""
    with open(os.path.join(bundled_dir(), "VERSION"), "w", encoding="utf-8") as fh:
        fh.write(_source_hash())


_LOADED: dict[str, dict] = {}


def load(sid: str) -> dict:
    """Compiled scene (meshes + meta), built on first use and cached on disk."""
    if sid in _LOADED:
        return _LOADED[sid]
    _register()
    ver = _source_hash()
    path = os.path.join(cache_dir(), f"{sid}.npz")
    bundled = os.path.join(bundled_dir(), f"{sid}.npz")
    if not os.path.exists(path) and os.path.exists(bundled):
        path_read = bundled
    else:
        path_read = path
    data = None
    if os.path.exists(path_read):
        try:
            z = np.load(path_read, allow_pickle=False)
            meta = json.loads(str(z["meta"]))
            if meta.get("_ver") == ver:
                gated = []
                for i, g in enumerate(meta.pop("_gated")):
                    gated.append({"requires": g["requires"], "tag": g["tag"], "mesh": z[f"g{i}"], "nav": z[f"gn{i}"]})
                movs = [{"info": m, "mesh": z[f"m{i}"], "mask": z[f"mm{i}"]} for i, m in enumerate(meta.pop("_movables"))]
                data = {"static": z["static"], "shadow": z["shadow"], "nav": z["nav"], "gated": gated, "movables": movs,
                        "ring": z["ring"], "ring_glow": z["ring_glow"], "meta": meta}
        except Exception:
            data = None
    if data is None:
        data = BUILDERS[sid]().compile()
        meta = dict(data["meta"])
        meta["_ver"] = ver
        meta["_gated"] = [{"requires": g["requires"], "tag": g["tag"]} for g in data["gated"]]
        meta["_movables"] = [m["info"] for m in data["movables"]]
        arrays = {"static": data["static"], "shadow": data["shadow"], "nav": data["nav"], "ring": data["ring"],
                  "ring_glow": data["ring_glow"], "meta": np.array(json.dumps(meta))}
        for i, g in enumerate(data["gated"]):
            arrays[f"g{i}"] = g["mesh"]
            arrays[f"gn{i}"] = g["nav"]
        for i, m in enumerate(data["movables"]):
            arrays[f"m{i}"] = m["mesh"]
            arrays[f"mm{i}"] = m["mask"]
        try:
            np.savez_compressed(path, **arrays)
        except OSError:
            pass
        data["meta"] = {k: v for k, v in meta.items() if k not in ("_gated", "_movables")}
    _LOADED[sid] = data
    return data


def _register() -> None:
    if BUILDERS:
        return
    from . import scenes_biz, scenes_home, scenes_town, scenes_world  # noqa: F401


def all_ids() -> list[str]:
    _register()
    return sorted(BUILDERS)
