"""Walking around furniture: a coarse floor grid baked from the voxels, A* and string-pulling."""
from __future__ import annotations

import heapq
import math
from typing import Optional

import numpy as np

from .voxmesh import FLAG_FOLIAGE, FLAG_SHADOW_ONLY

CELL = 2          # voxels per nav cell
CLEARANCE = 13    # how tall a gap must be to walk through (people are ~19, but ducking under awnings is fine)


def floor_grid(solid: np.ndarray, flags: np.ndarray, ground: int) -> np.ndarray:
    """True where a cell is blocked by something standing on the floor."""
    sx, sy, sz = solid.shape
    band = slice(ground, min(sy, ground + CLEARANCE))
    s = solid[:, band, :] & ((flags[:, band, :] & FLAG_SHADOW_ONLY) == 0)
    # Grass tufts and flowers underfoot don't block.
    low = (flags[:, band, :] & FLAG_FOLIAGE) > 0
    low[:, 3:, :] = False
    s &= ~low
    col = s.any(axis=1)
    gx, gz = (sx + CELL - 1) // CELL, (sz + CELL - 1) // CELL
    pad = np.zeros((gx * CELL, gz * CELL), dtype=bool)
    pad[:sx, :sz] = col
    return pad.reshape(gx, CELL, gz, CELL).any(axis=(1, 3))


def footprint(solid: np.ndarray, flags: np.ndarray, origin: tuple, ground: int, size: tuple) -> np.ndarray:
    """Blocked cells of a placed (gated) volume, on the scene's grid."""
    sx, sy, sz = size
    full = np.zeros((sx, sy, sz), dtype=bool)
    ox, oy, oz = origin
    vx, vy, vz = solid.shape
    x0, y0, z0 = max(0, ox), max(0, oy), max(0, oz)
    x1, y1, z1 = min(sx, ox + vx), min(sy, oy + vy), min(sz, oz + vz)
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        return floor_grid(full, np.zeros_like(full, dtype=np.uint8), ground)
    full[x0:x1, y0:y1, z0:z1] = solid[x0 - ox:x1 - ox, y0 - oy:y1 - oy, z0 - oz:z1 - oz]
    fl = np.zeros((sx, sy, sz), dtype=np.uint8)
    fl[x0:x1, y0:y1, z0:z1] = flags[x0 - ox:x1 - ox, y0 - oy:y1 - oy, z0 - oz:z1 - oz]
    return floor_grid(full, fl, ground)


def _cell(p: tuple, grid: np.ndarray) -> tuple[int, int]:
    gx, gz = grid.shape
    return min(gx - 1, max(0, int(p[0] // CELL))), min(gz - 1, max(0, int(p[1] // CELL)))


def _nearest_free(grid: np.ndarray, c: tuple[int, int], r: int = 6) -> Optional[tuple[int, int]]:
    if not grid[c]:
        return c
    gx, gz = grid.shape
    best, bd = None, 1e9
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            x, z = c[0] + dx, c[1] + dz
            if 0 <= x < gx and 0 <= z < gz and not grid[x, z]:
                d = dx * dx + dz * dz
                if d < bd:
                    best, bd = (x, z), d
    return best


def _los(grid: np.ndarray, a: tuple[int, int], b: tuple[int, int]) -> bool:
    """Is the straight line between two cells clear (supercover, so no corner-cutting)?"""
    x0, z0 = a
    x1, z1 = b
    n = max(abs(x1 - x0), abs(z1 - z0)) * 3 + 1
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t
        z = z0 + (z1 - z0) * t
        for cx in (int(math.floor(x + 0.2)), int(math.floor(x + 0.8))):
            for cz in (int(math.floor(z + 0.2)), int(math.floor(z + 0.8))):
                if grid[cx, cz]:
                    return False
    return True


def find_path(grid: np.ndarray, start: tuple, goal: tuple) -> list[tuple[float, float]]:
    """World-space waypoints from start to goal avoiding blocked cells (straight line if no route)."""
    if grid is None:
        return [goal]
    sc = _nearest_free(grid, _cell(start, grid))
    gc0 = _cell(goal, grid)
    gc = _nearest_free(grid, gc0)
    if sc is None or gc is None:
        return [goal]
    if sc == gc or _los(grid, sc, gc):
        return [goal]
    gx, gz = grid.shape
    openh = [(0.0, sc)]
    came = {sc: None}
    cost = {sc: 0.0}
    found = False
    steps = 0
    while openh and steps < 6000:
        steps += 1
        _, cur = heapq.heappop(openh)
        if cur == gc:
            found = True
            break
        cx, cz = cur
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nx, nz = cx + dx, cz + dz
            if not (0 <= nx < gx and 0 <= nz < gz) or grid[nx, nz]:
                continue
            if dx and dz and (grid[cx + dx, cz] or grid[cx, cz + dz]):
                continue
            nc = cost[cur] + (1.4142 if dx and dz else 1.0)
            if nc < cost.get((nx, nz), 1e18):
                cost[(nx, nz)] = nc
                came[(nx, nz)] = cur
                h = math.hypot(gc[0] - nx, gc[1] - nz)
                heapq.heappush(openh, (nc + h, (nx, nz)))
    if not found:
        return [goal]
    cells = []
    c = gc
    while c is not None:
        cells.append(c)
        c = came[c]
    cells.reverse()
    # String-pull: keep only the corners we can't see past.
    pts = [cells[0]]
    i = 0
    while i < len(cells) - 1:
        j = len(cells) - 1
        while j > i + 1 and not _los(grid, cells[i], cells[j]):
            j -= 1
        pts.append(cells[j])
        i = j
    out = [((x + 0.5) * CELL, (z + 0.5) * CELL) for (x, z) in pts[1:-1]]
    out.append(tuple(goal))
    return out
