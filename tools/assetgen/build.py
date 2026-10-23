"""Builds every generated asset.

    python -m tools.assetgen.build            # everything
    python -m tools.assetgen.build ui audio   # several groups
    python -m tools.assetgen.build vox        # bake every voxel diorama mesh into assets/gen/vox2

People, portraits and dioramas are voxel models built from code at runtime
(game/render3d); baking only saves the first visit to each place a moment.
"""
from __future__ import annotations

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from .pix import Canvas, hx, ramp  # noqa: E402

GEN = os.path.join(ROOT, "assets", "gen")

EMOTES = {
    "heart": ["..##.##..", ".#######.", ".#######.", "..#####..", "...###...", "....#...."],
    "coin": ["..###..", ".#####.", "##.#.##", "##.#.##", ".#####.", "..###.."],
    "angry": ["#.#.#", ".###.", "#####", ".###.", "#.#.#"],
    "note": ["..###", "..#.#", "..#.#", ".##.#", "###..", ".#..."],
    "sparkle": ["...#...", "...#...", ".#.#.#.", "#######", ".#.#.#.", "...#...", "...#..."],
    "zzz": ["####.", "..#..", ".#...", "####.", ".....", "..###", "...#.", "..###"],
    "exclaim": ["##", "##", "##", "##", "..", "##"],
    "question": [".###.", "#...#", "...#.", "..#..", ".....", "..#.."],
    "sweat": ["..#", ".##", "###", "###", ".#."],
    "music": ["..##", "..#.", "..#.", ".##.", "###.", ".#.."],
}
EMOTE_COL = {"heart": "#ff5a7a", "coin": "#ffd24a", "angry": "#ff5a3a", "note": "#9ad0ff", "sparkle": "#ffe9a0",
             "zzz": "#c0c8ff", "exclaim": "#ffd24a", "question": "#ffffff", "sweat": "#8ad0ff", "music": "#d8b0ff"}


def build_emotes() -> None:
    out = os.path.join(GEN, "ui", "emotes")
    os.makedirs(out, exist_ok=True)
    for name, rows in EMOTES.items():
        h, w = len(rows), max(len(r) for r in rows)
        cv = Canvas(w + 2, h + 2)
        pal = ramp(EMOTE_COL[name], 4, 0.5)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch == "#":
                    cv.px(x + 1, y + 1, pal[3] if y < h / 2 else pal[2])
        cv.outline(hx("#24161e"))
        cv.save(os.path.join(out, f"{name}.png"))
    print(f"  emotes: {len(EMOTES)}")


def build_vox() -> None:
    from game.render3d import scenedef
    for sid in scenedef.all_ids():
        t = time.time()
        d = scenedef.load(sid)
        print(f"  diorama {sid}: {len(d['static']) // 3} triangles, {len(d['gated'])} gated meshes ({time.time() - t:.1f}s)")
    scenedef.stamp_version()


def main(args: list[str]) -> None:
    groups = args or ["ui", "audio", "vox"]
    t = time.time()
    if "ui" in groups:
        build_emotes()
        from .ui import build_ui
        build_ui(os.path.join(GEN, "ui"))
    if "audio" in groups:
        from .audio import build_audio
        build_audio(os.path.join(ROOT, "assets", "audio"))
    if "vox" in groups:
        build_vox()
    print(f"done in {time.time() - t:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
