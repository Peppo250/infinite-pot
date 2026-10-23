"""Asset locations and small image caches."""
from __future__ import annotations

import json
import os
from functools import lru_cache

from PySide6.QtGui import QColor, QImage

import sys

FROZEN = bool(getattr(sys, "frozen", False))
# In a packaged build the assets sit next to the executable (PyInstaller puts data in _MEIPASS).
ROOT = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEN = os.path.join(ROOT, "assets", "gen")
FONTS = os.path.join(ROOT, "assets", "fonts")
AUDIO = os.path.join(ROOT, "assets", "audio")
SONGS = os.path.join(ROOT, "songs")


def path(*parts: str) -> str:
    return os.path.join(GEN, *parts)


def exists(*parts: str) -> bool:
    return os.path.exists(path(*parts))


@lru_cache(maxsize=None)
def image(*parts: str) -> QImage:
    p = path(*parts)
    img = QImage(p)
    if img.isNull():
        img = QImage(1, 1, QImage.Format_RGBA8888)
        img.fill(QColor(0, 0, 0, 0))
    return img.convertToFormat(QImage.Format_RGBA8888)


@lru_cache(maxsize=None)
def json_file(*parts: str) -> dict:
    with open(path(*parts), "r", encoding="utf-8") as fh:
        return json.load(fh)


def clear_caches() -> None:
    image.cache_clear()
    json_file.cache_clear()
