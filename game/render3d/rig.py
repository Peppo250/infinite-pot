"""Posing voxel people: part meshes on the GPU + per-frame model matrices."""
from __future__ import annotations

import math
from typing import Optional

import numpy as np

from . import voxmesh
from .character import Body, body_for
from .engine import DrawItem, Mesh, rot_x, rot_y, translate

# Characters are modelled at 1 voxel = 1 unit, but read better a touch smaller in the rooms.
CHAR_SCALE = 0.9


def _scale(s: float) -> np.ndarray:
    m = np.identity(4)
    m[0, 0] = m[1, 1] = m[2, 2] = s
    return m


def _rot_z(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


class RigCache:
    """Uploads each character's part meshes once (per expression for the head)."""

    def __init__(self, renderer) -> None:
        self.r = renderer
        self.parts: dict[tuple, dict[str, Optional[Mesh]]] = {}
        self.bodies: dict[tuple, Body] = {}

    def get(self, key: str, expr: str = "neutral") -> tuple[Body, dict]:
        k = (key, expr)
        if k not in self.parts:
            body = body_for(key, expr)
            meshes = {}
            for name, part in body.parts.items():
                if name != "head" and (key, "neutral") in self.parts and expr != "neutral":
                    meshes[name] = self.parts[(key, "neutral")][name]
                    continue
                data = voxmesh.mesh(part.vol.as_dict())
                meshes[name] = self.r.upload(data)
            self.parts[k] = meshes
            self.bodies[k] = body
        return self.bodies[k], self.parts[k]

    def release(self) -> None:
        seen = set()
        for meshes in self.parts.values():
            for m in meshes.values():
                if m and id(m) not in seen:
                    seen.add(id(m))
                    m.release()
        self.parts.clear()
        self.bodies.clear()


def pose(body: Body, *, pos, facing: float, walk: float = 0.0, moving: bool = False, sit: bool = False,
         eat: float = 0.0, bob: float = 0.0, wave: float = 0.0, lean: float = 0.0, cook: float = 0.0) -> dict[str, np.ndarray]:
    """Return part -> model matrix.

    pos: world position of the feet (x, y, z); facing: radians about y (0 faces +z / toward camera-left).
    walk: phase in radians; sit: seated on something ~5 high; eat: 0..1 arm-to-mouth;
    wave: 0..1 raises the right arm; cook: stirring motion phase strength.
    """
    s = CHAR_SCALE * (0.92 if body.child else 1.0)
    root = translate(*pos) @ rot_y(facing) @ _scale(s)
    sw = math.sin(walk) * (0.6 if moving else 0.0)
    breathe = math.sin(bob) * 0.18
    out = {}
    hip_drop = 0.0
    if sit:
        hip_drop = -body.leg_len + 5.6
    body_up = translate(0, hip_drop + (abs(math.cos(walk)) * 0.5 if moving else 0.0), 0)
    torso_m = None
    for name, part in body.parts.items():
        piv = translate(*part.pivot)
        off = translate(*part.offset)
        if name in ("leg_l", "leg_r"):
            sign = 1 if name == "leg_l" else -1
            if sit:
                rot = rot_x(-math.pi / 2 * 0.95)
                m = root @ translate(0, hip_drop, 0) @ piv @ rot @ off
            else:
                m = root @ body_up @ piv @ rot_x(sw * sign) @ off
        elif name == "torso" or name == "skirt":
            m = root @ body_up @ translate(0, breathe * 0.4, 0) @ piv @ rot_x(lean) @ off
            if name == "torso":
                torso_m = root @ body_up @ translate(0, breathe * 0.4, 0) @ piv @ rot_x(lean)
            if name == "skirt" and sit:
                m = root @ body_up @ piv @ rot_x(-0.9) @ off
        elif name in ("arm_l", "arm_r"):
            sign = -1 if name == "arm_l" else 1
            a = -sw * sign * 0.9
            side = 0.0
            if name == "arm_r" and eat > 0:
                a = -2.2 * eat
                side = -0.25 * eat
            if name == "arm_r" and wave > 0:
                a = -2.8 * wave
                side = 0.3 * wave * (1 + 0.3 * math.sin(bob * 6))
            if cook > 0:
                a = -1.1 + math.sin(bob * 3 + (0 if sign > 0 else 1.6)) * 0.25 * cook
            if sit and eat <= 0 and wave <= 0:
                a = -0.6
            m = root @ body_up @ translate(0, breathe * 0.4, 0) @ piv @ rot_x(lean * 0.5) @ rot_x(a) @ _rot_z(side * sign) @ off
        elif name == "head":
            nod = math.sin(bob * 0.7) * 0.04 + (0.15 * eat)
            m = root @ body_up @ translate(0, breathe * 0.5, 0) @ piv @ rot_x(lean) @ rot_x(nod) @ off
        else:
            m = root @ body_up @ piv @ off
        out[name] = m
    return out


def draw_items(cache: RigCache, key: str, expr: str, mats: dict, tint: float = 0.0, tint_col=(1, 0.9, 0.6)) -> list[DrawItem]:
    _, meshes = cache.get(key, expr)
    items = []
    for name, m in mats.items():
        mesh = meshes.get(name)
        if mesh:
            items.append(DrawItem(mesh, m, tint=tint, tint_col=tint_col))
    return items


def head_height(body: Body) -> float:
    return body.height * CHAR_SCALE * (0.92 if body.child else 1.0)
