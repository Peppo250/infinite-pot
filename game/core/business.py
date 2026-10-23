"""Restaurant economics: demand, pricing, throughput, satisfaction.

Service runs in 15-minute ticks. Each tick produces a TickResult the
renderer turns into walking, eating, paying customers.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from . import config, health, jobs, upkeep
from .state import GameState, LedgerLine, StaffMember


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


# --------------------------------------------------------------------------- helpers

def tier_cfg(gs: GameState) -> dict:
    return config.tier(gs.business.tier)


def owned(gs: GameState, uid: str) -> bool:
    return uid in gs.business.upgrades


def upgrade_sum(gs: GameState, key: str) -> float:
    total = 0.0
    for uid in gs.business.upgrades:
        total += float(config.upgrade(uid).get(key, 0.0))
    return total


def seats(gs: GameState) -> int:
    n = int(tier_cfg(gs)["seats"] + upgrade_sum(gs, "seats") + upkeep.project_sum(gs, "seats"))
    return max(2, n - jobs.seats_lost(gs))   # nobody sits at a sticky table


def price_range(gs: GameState) -> tuple[float, float]:
    t = tier_cfg(gs)
    return float(t["price_min"]), float(t["price_max"])


def fair_price(gs: GameState) -> float:
    """What Oakhaven thinks your bowl is worth today."""
    lo, hi = price_range(gs)
    rep = gs.business.reputation
    shift = 0.0
    rv = gs.rival
    if rv.active and rv.move == "Price War" and rv.move_days_left > 0:
        shift = config.section("rival")["moves"]["Price War"]["fair_price_shift"]
    frac = 0.3 + 0.55 * (rep / 100.0) + shift
    return round(lo + (hi - lo) * clamp(frac, 0.0, 1.05), 2)


def pot_warmth(gs: GameState) -> float:
    """The Infinite Pot cooks with what you bring to it. Hearth feeds the flame."""
    h = config.section("hearth")
    lo, hi = h["pot_warmth_min"], h["pot_warmth_max"]
    return lo + (hi - lo) * clamp(gs.player.hearth / 100.0, 0.0, 1.0)


def decor_factor(gs: GameState) -> float:
    d = gs.business.decor
    if d >= 95:
        return 1.05
    if d >= 75:
        return 1.0
    if d >= 50:
        return 0.9
    return 0.75


def addon_spend(gs: GameState) -> float:
    return upgrade_sum(gs, "addon")


def present_staff(gs: GameState) -> list[StaffMember]:
    return [s for s in gs.business.staff if s.present_today]


def staff_trait(s: StaffMember, key: str) -> float:
    return float(config.section("staff")["traits"].get(s.trait, {}).get(key, 0.0))


# --------------------------------------------------------------------------- demand

def traffic_multiplier(gs: GameState, hour: float, festival_mult: float = 1.0) -> float:
    curve = config.section("traffic_curve")["values"]
    h = int(hour) % 24
    frac = hour - int(hour)
    base = curve[h] * (1 - frac) + curve[(h + 1) % 24] * frac
    w = gs.world
    from .clock import weekday, season
    mult = base
    mult *= config.section("weekday_traffic")[weekday(w.day)]
    mult *= config.section("season_traffic")[season(w.day)]
    weather = config.section("weather")[w.weather]
    wmult = weather["traffic"]
    if owned(gs, "canopy") and wmult < 1.0:
        wmult = 1.0 - (1.0 - wmult) * 0.25
    if wmult < 1.0:
        # A gravel path means nobody wades through mud for soup.
        wmult = 1.0 - (1.0 - wmult) * (1.0 - upkeep.project_sum(gs, "rain"))
    if gs.business.tier >= 3:
        # Indoors, weather hurts far less.
        wmult = 1.0 - (1.0 - wmult) * 0.4
    mult *= wmult
    mult *= config.section("climates")[w.climate]["traffic"]
    mult *= festival_mult
    return mult


def appeal_factors(gs: GameState, hour: float, helpers: list[str]) -> dict[str, float]:
    b = gs.business
    t = tier_cfg(gs)
    f: dict[str, float] = {}
    f["base"] = t["appeal"]
    f["reputation"] = 0.55 + 0.9 * (b.reputation / 100.0)
    f["decor"] = decor_factor(gs)
    f["upkeep"] = upkeep.appeal_factor(gs)
    f["jobs"] = jobs.appeal_factor(gs)
    upg = upgrade_sum(gs, "appeal") + upkeep.project_sum(gs, "appeal")
    if hour >= 18.0:
        upg += upgrade_sum(gs, "evening_appeal") + upkeep.decor_sum(gs, "evening_appeal", "shop")
    f["upgrades"] = 1.0 + upg
    f["pot"] = 0.88 + 0.12 * (pot_warmth(gs) - 0.55) / 0.7
    rival = 1.0
    rv = gs.rival
    if rv.active:
        moves = config.section("rival")["moves"]
        if rv.move == "Advertising Blitz" and rv.move_days_left > 0:
            drain = moves["Advertising Blitz"]["appeal"]
            if rv.counter_today:
                drain *= 0.2
            rival += drain
        rival -= rv.renovation_drain
        if rv.cookoff_result == "lost":
            rival -= 0.08
    f["rival"] = max(0.4, rival)
    f["helpers"] = 1.0 + 0.07 * len(helpers) + (0.18 if "victoria" in helpers else 0.0)
    f["regulars"] = 1.0 + min(0.25, b.regulars / 400.0)
    lo, hi = price_range(gs)
    gap = (b.price - fair_price(gs)) / max(0.5, hi - lo)
    f["price"] = clamp(math.exp(-config.section("service")["price_elasticity"] * gap), 0.25, 1.4)
    return f


def total_appeal(factors: dict[str, float]) -> float:
    v = 1.0
    for x in factors.values():
        v *= x
    return v


# --------------------------------------------------------------------------- service

@dataclass
class TickResult:
    minute: int
    arrivals: int = 0
    served: int = 0
    left: int = 0
    revenue: float = 0.0
    tips: float = 0.0
    garnish: float = 0.0
    satisfaction: float = 0.0
    energy_used: float = 0.0
    golden: bool = False
    rep_delta: float = 0.0
    queue: int = 0
    seated: int = 0
    collapsed: bool = False


@dataclass
class ServiceSession:
    open_hour: float
    close_hour: float
    minute: int
    player_working: bool = True
    helpers: list[str] = field(default_factory=list)
    queue: list[int] = field(default_factory=list)  # counts by age in ticks
    dining: list[tuple[int, int]] = field(default_factory=list)  # (finish_minute, count)
    busy: dict[str, float] = field(default_factory=dict)  # who -> minutes still away from serving (on a job)
    dropin: dict = field(default_factory=dict)            # a friend who drops by to help: cid, start, end, arrived
    carry: float = 0.0
    hours_worked: float = 0.0
    served: int = 0
    turned_away: int = 0
    revenue: float = 0.0
    tips: float = 0.0
    garnished: float = 0.0
    ended: bool = False
    festival_mult: float = 1.0
    log: list[TickResult] = field(default_factory=list)

    @property
    def queue_len(self) -> int:
        return sum(self.queue)

    @property
    def seated(self) -> int:
        return sum(c for _, c in self.dining)


def throughput_per_hour(gs: GameState, session: ServiceSession, hour: float) -> tuple[float, float]:
    """Returns (meals per hour, average skill of the team)."""
    sv = config.section("service")
    rate = 0.0
    skills: list[float] = []
    if session.player_working:
        pr = sv["player_throughput"] * health.throughput_mult(gs)
        if gs.player.energy < sv["exhausted_energy"]:
            pr *= sv["exhausted_throughput_mult"]
        pr *= max(0.0, 1.0 - session.busy.get("player", 0.0) / 15.0)   # off wiping a table, not serving
        rate += pr
        skills.append(0.55)
    for s in present_staff(gs):
        r = sv["staff_base_throughput"] + sv["staff_skill_throughput"] * s.skill
        r *= 1.0 + staff_trait(s, "throughput")
        if hour >= 18.0:
            r *= 1.0 + staff_trait(s, "evening_throughput")
        if s.morale < 30:
            r *= 0.8
        r *= max(0.0, 1.0 - session.busy.get(s.uid, 0.0) / 15.0)
        rate += r
        skills.append(s.skill)
    for _ in session.helpers:
        rate += sv["partner_throughput"]
        skills.append(0.7)
    rate *= 1.0 + upgrade_sum(gs, "throughput") + upkeep.project_sum(gs, "throughput")
    rate *= jobs.throughput_factor(gs)   # no clean bowls, no soup
    avg = sum(skills) / len(skills) if skills else 0.3
    return rate, avg


def start_service(gs: GameState, open_hour: float, close_hour: float, player_working: bool,
                  helpers: list[str], festival_mult: float) -> ServiceSession:
    return ServiceSession(open_hour=open_hour, close_hour=close_hour, minute=int(open_hour * 60),
                          player_working=player_working, helpers=list(helpers), festival_mult=festival_mult)


def service_tick(gs: GameState, session: ServiceSession, rng: random.Random) -> TickResult:
    sv = config.section("service")
    tick_min = config.section("clock")["service_tick_minutes"]
    dt = tick_min / 60.0
    hour = session.minute / 60.0
    res = TickResult(minute=session.minute)
    b = gs.business
    t = tier_cfg(gs)

    # Customers finishing their meal free their seats.
    session.dining = [(fin, c) for fin, c in session.dining if fin > session.minute]

    factors = appeal_factors(gs, hour, session.helpers)
    appeal = total_appeal(factors)
    expected = t["traffic"] * traffic_multiplier(gs, hour, session.festival_mult) * appeal * dt
    expected += session.carry
    arrivals = _poisson(rng, expected)
    session.carry = 0.0
    res.arrivals = arrivals

    rate, avg_skill = throughput_per_hour(gs, session, hour)
    cap = rate * dt
    cap_int = int(cap)
    if rng.random() < cap - cap_int:
        cap_int += 1
    seats_free = max(0, seats(gs) - session.seated)

    # Age the queue and add new arrivals at age 0.
    session.queue = [arrivals] + session.queue
    to_serve = min(cap_int, seats_free, session.queue_len)
    served = 0
    # Serve oldest first.
    for i in range(len(session.queue) - 1, -1, -1):
        if to_serve <= 0:
            break
        take = min(session.queue[i], to_serve)
        session.queue[i] -= take
        to_serve -= take
        served += take
    # Anyone who has waited too long leaves.
    patience = sv["patience_ticks"] + (1 if "sarah" in session.helpers else 0)
    left = sum(session.queue[patience:])
    session.queue = session.queue[:patience]
    while session.queue and session.queue[-1] == 0:
        session.queue.pop()

    if served:
        dine_min = int(t["dine_hours"] * 60)
        session.dining.append((session.minute + dine_min, served))

    # Satisfaction of the people we fed.
    lo, hi = price_range(gs)
    hearth_n = clamp(gs.player.hearth / 100.0, 0, 1)
    quality = 0.3 + 0.45 * hearth_n + 0.25 * avg_skill
    quality += sum(staff_trait(s, "quality") for s in present_staff(gs))
    if gs.player.energy < sv["exhausted_energy"] and session.player_working:
        quality -= 0.1
    if not session.player_working:
        quality -= 0.08
    elif health.sick(gs):
        quality -= health.quality_penalty(gs)
    value = 0.55 + (fair_price(gs) - b.price) / max(0.5, hi - lo) * 1.1
    pressure = session.queue_len / max(1.0, cap)
    wait = 1.0 - clamp(pressure * 0.5, 0, 1)
    ambience = 0.3 + 0.35 * (b.decor / 100.0) + upgrade_sum(gs, "ambience")
    ambience += upkeep.project_sum(gs, "ambience") + upkeep.decor_sum(gs, "ambience", "shop") - upkeep.ambience_penalty(gs)
    ambience -= jobs.ambience_penalty(gs)
    from .clock import weather_ambience
    ambience += weather_ambience(gs.world.weather)
    if "clara" in session.helpers:
        ambience += 0.08
    sat = 100.0 * (0.42 * clamp(quality, 0, 1) + 0.25 * clamp(value, 0, 1)
                   + 0.18 * clamp(wait, 0, 1) + 0.15 * clamp(ambience, 0, 1))
    sat = clamp(sat, 0, 100)
    res.satisfaction = sat

    # Golden meals: when the pot is singing, some bowls are unforgettable.
    if served and gs.player.hearth >= 70 and session.player_working and rng.random() < 0.06 + (gs.player.hearth - 70) / 300:
        res.golden = True
        b.golden_meals += 1

    price_each = b.price + addon_spend(gs)
    sales_mult = 1.15 if "victoria" in session.helpers else 1.0
    revenue = round(served * price_each * sales_mult, 2)
    tip_pct = clamp((sat - 50.0) / 50.0, 0, 1) * sv["tip_ceiling"]
    tip_pct += sum(staff_trait(s, "tips") for s in present_staff(gs)) * 0.5
    tips = round(served * b.price * tip_pct * rng.uniform(0.6, 1.4), 2)
    if res.golden:
        tips += round(b.price * 2.0, 2)
    res.revenue, res.tips, res.served, res.left = revenue, tips, served, left

    income = revenue + tips
    garnish = 0.0
    if gs.loan.balance > 0 and income > 0:
        garnish = min(gs.loan.balance, round(income * t["garnish"], 2))
        gs.loan.balance = round(gs.loan.balance - garnish, 2)
    res.garnish = garnish
    gs.player.cash = round(gs.player.cash + income - garnish, 2)

    # Reputation drifts toward what you actually deliver.
    rep_before = b.reputation
    pull = sv["rep_pull_per_customer"] * served
    if not session.player_working:
        pull *= 0.6
    b.reputation += (sat - b.reputation) * min(0.5, pull)
    if res.golden:
        b.reputation += 0.3
    b.reputation -= sv["turned_away_rep"] * left
    b.reputation += sum(staff_trait(s, "rep") for s in present_staff(gs)) * dt
    b.reputation = clamp(b.reputation, 0, 100)
    res.rep_delta = b.reputation - rep_before

    # Regulars accumulate slowly from happy customers.
    if served and sat > 60:
        b.regulars += served * (sat - 60) / 400.0
    b.meals_total += served

    # Decor wears with use (Clara's flowers protect it).
    if "clara" not in session.helpers:
        b.decor = clamp(b.decor - sv["decor_wear_per_customer"] * served, 0, 100)

    # Energy: the work is in your hands, your feet, your back.
    if session.player_working:
        util = clamp(served / max(1.0, cap), 0, 1)
        n_staff = len(present_staff(gs))
        relief = 1.0 / (1.0 + sv["staff_energy_relief"] * n_staff + 0.15 * len(session.helpers))
        e = t["energy_per_hour"] * (0.6 + 0.5 * util) * relief * (1.0 + upgrade_sum(gs, "energy")) * dt
        e *= health.energy_mult(gs, gs.world.weather)
        if session.hours_worked >= sv["overtime_after_hours"]:
            e *= sv["overtime_energy_mult"]
        gs.player.energy = max(0.0, gs.player.energy - e)
        res.energy_used = e
        session.hours_worked += dt
        if gs.player.energy <= 0.0:
            res.collapsed = True

    for who in list(session.busy):
        session.busy[who] = max(0.0, session.busy[who] - tick_min)
        if session.busy[who] <= 0:
            del session.busy[who]
    session.served += served
    session.turned_away += left
    session.revenue += revenue
    session.tips += tips
    session.garnished += garnish
    res.queue = session.queue_len
    res.seated = session.seated
    session.minute += tick_min
    session.log.append(res)

    led = gs.ledger
    led.served += served
    led.turned_away += left
    led.satisfaction_sum += sat * served
    return res


def _poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    if lam > 30:
        return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def chore_hours(gs: GameState) -> float:
    base = tier_cfg(gs)["chore_hours"] + upgrade_sum(gs, "chores")
    n = len(present_staff(gs))
    base *= max(0.5, 1.0 - 0.25 * n)
    return max(0.25, round(base * 4) / 4)


# --------------------------------------------------------------------------- overnight

def overhead_lines(gs: GameState) -> list[LedgerLine]:
    t = tier_cfg(gs)
    climate = config.section("climates")[gs.world.climate]
    lines: list[LedgerLine] = []
    sarah_books = _sarah_keeps_books(gs)
    disc = 0.9 if sarah_books else 1.0
    if t["rent"]:
        lines.append(LedgerLine("Rent & permits", round(t["rent"] * disc, 2), t["name"]))
    if t["utilities"]:
        lines.append(LedgerLine("Utilities", round(t["utilities"] * climate["costs"] * disc, 2)))
    upkeep = upgrade_sum(gs, "upkeep")
    if upkeep:
        lines.append(LedgerLine("Upkeep", round(upkeep * climate["costs"] * disc, 2), f"{len(gs.business.upgrades)} fittings"))
    wages = 0.0
    for s in gs.business.staff:
        wages += s.wage * (1.0 + s.wage_bonus) * climate["wages"]
    if wages:
        lines.append(LedgerLine("Wages", round(wages, 2), f"{len(gs.business.staff)} staff"))
    housing = config.section("housing")[gs.player.housing]
    home_cost = housing["nightly"]
    if gs.player.housing == "cottage":
        if gs.business.tier >= 4:
            home_cost += housing["lifestyle_tier4"]
        from .people import spouse
        if spouse(gs):
            home_cost += housing["partner_household"]
    lines.append(LedgerLine("Household", round(home_cost, 2), housing["name"]))
    return lines


def _sarah_keeps_books(gs: GameState) -> bool:
    b = gs.bonds.get("sarah")
    return bool(b and b.stage in ("Partner", "Engaged", "Married"))


def loan_interest(gs: GameState) -> float:
    if gs.loan.balance <= 0:
        return 0.0
    rate = config.section("loans")["daily_interest"]
    if _sarah_keeps_books(gs):
        rate *= 0.5
    return round(gs.loan.balance * rate, 2)
