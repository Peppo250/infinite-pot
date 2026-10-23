"""Deterministic looks for the anonymous townsfolk (customers, crowd)."""
from __future__ import annotations

import random

SKINS = ["#f2d0b4", "#e8bf98", "#d9a27c", "#c78f68", "#a8714c", "#8a5a3c", "#6a4430"]
HAIRS = ["#2a1e1a", "#4a3020", "#7a4a26", "#a8682e", "#c9a45a", "#d8d4cc", "#8a8a92", "#1a1418", "#9a3a22"]
STYLES = ["short_messy", "curly", "long_straight", "bun", "ponytail", "side_part", "bun_low", "long_wavy", "sleek_bob", "bald_sides"]
OUTFITS = ["cardigan", "waistcoat", "coat", "smock", "shawl", "apron", "suit"]
CLOTH = ["#6a3a3a", "#3a5a6a", "#5a6a3a", "#7a6a4a", "#4a3a5a", "#8a5a2a", "#2e4a3e", "#9a7a5a", "#5a4a6a", "#a8584a", "#3a3a4a"]
LIGHT_CLOTH = ["#e8dcc4", "#d8ccb0", "#c9d0c0", "#e0c8a8", "#cfc6d8"]


def folk_look(i: int) -> dict:
    r = random.Random(1000 + i)
    style = r.choice(STYLES)
    extra = []
    if style in ("short_messy", "side_part", "bald_sides") and r.random() < 0.35:
        extra.append(r.choice(["beard_full", "moustache"]))
    if r.random() < 0.15:
        extra.append("cap")
    if r.random() < 0.12:
        extra.append("glasses")
    return {"skin": r.choice(SKINS), "hair": r.choice(HAIRS), "hair_style": style,
            "eyes": r.choice(["#3a2a1a", "#3a5a7a", "#4a6a3a", "#2a2a2a"]),
            "top": r.choice(CLOTH + LIGHT_CLOTH), "top2": r.choice(CLOTH + LIGHT_CLOTH), "bottom": r.choice(CLOTH),
            "accent": r.choice(CLOTH), "outfit": r.choice(OUTFITS), "extra": extra, "height": r.randint(-2, 2),
            "build": r.choice(["slim", "average", "average", "round", "broad"])}
