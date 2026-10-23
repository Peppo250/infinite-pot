"""Small jobs that turn up while you serve: spills, crumbs, dirty bowls, mud, the bins.

Each job is a thing in the place (the renderer puts it on a table, by a seat, at
the door...). Someone has to stop serving to deal with it: you, or one of your
staff. Left alone, jobs cost you customers (a sticky table loses its seats, a
stack of dirty bowls slows the pot, mud at the door turns people away), and at
closing whatever is left, plus the washing-up, waits for the one "clean up"
button: it costs time and energy by how much there is. Skip it and it's still
there in the morning, worse.
"""
from __future__ import annotations

import math
import random
from typing import Optional

from . import config
from .state import GameState, Job


def cfg() -> dict:
    return config.section("jobs")


def kind(k: str) -> dict:
    return cfg()["kinds"][k]


def open_jobs(gs: GameState) -> list[Job]:
    """Jobs nobody is working on yet."""
    return [j for j in gs.business.jobs if not j.who]


def minutes(j: Job) -> int:
    base = j.minutes or kind(j.kind)["minutes"]
    return int(round(base * (1.0 + 0.5 * max(0.0, j.sev - 1.0))))


def energy(j: Job) -> float:
    base = j.energy or kind(j.kind)["energy"]
    return round(base * (1.0 + 0.5 * max(0.0, j.sev - 1.0)), 1)


def label(j: Job) -> str:
    name = kind(j.kind)["name"]
    if j.sev > 1.2 and j.kind != "closing":
        name = kind(j.kind).get("stale", name)
    return name


# ---------------------------------------------------------------- effects on service
def appeal_factor(gs: GameState) -> float:
    pen = sum(kind(j.kind).get("appeal", 0.0) * j.sev for j in gs.business.jobs if j.who == "" or j.kind == "closing")
    return max(cfg()["appeal_floor"], 1.0 - pen)


def seats_lost(gs: GameState) -> int:
    return int(sum(kind(j.kind).get("seats", 0) for j in gs.business.jobs if not j.who))


def throughput_factor(gs: GameState) -> float:
    pen = sum(kind(j.kind).get("throughput", 0.0) * j.sev for j in gs.business.jobs if not j.who)
    return max(0.6, 1.0 - pen)


def ambience_penalty(gs: GameState) -> float:
    return min(0.15, 0.02 * len([j for j in gs.business.jobs if not j.who]))


# ---------------------------------------------------------------- creating and finishing
def add(gs: GameState, k: str, rng: random.Random, sev: float = 1.0, minutes_: int = 0, energy_: float = 0.0) -> Optional[Job]:
    if len(gs.business.jobs) >= cfg()["max_open"] and k != "closing":
        return None
    info = kind(k)
    gs.business.next_job += 1
    j = Job(uid=gs.business.next_job, kind=k, anchor=info["anchor"], slot=rng.randrange(1000), sev=sev,
            day=gs.world.day, minutes=minutes_, energy=energy_)
    gs.business.jobs.append(j)
    return j


def spawn(gs: GameState, rng: random.Random, served: int, arrivals: int) -> list[Job]:
    """New mess from one service tick."""
    out = []
    wet = gs.world.weather in ("Rain", "Storm", "Snow")
    tier = gs.business.tier
    for k, info in cfg()["kinds"].items():
        lam = info.get("per_meal", 0.0) * served
        if wet:
            lam += info.get("per_arrival_wet", 0.0) * arrivals
        if k == "dishes":
            if "dishwasher" in gs.business.upgrades:
                lam *= cfg()["dishwasher"]
            elif "wash_rack" in gs.business.upgrades:
                lam *= cfg()["wash_rack"]
        if k == "mud" and tier <= 1:
            lam *= 0.5     # a cart has no floor to track mud across, just the lane
        n = _poisson(rng, lam)
        for _ in range(n):
            j = add(gs, k, rng)
            if j:
                out.append(j)
    return out


def finish_due(gs: GameState, minute: int) -> list[Job]:
    done = [j for j in gs.business.jobs if j.who and 0 <= j.done_at <= minute]
    gs.business.jobs = [j for j in gs.business.jobs if j not in done]
    return done


def overnight(gs: GameState) -> list[str]:
    """What's left dries, sticks and smells by morning."""
    notes = []
    left = [j for j in gs.business.jobs]
    for j in left:
        j.who, j.done_at = "", -1
        j.sev = round(min(2.5, j.sev + cfg()["overnight_sev"]), 2)
    if left:
        n = len(left)
        notes.append(f"You left {n} job{'s' if n > 1 else ''} undone last night. It's all still there, and worse for sitting.")
    return notes


def total_cost(gs: GameState, jobs: list[Job]) -> tuple[int, float]:
    return sum(minutes(j) for j in jobs), round(sum(energy(j) for j in jobs), 1)


def _poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1
