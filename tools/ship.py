"""Build a shareable Windows release: dist/InfinitePot-<version>-win64.zip

    python tools/ship.py

Bakes every diorama, builds InfinitePot.exe with PyInstaller (a folder build: it starts fast, nothing to
unpack), and zips the folder with a short README. Friends unzip it anywhere and run InfinitePot.exe.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
VERSION = "1.0"
NAME = "InfinitePot"

README = f"""INFINITE POT  v{VERSION}
Build a business. Build a life.

HOW TO PLAY
  1. Unzip this folder anywhere (Desktop is fine). Keep everything together.
  2. Double-click InfinitePot.exe.
     If Windows SmartScreen says "Windows protected your PC", click "More info" -> "Run anyway"
     (the game isn't signed by a big publisher, that's all).

NEEDS
  Windows 10 or 11, 64-bit, and graphics that support OpenGL 3.3 (almost any PC from the last ten years).
  If the 3D view stays black, run "InfinitePot.exe --soft" from a shortcut or command prompt.

CONTROLS
  Mouse for everything. Space/Enter advance dialogue, 1-9 choose.
  M map, J journal, B business, H home, E arrange furniture, F11 fullscreen, Esc menu.

SAVES
  Your saves live in %APPDATA%\\Infinite Pot\\InfinitePot\\saves, so you can update the game
  without losing them.
"""


def run(cmd: list[str]) -> None:
    print(">", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT)


def make_icon(path: str) -> None:
    from PIL import Image
    src = os.path.join(ROOT, "assets", "gen", "ui", "icons", "flame.png")
    im = Image.open(src).convert("RGBA")
    big = im.resize((256, 256), Image.NEAREST)
    big.save(path, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def main() -> None:
    py = sys.executable
    # 1. Everything generated, dioramas baked and stamped.
    run([py, "-m", "tools.assetgen.build", "ui", "audio", "vox"])
    build = os.path.join(ROOT, "build", "ship")
    os.makedirs(build, exist_ok=True)
    icon = os.path.join(build, "infinitepot.ico")
    make_icon(icon)
    sep = os.pathsep
    data = [
        ("assets/fonts", "assets/fonts"),
        ("assets/audio", "assets/audio"),
        ("assets/gen/ui", "assets/gen/ui"),
        ("assets/gen/vox2", "assets/gen/vox2"),
        ("game/data", "game/data"),
    ]
    if os.path.isdir(os.path.join(ROOT, "songs")):
        data.append(("songs", "songs"))
    cmd = [py, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", NAME,
           "--icon", icon, "--distpath", os.path.join(ROOT, "dist"), "--workpath", os.path.join(build, "work"),
           "--specpath", build, "--contents-directory", "data",
           "--hidden-import", "glcontext", "--hidden-import", "glcontext.wgl", "--hidden-import", "moderngl",
           "--collect-submodules", "game",
           # Qt modules the game never touches: keep the download small.
           "--exclude-module", "PySide6.QtWebEngineCore", "--exclude-module", "PySide6.QtWebEngineWidgets",
           "--exclude-module", "PySide6.Qt3DCore", "--exclude-module", "PySide6.QtQuick", "--exclude-module", "PySide6.QtQml",
           "--exclude-module", "PySide6.QtMultimedia", "--exclude-module", "PySide6.QtCharts", "--exclude-module", "PySide6.QtPdf",
           "--exclude-module", "tkinter", "--exclude-module", "pytest"]
    for src, dst in data:
        cmd += ["--add-data", f"{os.path.join(ROOT, src)}{sep}{dst}"]
    cmd.append(os.path.join(ROOT, "main.py"))
    run(cmd)
    out_dir = os.path.join(ROOT, "dist", NAME)
    with open(os.path.join(out_dir, "README.txt"), "w", encoding="utf-8") as fh:
        fh.write(README)
    # 2. Zip it: one folder inside, so it unzips tidily.
    zpath = os.path.join(ROOT, "dist", f"{NAME}-{VERSION}-win64.zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for base, _dirs, files in os.walk(out_dir):
            for fn in files:
                full = os.path.join(base, fn)
                z.write(full, os.path.join(NAME, os.path.relpath(full, out_dir)))
    print(f"\nShip it: {zpath}  ({os.path.getsize(zpath) / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
