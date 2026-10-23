"""Render a voxel diorama to PNG without the game UI (offscreen GL).

    python tools/voxshot.py tavern 20.5 out.png [weather] [chars...]
"""
from __future__ import annotations

import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import moderngl  # noqa: E402
from PIL import Image  # noqa: E402

from game.render.timeofday import compute  # noqa: E402
from game.render3d import layout, lighting, scenedef  # noqa: E402
from game.render3d.engine import DrawItem, IsoCamera, VoxelRenderer  # noqa: E402
from game.render3d.rig import RigCache, draw_items, pose  # noqa: E402


def main() -> None:
    sid, hour, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    weather = sys.argv[4] if len(sys.argv) > 4 else "Clear"
    chars = sys.argv[5:] if len(sys.argv) > 5 else ["player_0", "clara", "garrick", "folk_1", "folk_2", "folk_3", "folk_4", "barnaby"]
    W, H = 1600, 900
    ctx = moderngl.create_standalone_context(require=330)
    r = VoxelRenderer(ctx)
    t0 = time.time()
    sc = scenedef.load(sid)
    print("load", round(time.time() - t0, 2), "s  verts", len(sc["static"]))
    meta = sc["meta"]
    env = compute(hour * 60, 10, weather, meta["ambient"].get("interior", False))
    items = [DrawItem(r.upload(sc["static"])), DrawItem(r.upload(sc["shadow"]), visible=False)]
    if len(sc.get("ring", [])):
        items.append(DrawItem(r.upload(sc["ring"]), shadow=False))
    if len(sc.get("ring_glow", [])):
        items.append(DrawItem(r.upload(sc["ring_glow"]), shadow=False, emit_scale=lighting.gate("night", env)))
    for m in sc.get("movables", []):
        if not m["info"].get("requires") or os.environ.get("VOX_ALL"):
            items.append(DrawItem(r.upload(m["mesh"]), model=layout.model(m["info"], layout.default_pos(m["info"]))))
    env = compute(hour * 60, 10, weather, meta["ambient"].get("interior", False))
    for gg in sc["gated"]:
        req = gg["requires"]
        lay = req.get("_layer")
        it = DrawItem(r.upload(gg["mesh"]))
        if lay == "night":
            it.emit_scale = lighting.gate("night", env)
        if any(k in req for k in ("mess", "project", "not_project", "furniture", "not_furniture", "upgrade"))                 and not os.environ.get("VOX_ALL") and "not_project" not in req and "mess" not in req:
            continue
        items.append(it)
    cache = RigCache(r)
    spots = []
    for name, lst in meta["spots"].items():
        for s in lst:
            spots.append(s)
    g = meta["ground"]
    for key, s in zip(chars, spots):
        x, z, ang, pose_ = s[:4]
        body, _ = cache.get(key, "happy")
        sit = pose_ == "sit"
        if sit:
            x -= math.sin(math.radians(ang)) * 1.0
            z -= math.cos(math.radians(ang)) * 1.0
        mats = pose(body, pos=(x, g, z), facing=math.radians(ang), sit=sit, bob=1.0)
        items += draw_items(cache, key, "happy", mats)
    cam = IsoCamera(target=tuple(meta["camera"]["target"]), zoom=meta["camera"]["zoom"])
    lt = lighting.build(env, meta, 10, 3.0, cam, W / H, lambda q: True, 1.0, weather)
    lt.grain = 0.0
    tex = ctx.texture((W, H), 4)
    fbo = ctx.framebuffer(color_attachments=[tex])
    bounds = ((0, 0, 0), tuple(meta["size"]))
    r.render(fbo, (0, 0, W, H), cam, items, lt, bounds, 3.0)
    img = Image.frombytes("RGBA", (W, H), fbo.read(components=4)).transpose(Image.FLIP_TOP_BOTTOM)
    img.save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
