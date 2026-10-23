"""Keeping the place: weeds, litter, puddles, cobwebs and spills, and one-off projects.

Every business scene has a handful of mess *sites*. Each site carries a level
0..1 that grows overnight (weeds in spring, litter with every bowl served,
puddles after rain, snow in winter) and shows up in the diorama once it passes
the visibility threshold. Mess costs appeal and ambience until someone deals
with it. Projects are one-off improvements (clear the verge, mend the bench,
fix the floorboards) that stay done and are visible in the scene.
"""
from __future__ import annotations

import random

from . import config
from .clock import season
from .state import GameState


def cfg() -> dict:
    return config.section("upkeep")


def scene(gs: GameState) -> str:
    return config.tier(gs.business.tier)["scene"]


def sites(gs: GameState) -> list[tuple[str, str]]:
    """(site id, kind) for the business as it is now."""
    return [tuple(s) for s in config.section("sites").get(scene(gs), [])]


def ensure(gs: GameState) -> None:
    """Make sure every site of the current place has a level (new games and old saves)."""
    start = cfg()["start"]
    first = not gs.business.mess
    for sid, kind in sites(gs):
        if sid not in gs.business.mess:
            gs.business.mess[sid] = float(start.get(kind, 0.0)) if (first or kind == "weeds") else 0.0


def level(gs: GameState, sid: str) -> float:
    return float(gs.business.mess.get(sid, 0.0))


def visible(gs: GameState, sid: str) -> bool:
    return level(gs, sid) >= cfg()["threshold"]


def kind_info(kind: str) -> dict:
    return cfg()["kinds"][kind]


def dirty_sites(gs: GameState) -> list[tuple[str, str]]:
    return [(sid, k) for sid, k in sites(gs) if visible(gs, sid)]


def cleanliness(gs: GameState) -> float:
    """1 = spotless, 0 = every site at its worst."""
    ss = sites(gs)
    if not ss:
        return 1.0
    t = cfg()["threshold"]
    bad = 0.0
    for sid, k in ss:
        lv = level(gs, sid)
        if lv >= t:
            bad += lv * kind_info(k).get("weight", 1.0)
    norm = sum(kind_info(k).get("weight", 1.0) for _, k in ss)
    return max(0.0, 1.0 - bad / max(1e-6, norm) * 1.6)


def appeal_factor(gs: GameState) -> float:
    return 1.0 - cfg()["appeal_penalty"] * (1.0 - cleanliness(gs))


def ambience_penalty(gs: GameState) -> float:
    return cfg()["ambience_penalty"] * (1.0 - cleanliness(gs))


# ---------------------------------------------------------------- projects
def projects_here(gs: GameState) -> list[dict]:
    sc = scene(gs)
    return [p for p in config.section("projects") if p["scene"] == sc]


def project(pid: str) -> dict:
    return next(p for p in config.section("projects") if p["id"] == pid)


def project_sum(gs: GameState, key: str) -> float:
    """Bonus from finished projects that belong to the place you run now."""
    sc = scene(gs)
    tot = 0.0
    for p in config.section("projects"):
        if p["id"] in gs.business.projects and p["scene"] == sc:
            tot += float(p.get(key, 0.0))
    return tot


def done(gs: GameState, pid: str) -> bool:
    return pid in gs.business.projects


# ---------------------------------------------------------------- decor
def decor_sum(gs: GameState, key: str, where: str) -> float:
    items = gs.business.decor_items if where == "shop" else gs.player.decor_items
    tot = 0.0
    for inst in items:
        did = inst.split("#")[0]
        try:
            tot += float(config.decor(did).get(key, 0.0))
        except KeyError:
            continue
    cap = config.section("decor_caps").get(key)
    return min(tot, cap) if cap is not None else tot


# ---------------------------------------------------------------- overnight
def night(gs: GameState, rng: random.Random, served: int, weather: str) -> list[str]:
    """Mess grows overnight. Returns notes for the night report."""
    ensure(gs)
    c = cfg()
    notes: list[str] = []
    sea = season(gs.world.day)
    staff = sum(1 for m in gs.business.staff if m.present_today)
    help_k = max(0.35, 1.0 - 0.22 * staff)
    ss = sites(gs)
    per_kind: dict[str, int] = {}
    for _, k in ss:
        per_kind[k] = per_kind.get(k, 0) + 1
    for sid, k in ss:
        info = kind_info(k)
        lv = level(gs, sid)
        grow = info.get("grow", 0.0) * info.get("season", {}).get(sea, 1.0)
        grow += info.get("per_meal", 0.0) * served / max(1, per_kind[k]) * 6
        if k in ("litter", "spill", "junk"):
            grow *= help_k
            grow *= max(0.4, 1.0 - 0.5 * len([u for u in gs.business.upgrades if u in ("wash_rack", "dishwasher")]) * 0.5)
        if k == "puddle":
            lv = max(lv, info["rain"] * rng.uniform(0.8, 1.1)) if weather in ("Rain", "Storm") else lv - info["dry"]
        elif k == "snow":
            lv = max(lv, info["snow"] * rng.uniform(0.8, 1.1)) if weather == "Snow" else lv - info["melt"]
        elif k == "leaves":
            lv += grow if sea == "Autumn" else -0.2
        else:
            lv += grow * rng.uniform(0.7, 1.3)
        gs.business.mess[sid] = round(max(0.0, min(1.0, lv)), 3)
    clean = cleanliness(gs)
    if clean < c["inspector_clean"] and gs.business.tier >= 2 and rng.random() < c["inspector_chance"]:
        fine = c["inspector_fine"] * (gs.business.tier + 1)
        gs.player.cash = round(gs.player.cash - fine, 2)
        gs.ledger.expenses.append(_line("Fines", fine, "Health inspector"))
        gs.business.reputation = max(0.0, gs.business.reputation - c["inspector_rep"])
        notes.append(f"The town's health inspector came by, ran a finger along the counter and wrote you up. "
                     f"(−${fine:.0f}, standing −{c['inspector_rep']:.0f})")
    elif clean < 0.55 and rng.random() < 0.25:
        notes.append(rng.choice(["People stepped around the mess today. A few didn't step in at all.",
                                 "Someone left a note on the counter: 'Lovely soup. Shame about the state of the place.'",
                                 "You saw a mouse. It saw you. Neither of you said anything."]))
    return notes


def _line(cat: str, amount: float, note: str):
    from .state import LedgerLine
    return LedgerLine(cat, round(amount, 2), note)
