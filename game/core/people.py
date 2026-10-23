"""Relationships: facets, stages, moods, schedules, memories, jealousy."""
from __future__ import annotations

from typing import Optional

from . import config
from .clock import weekday
from .state import Bond, GameState, Memory, FACETS
from ..content import characters as chars

ROMANTIC_STAGES = ("Dating", "Partner", "Engaged", "Married")
COMMITTED_STAGES = ("Partner", "Engaged", "Married")

HELP_DAYS = {
    "clara": {"Partner": ("Saturday",), "Married": ("Thursday", "Saturday", "Sunday")},
    "sarah": {"Partner": ("Wednesday",), "Married": ("Monday", "Wednesday", "Friday")},
    "victoria": {"Partner": ("Friday",), "Married": ("Tuesday", "Friday", "Saturday")},
}

MOOD_MULT = {"Glowing": 1.25, "Happy": 1.1, "Content": 1.0, "Tired": 0.9, "Worried": 0.85, "Hurt": 0.55, "Cold": 0.35}


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return lo if v < lo else hi if v > hi else v


def bond(gs: GameState, cid: str) -> Bond:
    if cid not in gs.bonds:
        gs.bonds[cid] = Bond(cid=cid)
    return gs.bonds[cid]


def is_romanceable(cid: str) -> bool:
    return cid in chars.CHARACTERS and chars.CHARACTERS[cid].romanceable


def affection(b: Bond) -> float:
    if is_romanceable(b.cid):
        return clamp(0.3 * b.trust + 0.3 * b.comfort + 0.25 * b.spark + 0.15 * b.respect)
    return clamp(b.friendship)


def level(gs: GameState, cid: str) -> float:
    return affection(bond(gs, cid))


def refresh_stage(b: Bond) -> None:
    if b.stage in ROMANTIC_STAGES or b.stage == "Ex":
        return
    th = config.section("relationships")["stage_thresholds"]
    a = affection(b)
    stage = "Stranger" if not b.met else "Acquaintance"
    if a >= th["Friend"]:
        stage = "Friend"
    if a >= th["Close"]:
        stage = "Close"
    if b.met and a < th["Acquaintance"]:
        stage = "Acquaintance"
    b.stage = stage


def romantic(gs: GameState) -> list[str]:
    return [cid for cid, b in gs.bonds.items() if b.stage in ROMANTIC_STAGES]


def committed(gs: GameState) -> list[str]:
    return [cid for cid, b in gs.bonds.items() if b.stage in COMMITTED_STAGES]


def spouse(gs: GameState) -> Optional[str]:
    for cid, b in gs.bonds.items():
        if b.stage == "Married":
            return cid
    return None


def main_partner(gs: GameState) -> Optional[str]:
    order = {"Married": 4, "Engaged": 3, "Partner": 2, "Dating": 1}
    best, rank = None, 0
    for cid, b in gs.bonds.items():
        r = order.get(b.stage, 0)
        if r > rank or (r == rank and r and best and affection(b) > affection(gs.bonds[best])):
            best, rank = cid, r
    return best


def close_friends(gs: GameState, minimum: float = 60.0) -> list[str]:
    out = []
    for cid, b in gs.bonds.items():
        if cid == "sebastian" and not gs.rival.resolved:
            continue
        if affection(b) >= minimum:
            out.append(cid)
    return out


# ---------------------------------------------------------------- applying change

def apply_facets(gs: GameState, cid: str, deltas: dict[str, float], use_mood: bool = True) -> dict[str, float]:
    b = bond(gs, cid)
    mult_pos = MOOD_MULT.get(b.mood, 1.0) if use_mood else 1.0
    # A relationship can only absorb so much in one day.
    if b.gained_day != gs.world.day:
        b.gained_day, b.gained_today = gs.world.day, 0.0
    mult_pos /= 1.0 + b.gained_today / config.section("relationships")["daily_fatigue"]
    applied: dict[str, float] = {}
    before_stage = b.stage
    for k, v in deltas.items():
        if v == 0:
            continue
        if k == "friendship" and is_romanceable(cid):
            # Romanceable characters express friendship as comfort.
            k = "comfort"
        if not is_romanceable(cid) and k in FACETS:
            k = "friendship"
        scale = mult_pos if v > 0 else 1.0
        # Gains slow down near the top of a facet.
        cur = getattr(b, k)
        if v > 0:
            scale *= 1.0 - 0.55 * (cur / 100.0)
        nv = clamp(cur + v * scale)
        applied[k] = applied.get(k, 0.0) + (nv - cur)
        if nv > cur:
            b.gained_today += nv - cur
        setattr(b, k, nv)
    b.met = True
    refresh_stage(b)
    if before_stage != b.stage:
        gs.journal.append(f"Day {gs.world.day}: {chars.get(cid).name} — {before_stage} → {b.stage}")
    return applied


def tone_deltas(gs: GameState, cid: str, tone: str) -> dict[str, float]:
    c = chars.get(cid)
    d = dict(c.tones.get(tone, {}))
    b = bond(gs, cid)
    flags = gs.flags
    # Arcs reshape what people respond to.
    if cid == "victoria" and "victoria_h3" in flags and tone == "warm":
        d = {"comfort": 5, "trust": 2}
    if cid == "victoria" and "victoria_h3" in flags and tone == "ambitious":
        d = {"respect": 3}
    if cid == "clara" and tone == "ambitious" and gs.ledger.hours_worked >= 10:
        d = {"comfort": -4}
    if cid == "sarah" and tone == "flirty" and b.stage in ("Close",) + ROMANTIC_STAGES:
        d = {"spark": 5, "comfort": 1}
    if tone == "flirty" and b.stage in ("Stranger", "Acquaintance") and is_romanceable(cid):
        d = {k: v * 0.5 for k, v in d.items()}
        d["comfort"] = d.get("comfort", 0) - 1
    return d


def add_memory(gs: GameState, cid: str, text: str, feeling: str, weight: float = 1.0, key: str = "") -> None:
    b = bond(gs, cid)
    if key and any(m.key == key for m in b.memories):
        for m in b.memories:
            if m.key == key:
                m.weight = min(5.0, m.weight + 0.5)
                m.day = gs.world.day
        return
    b.memories.append(Memory(day=gs.world.day, text=text, feeling=feeling, weight=weight, key=key))
    if len(b.memories) > 40:
        b.memories.sort(key=lambda m: (m.weight, m.day))
        b.memories.pop(0)


def recent_memory(gs: GameState, cid: str, within: int = 3, feelings: tuple[str, ...] = ()) -> Optional[Memory]:
    b = bond(gs, cid)
    best = None
    for m in b.memories:
        if gs.world.day - m.day <= within and (not feelings or m.feeling in feelings):
            if best is None or m.weight >= best.weight:
                best = m
    return best


# ---------------------------------------------------------------- where people are

def helping_today(gs: GameState, cid: str) -> bool:
    b = gs.bonds.get(cid)
    if not b or b.stage not in COMMITTED_STAGES or b.hurt > 30:
        return False
    stage_key = "Married" if b.stage == "Married" else "Partner"
    days = b.helping_days or list(HELP_DAYS.get(cid, {}).get(stage_key, ()))
    return weekday(gs.world.day) in days


def where_is(gs: GameState, cid: str, minute: Optional[int] = None, day: Optional[int] = None) -> Optional[str]:
    c = chars.get(cid)
    if c.arrives_flag and c.arrives_flag not in gs.flags:
        return None
    day = gs.world.day if day is None else day
    minute = gs.world.minute if minute is None else minute
    hour = minute / 60.0
    wd = weekday(day)
    b = gs.bonds.get(cid)
    # A spouse lives with you.
    if b and b.stage == "Married" and gs.player.housing == "cottage":
        if (hour >= 20.5 or hour < 7.5) and day == gs.world.day:
            return "home"
    if day == gs.world.day and gs.world.phase == "service" and helping_today(gs, cid):
        return "shop"
    if b and b.stage == "Ex":
        # Exes avoid you for a while.
        if gs.world.day - b.last_contact_day < 10:
            return None
    for appt in gs.appointments:
        if appt.cid == cid and appt.day == day and appt.status == "pending" and appt.hour - 0.5 <= hour <= appt.hour + 2.5:
            return appt.location
    for r in c.schedule:
        if wd not in r.days:
            continue
        if not (r.start <= hour < r.end or r.start <= hour + 24 < r.end):
            continue
        if gs.world.weather in r.weather_not:
            continue
        if r.needs_flag and r.needs_flag not in gs.flags:
            continue
        if r.without_flag and r.without_flag in gs.flags:
            continue
        return r.location
    return None


def present_at(gs: GameState, location: str) -> list[str]:
    return [cid for cid in chars.CHARACTERS if where_is(gs, cid) == location]


# ---------------------------------------------------------------- daily rhythm

def daily_update(gs: GameState, rng) -> list[str]:
    """Moods, neglect and expectations. Returns notification strings."""
    notes: list[str] = []
    rel = config.section("relationships")
    day = gs.world.day
    worked = gs.ledger.hours_worked
    for cid, b in gs.bonds.items():
        if not b.met or cid not in chars.CHARACTERS:
            continue
        c = chars.get(cid)
        since = day - b.last_contact_day
        b.talks_today = 0
        romantic_b = b.stage in ROMANTIC_STAGES
        if since >= rel["neglect_days"] and b.stage not in ("Stranger", "Ex"):
            decay = rel["partner_neglect_decay"] if romantic_b else rel["neglect_decay"]
            if c.romanceable:
                b.comfort = clamp(b.comfort - decay)
                if romantic_b:
                    b.trust = clamp(b.trust - decay * 0.5)
            else:
                b.friendship = clamp(b.friendship - decay * 0.6)
            if romantic_b and since in (rel["neglect_days"], rel["neglect_days"] + 3):
                notes.append(f"{c.name} hasn't seen you in {since} days. It's starting to feel deliberate.")
        # Partners expect a future: a home.
        if c.romanceable and b.stage in COMMITTED_STAGES and gs.player.housing != "cottage" and b.partner_since >= 0:
            waited = day - b.partner_since
            if waited > 12:
                b.trust = clamp(b.trust - c.housing_patience * 0.6)
                if waited % 6 == 1:
                    notes.append(f"{c.name} asked, lightly, where you see yourselves living. It wasn't light.")
        # Overwork wears on the people waiting for you.
        if romantic_b and worked >= 11 and c.romanceable:
            b.comfort = clamp(b.comfort - (2.0 if cid == "clara" else 1.0))
            if cid == "clara":
                add_memory(gs, cid, "Waited up again. The lamp burned down.", "sad", 1.0, key=f"waited_{day}")
        b.hurt = max(0.0, b.hurt - 4.0)
        refresh_stage(b)
        b.mood = _roll_mood(gs, cid, b, rng)
    return notes


def _roll_mood(gs: GameState, cid: str, b: Bond, rng) -> str:
    if b.hurt >= 40:
        return "Cold"
    if b.hurt >= 15:
        return "Hurt"
    score = 0.0
    m = recent_memory(gs, cid, within=2)
    if m:
        score += {"joy": 2, "warm": 1.5, "tender": 2, "proud": 1.5, "amused": 1, "sad": -1.5, "hurt": -2.5, "angry": -3}.get(m.feeling, 0)
    if gs.world.weather in ("Rain", "Storm") and cid == "clara":
        score -= 0.5
    if gs.world.weather == "Clear" and cid == "sarah":
        score += 0.5
    if cid == "victoria" and gs.rival.active and not gs.rival.resolved:
        score -= 1.0
    score += rng.uniform(-1.5, 1.5)
    if score >= 2.2:
        return "Glowing"
    if score >= 0.8:
        return "Happy"
    if score <= -2.0:
        return "Worried"
    if score <= -1.0:
        return "Tired"
    return "Content"


def is_jealousy_witness(gs: GameState, target: str, location: str) -> list[str]:
    """Romantic partners (other than target) present at location who would see you."""
    return [cid for cid in romantic(gs) if cid != target and where_is(gs, cid) == location]
