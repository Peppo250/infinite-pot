"""Fonts, colours and shared styling for the interface."""
from __future__ import annotations

import os

from PySide6.QtGui import QColor, QFont, QFontDatabase

from ..render import assets

_FAMILIES: dict[str, str] = {}

INK = QColor(36, 24, 30)
PAPER = QColor(244, 232, 208)
GOLD = QColor(255, 210, 120)
EMBER = QColor(255, 150, 70)
HEARTH = QColor(255, 120, 90)
CREAM = QColor(250, 240, 220)
MUTED = QColor(200, 182, 160)
DIM = QColor(150, 130, 120)
GOOD = QColor(150, 230, 140)
BAD = QColor(255, 120, 100)
LOVE = QColor(255, 140, 170)
SKY = QColor(150, 200, 255)
PANEL = QColor(28, 20, 26, 228)
PANEL_EDGE = QColor(120, 82, 52)

TONE_COLORS = {
    "warm": QColor(255, 170, 110), "witty": QColor(255, 220, 110), "honest": QColor(150, 210, 255),
    "ambitious": QColor(255, 120, 100), "flirty": QColor(255, 140, 190), "reserved": QColor(190, 190, 210),
}
TONE_GLYPH = {"warm": "♥", "witty": "♪", "honest": "♦", "ambitious": "▲", "flirty": "♣", "reserved": "…"}


def init() -> None:
    if _FAMILIES:
        return
    for key, fname in (("title", "PressStart2P-Regular.ttf"), ("body", "VT323-Regular.ttf"),
                       ("serif", "Pixelify.ttf")):
        p = os.path.join(assets.FONTS, fname)
        if os.path.exists(p):
            fid = QFontDatabase.addApplicationFont(p)
            fams = QFontDatabase.applicationFontFamilies(fid)
            if fams:
                _FAMILIES[key] = fams[0]
    _FAMILIES.setdefault("body", "Consolas")
    _FAMILIES.setdefault("title", _FAMILIES["body"])
    _FAMILIES.setdefault("serif", _FAMILIES["body"])


TITLE_MIN = 14   # below this the blocky title face is unreadable: small headings use the body face instead


def pixel_size(kind: str, px: float) -> int:
    """Press Start 2P is drawn on an 8-pixel grid and is rendered without antialiasing, so any other
    size gives lumpy letters of uneven width. Snap it to whole multiples of 8 (16 at least)."""
    if kind == "title":
        return max(16, int(round(px / 8.0)) * 8)
    return max(6, int(round(px)))


def font(kind: str = "body", px: int = 20, bold: bool = False) -> QFont:
    init()
    if kind == "title" and px < TITLE_MIN:
        # Small headings (section labels, panel titles): the smooth face, about twice as tall, spaced out.
        f = QFont(_FAMILIES["body"])
        f.setPixelSize(max(16, int(round(px * 2.05))))
        f.setLetterSpacing(QFont.AbsoluteSpacing, max(0.5, px * 0.12))
        f.setBold(bold)
        f.setStyleStrategy(QFont.PreferAntialias)
        f.setHintingPreference(QFont.PreferNoHinting)
        return f
    f = QFont(_FAMILIES.get(kind, _FAMILIES["body"]))
    f.setPixelSize(pixel_size(kind, px))
    f.setBold(bold)
    f.setStyleStrategy(QFont.NoAntialias if kind == "title" else QFont.PreferDefault)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def family(kind: str) -> str:
    init()
    return _FAMILIES.get(kind, _FAMILIES["body"])
