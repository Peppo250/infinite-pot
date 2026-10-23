"""Voxel meshing: visible faces only, with baked per-vertex ambient occlusion.

A volume is a dict of numpy arrays indexed [x, y, z] (y is up):
    solid  bool        occupied
    color  uint8 x3    per-voxel albedo (sRGB) - every voxel is a texel
    emit   uint8       0..255 self-illumination (flames, lit windows, the pot)
    flags  uint8       bit 1: shadow-only caster, bit 2: water, bit 4: foliage (gentle sway)

Output vertex layout (float32 x 11): pos.xyz, normal.xyz, color.rgb (linear), ao, emit
The emit float also carries the material bits: emit + (flags & (WATER | FOLIAGE)), so
the shader recovers them with floor(); emit itself stays in 0..1.
"""
from __future__ import annotations

import numpy as np

FLAG_SHADOW_ONLY = 1
FLAG_WATER = 2
FLAG_FOLIAGE = 4

# For each face direction: normal, and the two in-plane axes (u, v) such that
# corners are generated counter-clockwise when seen from outside.
DIRS = [
    ((1, 0, 0), 0, 1, 2),   # +x face: plane axes y,z
    ((-1, 0, 0), 0, 1, 2),
    ((0, 1, 0), 1, 2, 0),   # +y: axes z,x
    ((0, -1, 0), 1, 2, 0),
    ((0, 0, 1), 2, 0, 1),   # +z: axes x,y
    ((0, 0, -1), 2, 0, 1),
]

AO_CURVE = np.array([1.0, 0.72, 0.52, 0.36], dtype=np.float32)


def empty(sx: int, sy: int, sz: int) -> dict:
    return {
        "solid": np.zeros((sx, sy, sz), dtype=bool),
        "color": np.zeros((sx, sy, sz, 3), dtype=np.uint8),
        "emit": np.zeros((sx, sy, sz), dtype=np.uint8),
        "flags": np.zeros((sx, sy, sz), dtype=np.uint8),
    }


def _srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = c.astype(np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def mesh(vol: dict, origin=(0.0, 0.0, 0.0), scale: float = 1.0, occluders: dict | None = None,
         select: str = "visible", floor_ao: bool = False) -> np.ndarray:
    """Return a (N, 11) float32 triangle list.

    select: "visible" meshes voxels without the shadow-only flag; "shadow" meshes only shadow-only voxels.
    occluders: optional extra solid mask (same shape) considered for culling/AO (e.g. the shadow-only roof).
    floor_ao: treat the layer below y=0 as solid floor (contact darkening for loose furniture).
    """
    solid = vol["solid"]
    flags = vol["flags"]
    shadow_only = (flags & FLAG_SHADOW_ONLY) > 0
    if select == "visible":
        draw = solid & ~shadow_only
    else:
        draw = solid & shadow_only
    # Occupancy used for culling and AO: everything visible (shadow-only geometry is
    # invisible to the camera, so it must not hide or darken visible faces).
    occ = solid & ~shadow_only if select == "visible" else solid
    sx, sy, sz = solid.shape
    pad = np.zeros((sx + 2, sy + 2, sz + 2), dtype=bool)
    pad[1:-1, 1:-1, 1:-1] = occ
    if floor_ao:
        pad[:, 0, :] = True
    out = []
    lin = _srgb_to_linear(vol["color"])
    emit = vol["emit"].astype(np.float32) / 255.0
    for (n, axis, ua, va) in DIRS:
        n = np.array(n)
        # Neighbour in the normal direction must be empty.
        nb = pad[1 + n[0]:sx + 1 + n[0], 1 + n[1]:sy + 1 + n[1], 1 + n[2]:sz + 1 + n[2]]
        face = draw & ~nb
        idx = np.argwhere(face)
        if len(idx) == 0:
            continue
        # Corner offsets in the plane, and AO sampling in the layer just outside the face.
        u = np.zeros(3, dtype=int)
        v = np.zeros(3, dtype=int)
        u[ua] = 1
        v[va] = 1
        outside = idx + n + 1  # padded coords of the empty cell in front of the face
        corners = []
        aos = []
        for (cu, cv) in ((0, 0), (1, 0), (1, 1), (0, 1)):
            du = (cu * 2 - 1) * u
            dv = (cv * 2 - 1) * v
            s1 = pad[tuple((outside + du).T)]
            s2 = pad[tuple((outside + dv).T)]
            c = pad[tuple((outside + du + dv).T)]
            level = np.where(s1 & s2, 3, s1.astype(int) + s2.astype(int) + c.astype(int))
            aos.append(AO_CURVE[level])
            # Corner position: the face lies on the +n side of the voxel if n positive.
            base = idx.astype(np.float32) + np.maximum(n, 0)
            pos = base + cu * u + cv * v
            corners.append(pos)
        corners = np.stack(corners, 1)            # (F, 4, 3)
        aos = np.stack(aos, 1)                     # (F, 4)
        # Winding: ensure triangles face outward.
        flip = (n.sum() < 0) ^ (axis == 1)
        order = [0, 1, 2, 0, 2, 3] if not flip else [0, 2, 1, 0, 3, 2]
        # Flip the diagonal when AO is anisotropic, to avoid the classic AO seam.
        swap = (aos[:, 0] + aos[:, 2]) < (aos[:, 1] + aos[:, 3])
        order_b = [1, 2, 3, 1, 3, 0] if not flip else [1, 3, 2, 1, 0, 3]
        tri_idx = np.where(swap[:, None], np.array(order_b)[None, :], np.array(order)[None, :])  # (F, 6)
        f = len(idx)
        verts = np.take_along_axis(corners, tri_idx[..., None].repeat(3, 2), 1)  # (F, 6, 3)
        ao_v = np.take_along_axis(aos, tri_idx, 1)                               # (F, 6)
        col = lin[tuple(idx.T)]                                                  # (F, 3)
        em = emit[tuple(idx.T)] + (flags[tuple(idx.T)] & (FLAG_WATER | FLAG_FOLIAGE)).astype(np.float32)
        # Slight per-face brightness by orientation of the voxel grain keeps flat colours lively.
        data = np.zeros((f, 6, 11), dtype=np.float32)
        data[..., 0:3] = verts * scale + np.array(origin, dtype=np.float32)
        data[..., 3:6] = n.astype(np.float32)
        data[..., 6:9] = col[:, None, :]
        data[..., 9] = ao_v
        data[..., 10] = em[:, None]
        out.append(data.reshape(-1, 11))
    if not out:
        return np.zeros((0, 11), dtype=np.float32)
    return np.concatenate(out, 0)
