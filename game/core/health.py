"""Your body: catching a chill, working wet, sleeping cold.

Sleep outside in the rain or the winter cold (the cot behind a cart or under a
stall) and you may wake with a fever. Sick, you work slower, tire faster and
cook worse for a couple of days; a warm bed and a quiet day are the cure.
"""
from __future__ import annotations

import random

from . import config
from .clock import season
from .state import GameState


def cfg() -> dict:
    return config.section("health")


def sick(gs: GameState) -> bool:
    return gs.player.sick_days > 0


def inn_tonight(gs: GameState) -> bool:
    return gs.flags.get("inn_night") == gs.world.day


def sleeps_outdoors(gs: GameState) -> bool:
    """The cot is under the sky while the business is a cart or a stall (unless you took a bed at the inn)."""
    return gs.player.housing == "cot" and gs.business.tier <= 2 and not inn_tonight(gs)


def sheltered(gs: GameState) -> bool:
    from .upkeep import done
    return done(gs, "rig_tarp") and gs.business.tier <= 1 or "canopy" in gs.business.upgrades and gs.business.tier == 2


def works_outdoors(gs: GameState) -> bool:
    return gs.business.tier <= 2 and not ("canopy" in gs.business.upgrades and gs.business.tier == 2)


def throughput_mult(gs: GameState) -> float:
    return cfg()["throughput"] if sick(gs) else 1.0


def energy_mult(gs: GameState, weather: str = "") -> float:
    m = cfg()["energy"] if sick(gs) else 1.0
    if weather in ("Rain", "Storm", "Snow") and works_outdoors(gs):
        m *= cfg()["wet_energy"]
    return m


def quality_penalty(gs: GameState) -> float:
    return cfg()["quality"] if sick(gs) else 0.0


def exposure(gs: GameState, weather: str, fell_asleep_out: bool, outdoors_here: bool) -> tuple[float, str]:
    """Chance of catching something tonight, and what you'd blame."""
    c = cfg()
    out = sleeps_outdoors(gs) or (fell_asleep_out and outdoors_here)
    risk, cause = 0.0, ""
    if out:
        wet = c["risk"].get(weather, 0.0)
        if sheltered(gs) and not fell_asleep_out:
            wet *= c["shelter"]
        cold = c["season"].get(season(gs.world.day), 0.0)
        risk = wet + cold
        cause = {"Rain": "the rain", "Storm": "the storm", "Snow": "the snow", "Fog": "the damp fog"}.get(weather, "")
        if not cause:
            cause = "the cold" if cold >= 0.1 else "the night air"
        if fell_asleep_out:
            risk += c["fell_asleep"]
    if gs.flags.get("got_wet") == gs.world.day:
        risk += c["wet_work"] if out else c["wet_work"] * 0.3
        cause = cause or "working soaked to the skin"
    if gs.player.energy < 10:
        risk += c["exhausted"]
        cause = cause or "running yourself into the ground"
    return min(0.95, risk), cause


def night(gs: GameState, rng: random.Random, weather: str, fell_asleep_out: bool, outdoors_here: bool,
          worked: float, carer: str = "") -> list[str]:
    """Resolve the night: get better, get worse, or catch something."""
    c = cfg()
    p = gs.player
    notes: list[str] = []
    risk, cause = exposure(gs, weather, fell_asleep_out, outdoors_here)
    out = sleeps_outdoors(gs) or (fell_asleep_out and outdoors_here)
    if p.sick_days > 0:
        heal = 1
        if not out and worked <= c["rest_hours"]:
            heal += 1
        if carer:
            heal += 1
            notes.append(f"{carer} sat with you, made you drink something hot and bitter, and wouldn't hear a word about the shop.")
        if out and risk > 0.3:
            heal -= 1
            notes.append("Another cold, wet night. The fever digs in deeper.")
        p.sick_days = max(0, min(c["max_days"], p.sick_days - heal))
        if p.sick_days == 0:
            notes.append("The fever breaks in the night. You wake up wrung out, but yourself again.")
            p.sick_cause = ""
        return notes
    if risk > 0 and rng.random() < risk:
        p.sick_days = c["days"]
        p.sick_cause = cause
        gs.flags["fell_sick"] = gs.world.day
        notes.append(f"You caught a chill from {cause}. You wake shivering, throat like sandpaper. "
                     f"You won't be much use at the pot for a couple of days.")
    return notes


def sleep_penalty(gs: GameState, weather: str) -> float:
    """Energy a cold or wet night outdoors costs you."""
    if not sleeps_outdoors(gs):
        return 0.0
    c = cfg()["sleep_penalty"]
    pen = c.get(weather, 0.0)
    if sheltered(gs):
        pen *= 0.5
    if season(gs.world.day) == "Winter":
        pen += c["Winter"]
    return pen
