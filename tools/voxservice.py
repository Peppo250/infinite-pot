"""Render the business at each tier mid-service (customers queueing, seated, staff at work).

    python tools/voxservice.py outdir [hour]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import moderngl  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

TIERS = {
    0: ("street", {"lanterns", "chalkboard", "flower_box"}, "cot"),
    1: ("street", {"lanterns", "chalkboard", "flower_box", "stools", "tea_urn"}, "cot"),
    2: ("stall", {"lanterns", "chalkboard", "flower_box", "tea_urn", "canopy", "wash_rack"}, "room"),
    3: ("shop", {"lanterns", "chalkboard", "flower_box", "tea_urn", "booths", "dessert_case", "glow_sign", "pass_window",
                 "dishwasher"}, "room"),
    4: ("restaurant", {"tea_urn", "booths", "dessert_case", "glow_sign", "pass_window", "stage", "cellar", "appetizers"},
        "cottage"),
}


def main() -> None:
    out = sys.argv[1]
    hour = float(sys.argv[2]) if len(sys.argv) > 2 else 12.5
    os.makedirs(out, exist_ok=True)
    QApplication.instance() or QApplication([])
    from game.render3d.engine import VoxelRenderer
    from game.render3d.stage import Stage
    ctx = moderngl.create_standalone_context(require=330)
    r = VoxelRenderer(ctx)
    W, H = 1600, 900
    tex = ctx.texture((W, H), 4)
    fbo = ctx.framebuffer(color_attachments=[tex])
    for tier, (sid, ups, housing) in TIERS.items():
        def req(q, tier=tier, ups=ups, housing=housing):
            for k, v in q.items():
                if k == "tier" and not (v[0] <= tier <= v[1]):
                    return False
                if k == "upgrade" and v not in ups:
                    return False
                if k == "housing" and v != housing:
                    return False
                if k in ("flag",) and v != "clara_mural":
                    return False
            return True
        st = Stage()
        st.set_scene(sid, req)
        st.set_clock(hour * 60, 12, "Clear")
        for sp in st.spots("cook")[:1]:
            st.place("player_0", sp).cook = 1.0
        for i, sp in enumerate(st.spots("staff")[:2]):
            st.place(f"folk_{10 + i}", sp)
        for k in range(400):
            if k % 50 == 0:
                st.service_event(5, 3, 0, 9.0, 1.0, k == 200)
            st.frame(0.05)
        st.render(r, fbo, (0, 0, W, H), 0.05)
        img = Image.frombytes("RGBA", (W, H), fbo.read(components=4)).transpose(Image.FLIP_TOP_BOTTOM)
        p = os.path.join(out, f"tier{tier}_{sid}.png")
        img.save(p)
        print("saved", p, "customers", len(st.customers))


if __name__ == "__main__":
    main()
