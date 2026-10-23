"""Where the movable furniture stands: quarter-turn transforms and placement checks.

A movable is authored as a little volume of size (sx, sy, sz) whose corner sits
at `origin`. A placement is [x, z, r]: the corner of its footprint on the floor
and r quarter turns (same sense as the builder's np.rot90 / _rot_point).
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np

from . import nav
from .scenedef import _rot_point


def footprint_size(info: dict, r: int) -> tuple[int, int]:
    sx, _, sz = info["size"]
    return (sz, sx) if r % 2 else (sx, sz)


def default_pos(info: dict) -> list:
    x0, _, z0 = info["origin"]
    return [int(x0), int(z0), 0]


def model(info: dict, pos: list) -> np.ndarray:
    """4x4 matrix taking the movable's local voxels to the floor at pos."""
    sx, _, sz = info["size"]
    px, pz, r = pos[0], pos[1], int(pos[2]) % 4
    y0 = info["origin"][1]
    m = np.identity(4)
    if r == 1:      # x' = sz - z, z' = x
        m[0, 0], m[0, 2], m[0, 3] = 0, -1, sz
        m[2, 0], m[2, 2], m[2, 3] = 1, 0, 0
    elif r == 2:    # x' = sx - x, z' = sz - z
        m[0, 0], m[0, 3] = -1, sx
        m[2, 2], m[2, 3] = -1, sz
    elif r == 3:    # x' = z, z' = sx - x
        m[0, 0], m[0, 2], m[0, 3] = 0, 1, 0
        m[2, 0], m[2, 2], m[2, 3] = -1, 0, sx
    t = np.identity(4)
    t[0, 3], t[1, 3], t[2, 3] = px, y0, pz
    return t @ m


def point(info: dict, pos: list, lx: float, lz: float) -> tuple[float, float]:
    sx, _, sz = info["size"]
    rx, rz, _, _ = _rot_point(lx, lz, sx, sz, int(pos[2]) % 4)
    return pos[0] + rx, pos[1] + rz


def box(info: dict, pos: list, b: list) -> list:
    x0, y0, z0, x1, y1, z1 = b
    ax, az = point(info, pos, x0, z0)
    bx, bz = point(info, pos, x1, z1)
    oy = info["origin"][1]
    return [min(ax, bx), y0 + oy, min(az, bz), max(ax, bx), y1 + oy, max(az, bz)]


def rot_mask(mask: np.ndarray, r: int) -> np.ndarray:
    for _ in range(r % 4):
        mask = np.flip(mask.T, 0)
    return mask


def placed(info: dict, pos: list) -> dict:
    """World-space seats, spots, lights, hotspots and tags of a movable at pos."""
    r = int(pos[2]) % 4
    oy = info["origin"][1]
    seats = []
    for s in info["seats"]:
        x, z = point(info, pos, s["x"], s["z"])
        seats.append(dict(s, x=x, z=z, angle=(s["angle"] - 90 * r) % 360))
    spots = {}
    for name, lst in info["spots"].items():
        for e in lst:
            x, z = point(info, pos, e[0], e[1])
            spots.setdefault(name, []).append([x, z, (e[2] - 90 * r) % 360] + list(e[3:5]))
    lights = []
    for L in info["lights"]:
        x, z = point(info, pos, L["x"], L["z"])
        lights.append(dict(L, x=x, y=L["y"] + oy, z=z))
    hotspots = [dict(h, box=box(info, pos, h["box"])) for h in info["hotspots"]]
    tags = {t: [{"box": box(info, pos, e["box"])} for e in lst] for t, lst in info["tags"].items()}
    fx, fz = footprint_size(info, r)
    sy = info["size"][1]
    return {"seats": seats, "spots": spots, "lights": lights, "hotspots": hotspots, "tags": tags,
            "box": [pos[0], oy, pos[1], pos[0] + fx, oy + sy, pos[1] + fz]}


def stamp(grid_vox: np.ndarray, mask: np.ndarray, pos: list) -> None:
    """OR a rotated footprint mask into a voxel-resolution floor mask."""
    m = rot_mask(mask, int(pos[2]))
    x, z = int(pos[0]), int(pos[1])
    sx, sz = grid_vox.shape
    x0, z0 = max(0, x), max(0, z)
    x1, z1 = min(sx, x + m.shape[0]), min(sz, z + m.shape[1])
    if x1 > x0 and z1 > z0:
        grid_vox[x0:x1, z0:z1] |= m[x0 - x:x1 - x, z0 - z:z1 - z]


def to_cells(grid_vox: np.ndarray) -> np.ndarray:
    sx, sz = grid_vox.shape
    c = nav.CELL
    gx, gz = (sx + c - 1) // c, (sz + c - 1) // c
    pad = np.zeros((gx * c, gz * c), dtype=bool)
    pad[:sx, :sz] = grid_vox
    return pad.reshape(gx, c, gz, c).any(axis=(1, 3))


def fits(info: dict, mask: np.ndarray, pos: list, size: tuple, static_cells: np.ndarray,
         others_vox: np.ndarray, keep_clear: list) -> bool:
    """Can the movable stand at pos? Inside the floor, off the walls and fixtures, off other furniture,
    and clear of the places people need (the door, the queue, the cook's spot)."""
    sx_w, _, sz_w = size
    fx, fz = footprint_size(info, int(pos[2]))
    x, z = int(pos[0]), int(pos[1])
    if x < 1 or z < 1 or x + fx > sx_w - 1 or z + fz > sz_w - 1:
        return False
    if info.get("flat"):
        return True
    vox = np.zeros((sx_w, sz_w), dtype=bool)
    stamp(vox, mask, pos)
    if (vox & others_vox).any():
        return False
    if (to_cells(vox) & static_cells).any():
        return False
    for (px, pz) in keep_clear:
        ix, iz = int(px), int(pz)
        for dx in (-2, 0, 2):
            for dz in (-2, 0, 2):
                a, b = ix + dx, iz + dz
                if 0 <= a < sx_w and 0 <= b < sz_w and vox[a, b]:
                    return False
    return True


def find_spot(info: dict, mask: np.ndarray, size: tuple, static_cells: np.ndarray, others_vox: np.ndarray,
              keep_clear: list, near: tuple, rng_seed: int = 0) -> Optional[list]:
    """A good free placement for a new piece: on open floor, near a wall, a step away from other furniture."""
    sx, _, sz = size
    c = nav.CELL
    blocked = np.repeat(np.repeat(static_cells, c, 0), c, 1)[:sx, :sz].copy()
    near_furn = others_vox.copy()
    for _ in range(2):
        grown = near_furn.copy()
        grown[1:, :] |= near_furn[:-1, :]
        grown[:-1, :] |= near_furn[1:, :]
        grown[:, 1:] |= near_furn[:, :-1]
        grown[:, :-1] |= near_furn[:, 1:]
        near_furn = grown
    blocked |= near_furn
    for (px, pz) in keep_clear:
        ix, iz = int(px), int(pz)
        blocked[max(0, ix - 4):ix + 5, max(0, iz - 4):iz + 5] = True
    best, best_score = None, 1e18
    for r in (0, 1):
        m = rot_mask(mask, r)
        if not m.any():
            m = np.ones_like(m)
        fx, fz = m.shape
        for x in range(2, sx - fx - 1, 2):
            for z in range(2, sz - fz - 1, 2):
                if (blocked[x:x + fx, z:z + fz] & m).any():
                    continue
                wall = min(x, z)
                score = wall + 0.12 * math.hypot(x + fx / 2 - near[0], z + fz / 2 - near[1]) + ((x * 31 + z * 17 + rng_seed) % 5) * 0.2
                if score < best_score:
                    best, best_score = [x, z, r], score
    return best
