"""The Game: one object the UI and the test bots both drive.

Phases of a day:
    morning  -> planning (clock stopped at 06:00)
    service  -> the shop is open; advance with service_tick()
    free     -> evening / day off; every action costs clock time
    ended    -> an ending has been reached
Sleeping resolves the night and returns a NightReport.
"""
from __future__ import annotations

import json
import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

from . import business as biz
from . import clock, config, health, jobs, people, upkeep
from .scenes import ScenePlayer
from .serde import from_plain, to_plain
from .state import (Appointment, DayLedger, GameState, LedgerLine, Promise, StaffMember, FACETS)
from ..content import characters as chars

LOCATIONS: dict[str, dict[str, Any]] = {
    "home":      {"name": "Home", "open": (0, 26)},
    "shop":      {"name": "Your Shop", "open": (0, 26)},
    "tavern":    {"name": "The Copper Kettle", "open": (11, 25)},
    "market":    {"name": "Market Row", "open": (8, 20)},
    "archive":   {"name": "Hall of Records", "open": (9, 19.5)},
    "docks":     {"name": "Willowrun Docks", "open": (7, 21)},
    "riverside": {"name": "Willow Bridge", "open": (0, 26)},
    "hilltop":   {"name": "Lantern Hill", "open": (0, 26)},
    "bistro":    {"name": "Bistro Gourmet", "open": (10, 23.5), "flag": "rival_arrived"},
}

OUTDOORS = ("market", "docks", "riverside", "hilltop")

FACET_LABEL = {"trust": "Trust", "comfort": "Comfort", "spark": "Spark", "respect": "Respect", "friendship": "Bond"}


@dataclass
class Action:
    aid: str
    label: str
    desc: str = ""
    minutes: int = 0
    cash: float = 0.0
    energy: float = 0.0
    enabled: bool = True
    reason: str = ""
    icon: str = ""
    target: str = ""


@dataclass
class NightReport:
    day: int
    ledger: DayLedger
    overhead: list[LedgerLine]
    interest: float
    energy_before: float
    energy_after: float
    hearth_before: float
    hearth_after: float
    rep_before: float
    rep_after: float
    notes: list[str] = field(default_factory=list)
    reflection: str = ""
    cash_after: float = 0.0
    loan_after: float = 0.0
    weather_tomorrow: str = ""


class Game:
    def __init__(self, seed: Optional[int] = None, name: str = "Rin", look: int = 0, pronoun: str = "they") -> None:
        self.s = GameState()
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        self.rng = random.Random(self.seed)
        self.s.world.seed = self.seed
        p = config.section("player")
        pl = self.s.player
        pl.name, pl.look, pl.pronoun = name, look, pronoun
        pl.cash, pl.energy, pl.max_energy = p["starting_cash"], p["starting_energy"], p["max_energy"]
        pl.hearth = p["starting_hearth"]
        b = self.s.business
        b.reputation = p["starting_reputation"]
        b.price = 3.0
        for cid in chars.CHARACTERS:
            people.bond(self.s, cid)
        w = self.s.world
        w.weather = "Clear"
        w.tomorrow_weather = clock.roll_weather(self.rng, 2)
        w.climate = "Steady Times"
        w.open_hour = config.section("clock")["default_open"]
        w.close_hour = config.section("clock")["default_close"]
        self.session: Optional[biz.ServiceSession] = None
        self.scene_queue: deque[dict] = deque()
        self.toasts: deque[dict] = deque()
        self.last_report: Optional[NightReport] = None
        self.listeners: list[Any] = []
        self._begin_ledger()
        self._refresh_candidates(force=True)
        upkeep.ensure(self.s)
        from ..content import story
        self.queue_scene(story.prologue())

    # ================================================================ properties
    @property
    def day(self) -> int:
        return self.s.world.day

    @property
    def minute(self) -> int:
        return self.s.world.minute

    @property
    def hour(self) -> float:
        return self.s.world.minute / 60.0

    @property
    def phase(self) -> str:
        return self.s.world.phase

    @property
    def location(self) -> str:
        return self.s.world.location

    def shop_name(self) -> str:
        return config.tier(self.s.business.tier)["name"]

    # ================================================================ notifications
    def toast(self, text: str, kind: str = "info", icon: str = "") -> None:
        self.toasts.append({"text": text, "kind": kind, "icon": icon})

    def queue_scene(self, sc: Optional[dict], front: bool = False) -> None:
        if not sc:
            return
        if front:
            self.scene_queue.appendleft(sc)
        else:
            self.scene_queue.append(sc)

    def pop_scene(self) -> Optional[ScenePlayer]:
        if not self.scene_queue:
            return None
        sc = self.scene_queue.popleft()
        if sc.get("once_flag"):
            self.s.flags[sc["once_flag"]] = self.day
        return ScenePlayer(self, sc)

    # ================================================================ scene host API
    def render_text(self, text: str) -> str:
        pl = self.s.player
        pr = chars.PRONOUNS.get(pl.pronoun, chars.PRONOUNS["they"])
        partner = people.main_partner(self.s)
        ctx = {
            "name": pl.name, "they": pr["subj"], "them": pr["obj"], "their": pr["pos"],
            "They": pr["subj"].capitalize(), "Their": pr["pos"].capitalize(), "themself": pr["refl"],
            "shop": self.shop_name(), "day": self.day, "season": clock.season(self.day),
            "weekday": clock.weekday(self.day), "time": clock.fmt_time(self.minute),
            "partner": chars.get(partner).name if partner else "someone",
            "price": f"${self.s.business.price:.2f}",
            "rep": int(self.s.business.reputation), "cash": f"${self.s.player.cash:,.0f}",
            "rival": "Sebastian",
            "are": "are" if pl.pronoun == "they" else "is",
            "were": "were" if pl.pronoun == "they" else "was",
        }
        try:
            return text.format_map(_SafeDict(ctx))
        except (ValueError, IndexError):
            return text

    def check(self, cond: Optional[dict]) -> bool:
        if not cond:
            return True
        s = self.s
        for k, v in cond.items():
            if k == "flag":
                vals = v if isinstance(v, list) else [v]
                if not all(f in s.flags for f in vals):
                    return False
            elif k == "not_flag":
                vals = v if isinstance(v, list) else [v]
                if any(f in s.flags for f in vals):
                    return False
            elif k == "any_flag":
                if not any(f in s.flags for f in v):
                    return False
            elif k == "min_cash":
                if s.player.cash < v:
                    return False
            elif k == "max_cash":
                if s.player.cash > v:
                    return False
            elif k == "min_energy":
                if s.player.energy < v:
                    return False
            elif k == "min_rep":
                if s.business.reputation < v:
                    return False
            elif k == "max_rep":
                if s.business.reputation > v:
                    return False
            elif k == "min_hearth":
                if s.player.hearth < v:
                    return False
            elif k == "max_hearth":
                if s.player.hearth > v:
                    return False
            elif k == "tier_min":
                if s.business.tier < v:
                    return False
            elif k == "tier_max":
                if s.business.tier > v:
                    return False
            elif k == "min_day":
                if self.day < v:
                    return False
            elif k == "max_day":
                if self.day > v:
                    return False
            elif k == "housing":
                vals = v if isinstance(v, list) else [v]
                if s.player.housing not in vals:
                    return False
            elif k == "stage":
                cid, stages = v
                stages = stages if isinstance(stages, (list, tuple)) else [stages]
                if people.bond(s, cid).stage not in stages:
                    return False
            elif k == "not_stage":
                cid, stages = v
                stages = stages if isinstance(stages, (list, tuple)) else [stages]
                if people.bond(s, cid).stage in stages:
                    return False
            elif k == "affection":
                cid, lo = v
                if people.level(s, cid) < lo:
                    return False
            elif k == "max_affection":
                cid, hi = v
                if people.level(s, cid) > hi:
                    return False
            elif k == "facet":
                cid, facet, lo = v
                if getattr(people.bond(s, cid), facet) < lo:
                    return False
            elif k == "has_staff":
                if bool(s.business.staff) != bool(v):
                    return False
            elif k == "staff_present":
                if bool(biz.present_staff(s)) != bool(v):
                    return False
            elif k == "best_staff_skill":
                best = max((m.skill for m in biz.present_staff(s)), default=0.0)
                if best < v:
                    return False
            elif k == "rival_active":
                if (s.rival.active and not s.rival.resolved) != bool(v):
                    return False
            elif k == "weather":
                vals = v if isinstance(v, list) else [v]
                if s.world.weather not in vals:
                    return False
            elif k == "not_weather":
                vals = v if isinstance(v, list) else [v]
                if s.world.weather in vals:
                    return False
            elif k == "season":
                vals = v if isinstance(v, list) else [v]
                if clock.season(self.day) not in vals:
                    return False
            elif k == "weekday":
                vals = v if isinstance(v, list) else [v]
                if clock.weekday(self.day) not in vals:
                    return False
            elif k == "min_hour":
                if self.hour < v:
                    return False
            elif k == "max_hour":
                if self.hour > v:
                    return False
            elif k == "has_partner":
                if bool(people.romantic(s)) != bool(v):
                    return False
            elif k == "committed":
                if bool(people.committed(s)) != bool(v):
                    return False
            elif k == "married":
                if bool(people.spouse(s)) != bool(v):
                    return False
            elif k == "has_ring":
                if s.player.has_ring != bool(v):
                    return False
            elif k == "has_gift":
                if s.player.gifts.get(v, 0) <= 0:
                    return False
            elif k == "has_upgrade":
                if v not in s.business.upgrades:
                    return False
            elif k == "has_furniture":
                if v not in s.player.furniture:
                    return False
            elif k == "worked_hours_min":
                if s.ledger.hours_worked < v:
                    return False
            elif k == "chance":
                if self.rng.random() >= v:
                    return False
            elif k == "present":
                if people.where_is(s, v) != s.world.location:
                    return False
            elif k == "location":
                vals = v if isinstance(v, list) else [v]
                if s.world.location not in vals:
                    return False
            elif k == "dating_banned":
                if s.dating_banned != bool(v):
                    return False
            elif k == "kids_fed_min":
                if s.stats.kids_fed < v:
                    return False
            elif k == "friends_min":
                if len(people.close_friends(s)) < v:
                    return False
            elif k == "min_staff":
                if len(s.business.staff) < v:
                    return False
            elif k == "loan":
                if (s.loan.balance > 0) != bool(v):
                    return False
            elif k == "phase":
                if s.world.phase != v:
                    return False
            elif k == "cookoff":
                if s.rival.cookoff_result != v:
                    return False
            else:
                raise KeyError(f"Unknown condition '{k}'")
        return True

    def explain(self, cond: dict) -> str:
        parts = []
        for k, v in cond.items():
            if k == "min_cash":
                parts.append(f"Needs ${v:,.0f}")
            elif k == "min_energy":
                parts.append(f"Needs {v:.0f} energy")
            elif k == "min_rep":
                parts.append(f"Needs {v:.0f} standing")
            elif k == "min_hearth":
                parts.append(f"Needs {v:.0f} hearth")
            elif k == "staff_present":
                parts.append("Needs staff on shift")
            elif k == "best_staff_skill":
                parts.append(f"Needs a cook with skill {v:.1f}+")
            elif k == "tier_min":
                parts.append(f"Needs {config.tier(v)['short']}")
            elif k == "has_gift":
                parts.append(f"Needs {config.gift(v)['name']}")
            elif k == "has_ring":
                parts.append("Needs a ring")
            elif k == "housing":
                parts.append("Needs a home of your own")
            else:
                parts.append("Not possible right now")
        return " · ".join(parts)

    def apply_tone(self, focus: str, tone: str) -> list[str]:
        if not focus or focus not in chars.CHARACTERS:
            return []
        deltas = people.tone_deltas(self.s, focus, tone)
        b = people.bond(self.s, focus)
        factor = 1.0 if b.talks_today <= 1 else config.section("relationships")["repeat_talk_factor"]
        factor *= config.section("relationships")["tone_scale"]
        deltas = {k: v * factor for k, v in deltas.items()}
        applied = people.apply_facets(self.s, focus, deltas)
        self._social(focus, 1.0 * factor)
        return self._facet_summary(focus, applied)

    def _facet_summary(self, cid: str, applied: dict[str, float]) -> list[str]:
        out = []
        name = chars.get(cid).name
        for k, v in applied.items():
            if abs(v) >= 0.5:
                out.append(f"{'+' if v > 0 else '−'}{abs(v):.0f} {FACET_LABEL.get(k, k)} · {name}")
        return out

    def apply_effects(self, fx: dict, focus: str = "") -> list[str]:
        s = self.s
        out: list[str] = []
        for k, v in fx.items():
            if k == "cash":
                self._cash(v, "Misc" if v < 0 else "Gifts & windfalls", fx.get("cash_note", ""))
                out.append(f"{'+' if v > 0 else '−'}${abs(v):,.0f}")
            elif k == "cash_note":
                continue
            elif k == "energy":
                s.player.energy = people.clamp(s.player.energy + v, 0, s.player.max_energy)
                out.append(f"{'+' if v > 0 else '−'}{abs(v):.0f} Energy")
            elif k == "hearth":
                self.adjust_hearth(v)
                out.append(f"{'+' if v > 0 else '−'}{abs(v):.0f} Hearth")
            elif k == "rep":
                s.business.reputation = people.clamp(s.business.reputation + v)
                out.append(f"{'+' if v > 0 else '−'}{abs(v):.0f} Standing")
            elif k == "decor":
                s.business.decor = people.clamp(s.business.decor + v)
                out.append(f"{'+' if v > 0 else '−'}{abs(v):.0f}% Decor")
            elif k == "time":
                self._advance(int(v))
            elif k == "rel":
                for cid, deltas in v.items():
                    cid = focus if cid == "@" else cid
                    applied = people.apply_facets(s, cid, deltas)
                    out += self._facet_summary(cid, applied)
                    self._social(cid, 0.5)
            elif k == "bond":
                for cid, d in v.items():
                    cid = focus if cid == "@" else cid
                    applied = people.apply_facets(s, cid, {"friendship": d})
                    out += self._facet_summary(cid, applied)
            elif k == "hurt":
                for cid, d in v.items():
                    cid = focus if cid == "@" else cid
                    people.bond(s, cid).hurt = people.clamp(people.bond(s, cid).hurt + d)
            elif k == "flag":
                for f in (v if isinstance(v, list) else [v]):
                    s.flags[f] = self.day
            elif k == "unflag":
                for f in (v if isinstance(v, list) else [v]):
                    s.flags.pop(f, None)
            elif k == "memory":
                mems = v if isinstance(v, list) else [v]
                for m in mems:
                    cid = focus if m.get("cid", "@") == "@" else m["cid"]
                    people.add_memory(s, cid, self.render_text(m["text"]), m.get("feeling", "warm"),
                                      m.get("weight", 1.0), m.get("key", ""))
            elif k == "stage":
                for cid, st in v.items():
                    cid = focus if cid == "@" else cid
                    out += self.set_stage(cid, st)
            elif k == "appointment":
                out.append(self._make_appointment(v, focus))
            elif k == "promise":
                cid = focus if v.get("cid", "@") == "@" else v["cid"]
                s.promises.append(Promise(cid=cid, key=v["key"], text=self.render_text(v["text"]), due_day=self.day + v.get("due_in", 1)))
                out.append(f"Promise made: {self.render_text(v['text'])}")
            elif k == "gift":
                for gid, n in v.items():
                    s.player.gifts[gid] = max(0, s.player.gifts.get(gid, 0) + n)
                    if n > 0:
                        out.append(f"Received {config.gift(gid)['name']}")
            elif k == "staff_morale":
                for m in s.business.staff:
                    m.morale = people.clamp(m.morale + v)
                out.append(f"{'+' if v > 0 else '−'}{abs(v):.0f} Staff morale")
            elif k == "kids_fed":
                s.stats.kids_fed += v
            elif k == "met":
                for cid in (v if isinstance(v, list) else [v]):
                    people.bond(s, cid).met = True
                    people.refresh_stage(people.bond(s, cid))
            elif k == "rival_respect":
                s.rival.respect = people.clamp(s.rival.respect + v)
            elif k == "call":
                calls = v if isinstance(v, list) and v and isinstance(v[0], list) else [v]
                for c in calls:
                    name, *args = c if isinstance(c, list) else [c]
                    res = getattr(self, f"fx_{name}")(*args)
                    if res:
                        out += res if isinstance(res, list) else [res]
            elif k == "scene":
                from ..content import events
                self.queue_scene(events.build_by_id(self, v), front=True)
            elif k == "toast":
                self.toast(self.render_text(v), "story")
            elif k == "journal":
                s.journal.append(f"Day {self.day}: {self.render_text(v)}")
            else:
                raise KeyError(f"Unknown effect '{k}'")
        return out

    # ================================================================ low-level mutators
    def _cash(self, amount: float, category: str, note: str = "") -> None:
        if amount == 0:
            return
        self.s.player.cash = round(self.s.player.cash + amount, 2)
        if amount > 0:
            self.s.ledger.income.append(LedgerLine(category, round(amount, 2), note))
        else:
            self.s.ledger.expenses.append(LedgerLine(category, round(-amount, 2), note))

    def adjust_hearth(self, v: float) -> None:
        h = self.s.player.hearth
        if v > 0:
            # A full heart fills slowly; an empty one drains fast.
            v *= max(0.1, 1.05 - h / 100.0)
        self.s.player.hearth = people.clamp(h + v)

    def _social(self, cid: str, weight: float) -> None:
        """Time with people feeds the hearth, up to a daily cap."""
        s = self.s
        b = people.bond(s, cid)
        b.last_contact_day = self.day
        cap = config.section("hearth")["social_cap_per_day"]
        gain = min(max(0.0, cap - s.ledger.social_hearth), 1.6 * weight)
        if gain > 0:
            s.ledger.social_hearth += gain
            self.adjust_hearth(gain)
        s.ledger.social_contacts += 1

    def _advance(self, minutes: int) -> None:
        self.s.world.minute += int(minutes)

    def _begin_ledger(self) -> None:
        s = self.s
        s.ledger = DayLedger(day=self.day, rep_start=s.business.reputation, hearth_start=s.player.hearth)

    # ================================================================ morning / planning
    def plan_limits(self) -> tuple[float, float]:
        c = config.section("clock")
        lo = c["earliest_open"]
        if self.phase == "morning":
            # Morning chores push the opening back.
            lo = max(lo, math.ceil(self.minute / 15) / 4)
        return lo, c["latest_close"]

    def can_delegate(self) -> tuple[bool, str]:
        s = self.s
        if s.business.tier < 3:
            return False, "Only a shop can open without you."
        need = config.section("service")["solo_open_requires_staff_skill"]
        cooks = [m for m in biz.present_staff(s) if m.skill >= need]
        if not cooks:
            return False, f"Needs a cook on shift with skill {need:.1f}+."
        return True, ""

    def start_day(self, mode: str = "work", open_hour: Optional[float] = None, close_hour: Optional[float] = None) -> None:
        """mode: 'work' (you run service), 'delegate' (staff run it), 'off' (closed)."""
        assert self.phase == "morning", self.phase
        w = self.s.world
        lo, hi = self.plan_limits()
        oh = w.open_hour if open_hour is None else open_hour
        ch = w.close_hour if close_hour is None else close_hour
        oh = max(lo, min(oh, hi - 1))
        ch = max(oh + 1, min(ch, hi))
        w.open_hour, w.close_hour = oh, ch
        helpers = [cid for cid in people.committed(self.s) if people.helping_today(self.s, cid)]
        fest = clock.festival(self.day)
        fmult = fest["traffic"] if fest else 1.0
        if "prepped_specials" in self.s.flags:
            fmult *= 1.06
            self.s.flags.pop("prepped_specials", None)
        if mode == "work":
            slow = max(0.0, oh - max(7.0, self.hour))
            self.s.player.energy = min(self.s.player.max_energy, self.s.player.energy + 3.0 * slow)
            w.minute = int(oh * 60)
            w.phase = "service"
            w.location = "shop"
            self.session = biz.start_service(self.s, oh, ch, True, helpers, fmult)
            self._roll_dropin(self.session, helpers)
            for cid in helpers:
                people.bond(self.s, cid).last_contact_day = self.day
                self._social(cid, 1.0)
            self._maybe_morning_event()
        elif mode == "delegate":
            ok, why = self.can_delegate()
            if not ok:
                raise ValueError(why)
            sess = biz.start_service(self.s, oh, ch, False, helpers, fmult)
            while sess.minute < int(ch * 60):
                biz.service_tick(self.s, sess, self.rng)
            self._record_service(sess)
            self.s.business.jobs = [j for j in self.s.business.jobs if j.day < self.day]
            self.s.ledger.hours_open = ch - oh
            self.s.flags["delegated_today"] = self.day
            w.phase = "free"
            w.minute = 8 * 60
            w.location = "home"
            self.session = None
            self.toast(f"Your staff opened {self.shop_name()} without you. The day is yours.", "good", "key")
            self._maybe_morning_event()
        else:
            w.phase = "free"
            w.minute = 8 * 60
            w.location = "home"
            self.s.flags["closed_today"] = self.day
            self.toast("The shutters stay down today. The pot simmers quietly to itself.", "info", "moon")
            self._maybe_morning_event()

    # ================================================================ service
    def service_tick(self) -> biz.TickResult:
        assert self.phase == "service" and self.session
        sess = self.session
        res = biz.service_tick(self.s, sess, self.rng)
        self.s.world.minute = sess.minute
        self._tick_jobs(sess, res)
        self._tick_dropin(sess)
        if sess.player_working and health.works_outdoors(self.s) and self.s.world.weather in ("Rain", "Storm", "Snow"):
            led = self.s.ledger
            led.wet_hours += config.section("clock")["service_tick_minutes"] / 60.0
            if led.wet_hours >= config.section("health")["wet_hours"] and self.s.flags.get("got_wet") != self.day:
                self.s.flags["got_wet"] = self.day
                self.toast("You're soaked to the skin. Somewhere dry and warm tonight would be wise.", "bad", "rain")
        if res.golden and self.s.flags.get("golden_toast") != self.day:
            self.s.flags["golden_toast"] = self.day
            self.toast("The pot sang. Someone just had the best meal of their life.", "golden", "sparkle")
        if res.collapsed:
            self.end_service(collapsed=True)
            return res
        if sess.minute >= int(sess.close_hour * 60):
            self.end_service()
            return res
        self._maybe_service_moment()
        return res

    def run_service_to_close(self) -> None:
        while self.phase == "service":
            self.service_tick()
            if self.scene_queue:
                return

    def end_service(self, collapsed: bool = False) -> None:
        sess = self.session
        if not sess:
            return
        sess.ended = True
        self._record_service(sess)
        s = self.s
        s.ledger.hours_open = sess.hours_worked
        s.ledger.hours_worked = sess.hours_worked
        s.player.total_hours_worked += sess.hours_worked
        self.session = None
        s.world.phase = "free"
        s.world.location = "shop"
        if collapsed:
            self.toast("Your legs go out from under you between the pot and the counter.", "bad", "warning")
            self.fx_collapse()
            return
        s.world.minute = int(sess.minute)
        self._closing_jobs(s.ledger.hours_worked)

    def _record_service(self, sess: biz.ServiceSession) -> None:
        s = self.s
        if sess.revenue:
            s.ledger.income.append(LedgerLine("Meals", round(sess.revenue, 2), f"{sess.served} served"))
        if sess.tips:
            s.ledger.income.append(LedgerLine("Tips", round(sess.tips, 2)))
        if sess.garnished:
            s.ledger.expenses.append(LedgerLine("Loan repayment", round(sess.garnished, 2), "Garnished from sales"))

    # ================================================================ free time
    def can_travel(self, loc: str) -> tuple[bool, str]:
        if self.phase != "free":
            return False, "Not now."
        info = LOCATIONS[loc]
        if info.get("flag") and info["flag"] not in self.s.flags:
            return False, "Not yet."
        if loc == self.location:
            return False, "You're here."
        arrive = self.hour + config.section("clock")["travel_minutes"] / 60.0
        o, c = info["open"]
        if not (o <= arrive < c):
            return False, f"Closed ({clock.fmt_hour(o)}–{clock.fmt_hour(c % 24)})"
        return True, ""

    def travel(self, loc: str) -> None:
        ok, why = self.can_travel(loc)
        if not ok:
            raise ValueError(why)
        self._advance(config.section("clock")["travel_minutes"])
        self.s.world.location = loc
        self._on_arrive(loc)
        self._check_hard_bedtime()

    def _on_arrive(self, loc: str) -> None:
        s = self.s
        from ..content import story
        for ap in s.appointments:
            if ap.status == "pending" and ap.day == self.day and ap.location == loc and ap.hour - 0.75 <= self.hour <= ap.hour + 1.5:
                ap.status = "kept"
                s.stats.promises_kept += 1
                people.bond(s, ap.cid).date_day = self.day
                self.queue_scene(story.date_scene(self, ap.cid, loc, planned=True))
                return
        # Jealousy: two romantic partners in the same place at the same time.
        here = [cid for cid in people.romantic(s) if people.where_is(s, cid) == loc]
        if len(here) >= 2 and not s.dating_banned:
            self.queue_scene(story.scandal_scene(self, here, loc))
            return
        sc = story.arrival_scene(self, loc)
        if sc:
            self.queue_scene(sc)

    def _check_hard_bedtime(self) -> None:
        if self.phase == "free" and self.minute >= config.section("clock")["hard_bedtime"] * 60:
            self.toast("You fall asleep where you sit.", "bad", "moon")
            self.s.flags["fell_asleep_out"] = self.day

    def _spend(self, minutes: int, energy: float = 0.0, cash: float = 0.0, note: str = "") -> None:
        self._advance(minutes)
        if energy:
            self.s.player.energy = people.clamp(self.s.player.energy + energy, 0, self.s.player.max_energy)
        if cash:
            self._cash(cash, "Leisure" if cash < 0 else "Misc", note)
        if self.s.player.energy <= 0 and self.phase == "free":
            self.fx_collapse()
        self._check_hard_bedtime()

    def people_here(self) -> list[str]:
        if self.phase != "free":
            return []
        return [cid for cid in people.present_at(self.s, self.location) if cid not in ("quill", "pendleton")]

    def location_actions(self) -> list[Action]:
        s = self.s
        loc = self.location
        acts: list[Action] = []
        late = self.hour >= 24
        e = s.player.energy
        if loc == "home":
            hs = config.section("housing")[s.player.housing]
            bonus = sum(config.furniture(f)["home_hearth"] for f in s.player.furniture)
            acts.append(Action("rest", "Rest by the fire" if s.player.housing == "cottage" else "Rest a while",
                               "Feet up. An hour of nothing.", 60, 0, 8, icon="cup"))
            acts.append(Action("quiet_evening", "A quiet evening", "Read, cook for yourself, let the day go.",
                               120, 0, 6, icon="book",
                               enabled="quiet_evening" not in self._today_flags(),
                               reason="You've already had your quiet evening."))
            sp = people.spouse(s)
            if sp and people.where_is(s, sp) == "home":
                acts.append(Action("evening_with", f"Evening with {chars.get(sp).name}",
                                   "Supper, the fire, the same couch.", 120, -8, 4, icon="heart", target=sp,
                                   enabled="evening_with" not in self._today_flags(), reason="Already shared tonight."))
            if "telescope" in s.player.furniture:
                acts.append(Action("telescope", "The telescope", "The sky from your own window.", 60, 0, 0, icon="star",
                                   enabled=clock.daylight(self.minute, self.day) < 0.3 and s.world.weather in ("Clear",),
                                   reason="Needs a clear night."))
            acts.append(Action("journal", "Write in your journal", "Put the day into words.", 30, 0, 0, icon="quill",
                               enabled="journal" not in self._today_flags(), reason="Already written today."))
            acts.append(Action("sleep", "Go to sleep", f"{hs['name']}", 0, 0, 0, icon="moon"))
        elif loc == "shop":
            acts.append(Action("repaint", "Tidy & repaint", "Scrub, oil, touch up. Restores decor +30%.",
                               60, -15, -8, icon="brush", enabled=s.business.decor < 99 and e > 8,
                               reason="Looks fine already." if s.business.decor >= 99 else "Too tired."))
            acts.append(Action("prep", "Prep tomorrow's specials", "A head start: +6% trade tomorrow.",
                               60, 0, -6, icon="pot", enabled="prepped_specials" not in s.flags and e > 6,
                               reason="Already prepped." if "prepped_specials" in s.flags else "Too tired."))
            acts.append(Action("sit_pot", "Sit with the pot", "Listen to it simmer. It listens back.", 30, 0, 2, icon="flame",
                               enabled="sit_pot" not in self._today_flags(), reason="You've sat with it today."))
            if s.business.staff:
                acts.append(Action("thank_staff", "Thank your staff", "Stay late, share a bowl, say it out loud.",
                                   30, -2 * len(s.business.staff), 0, icon="hands",
                                   enabled="thank_staff" not in self._today_flags(), reason="Already done today."))
            if s.player.housing == "cot":
                acts.append(Action("sleep", "Sleep on the cot", "The canvas, the cart, the stars between.", 0, 0, 0, icon="moon"))
        elif loc == "tavern":
            round_cost = 6 + 6 * s.business.tier
            acts.append(Action("buy_round", "Buy a round for the house", f"Everyone's glass, on you. Standing and goodwill.",
                               30, -round_cost, -2, icon="mug",
                               enabled="buy_round" not in self._today_flags() and s.player.cash >= round_cost,
                               reason="Once a night is generous; twice is showing off." if "buy_round" in self._today_flags() else "Not enough cash."))
            acts.append(Action("gossip", "Listen to the gossip", "Garrick hears everything first.", 30, 0, -1, icon="ear",
                               enabled="gossip" not in self._today_flags(), reason="Nothing new tonight."))
            acts.append(Action("notice_board", "The notice board", "Workers looking for a kitchen.", 0, 0, 0, icon="board",
                               enabled=config.tier(s.business.tier)["max_staff"] > 0,
                               reason="You can't hire at a cart."))
            if s.player.housing == "cot":
                inn = config.section("housing")["inn_night"]
                if health.inn_tonight(s):
                    acts.append(Action("sleep", "Sleep upstairs", "A warm bed and a dry roof, just for tonight.", 0, 0, 0, icon="moon"))
                else:
                    acts.append(Action("inn_bed", "A bed for the night", f"${inn:.0f}. Sleep warm and dry upstairs, just tonight.",
                                       0, -inn, 0, icon="key", enabled=s.player.cash >= inn, reason="Not enough cash."))
            if s.player.housing == "cot" and s.business.tier >= 1:
                acts.append(Action("rent_room", "Rent the room upstairs",
                                   f"${config.section('housing')['room']['nightly']:.0f}/night. A real bed.", 0, 0, 0, icon="key"))
        elif loc == "market":
            acts.append(Action("shop_gifts", "Browse the stalls", "Gifts, trinkets, things people love.", 0, 0, 0, icon="bag"))
            if health.sick(s):
                hc = config.section("health")
                acts.append(Action("tonic", "Willow-bark tonic", "The herbalist's cure: bitter, and it works.", 10,
                                   -hc["tonic_cost"], hc["tonic_energy"], icon="cup",
                                   enabled="tonic" not in self._today_flags() and s.player.cash >= hc["tonic_cost"],
                                   reason="One dose a day." if "tonic" in self._today_flags() else "Not enough cash."))
            acts.append(Action("flowers_shop", "Fresh flowers for the shop", "+10% decor, brighter tables.", 15, -8, 0, icon="flower",
                               enabled="flowers_shop" not in self._today_flags() and s.business.decor < 100,
                               reason="The vases are full."))
        elif loc == "archive":
            acts.append(Action("read_records", "Read the founding records", "Oakhaven's oldest pages. The Great Hearth.", 60, 0, -3,
                               icon="book", enabled="read_records" not in self._today_flags(), reason="Your eyes need a rest."))
        elif loc == "docks":
            acts.append(Action("watch_barges", "Watch the barges", "Lanterns drifting downriver to the capital.", 30, 0, 2, icon="boat",
                               enabled="watch_barges" not in self._today_flags(), reason="You've watched enough boats for one day."))
        elif loc == "riverside":
            acts.append(Action("river_walk", "Walk along the river", "Willows, water, and nobody asking anything of you.",
                               60, 0, 4, icon="leaf", enabled="river_walk" not in self._today_flags(), reason="You've walked today."))
        elif loc == "hilltop":
            night = clock.daylight(self.minute, self.day) < 0.25
            acts.append(Action("stargaze", "Lie in the grass and look up", "The valley goes quiet under the stars.",
                               60, 0, 2, icon="star",
                               enabled=night and s.world.weather in ("Clear", "Cloudy") and "stargaze" not in self._today_flags(),
                               reason="Wait for a clear night." if not night or s.world.weather not in ("Clear", "Cloudy") else "Once is enough."))
            acts.append(Action("view", "Look out over Oakhaven", "Every light down there is somebody's evening.", 30, 0, 1, icon="eye",
                               enabled="view" not in self._today_flags(), reason="You've looked."))
        elif loc == "bistro":
            acts.append(Action("dine_bistro", "Dine at Bistro Gourmet", "Know your enemy. $40, and his food is... good.",
                               90, -40, 2, icon="plate", enabled=s.player.cash >= 40 and "dine_bistro" not in self._today_flags(),
                               reason="Not enough cash." if s.player.cash < 40 else "Once is research. Twice is a habit."))
        if late:
            for a in acts:
                if a.aid not in ("sleep",) and a.minutes >= 60:
                    a.enabled = False
                    a.reason = "It's too late for that."
        return acts

    def _today_flags(self) -> set[str]:
        return {k[6:] for k, v in self.s.flags.items() if k.startswith("today_") and v == self.day}

    def _mark_today(self, aid: str) -> None:
        self.s.flags["today_" + aid] = self.day

    def do_action(self, aid: str, target: str = "") -> list[str]:
        acts = {a.aid: a for a in self.location_actions()}
        if aid not in acts:
            raise ValueError(f"Action {aid} not available here")
        a = acts[aid]
        if not a.enabled:
            raise ValueError(a.reason)
        s = self.s
        from ..content import story
        out: list[str] = []
        if aid == "sleep":
            return []
        self._spend(a.minutes, a.energy, a.cash, a.label)
        if aid in ("quiet_evening", "journal", "sit_pot", "buy_round", "gossip", "flowers_shop", "read_records",
                   "watch_barges", "river_walk", "stargaze", "view", "dine_bistro", "evening_with", "thank_staff", "tonic"):
            self._mark_today(aid)
        if aid == "rest":
            self.adjust_hearth(0.5)
            out.append("+8 Energy")
        elif aid == "tonic":
            s.player.sick_days = max(0, s.player.sick_days - 1)
            out.append("The fever loosens its grip" if s.player.sick_days else "The fever breaks")
        elif aid == "quiet_evening":
            hs = config.section("housing")[s.player.housing]
            gain = hs["home_evening_hearth"] + sum(config.furniture(f)["home_hearth"] for f in s.player.furniture)
            if s.player.housing != "cot":
                gain += upkeep.decor_sum(s, "hearth", "home")
            self.adjust_hearth(gain)
            out += [f"+{gain:.0f} Hearth", "+6 Energy"]
            self.queue_scene(story.home_moment(self))
        elif aid == "evening_with":
            sp = a.target
            deltas = {"comfort": 4, "trust": 2, "spark": 2}
            applied = people.apply_facets(s, sp, deltas)
            self._social(sp, 2.0)
            self.adjust_hearth(3)
            out += self._facet_summary(sp, applied) + ["+3 Hearth"]
            self.queue_scene(story.spouse_evening(self, sp))
        elif aid == "telescope":
            self.adjust_hearth(3)
            out.append("+3 Hearth")
            self.queue_scene(story.stargaze_scene(self, at_home=True))
        elif aid == "journal":
            self.adjust_hearth(1)
            out.append("+1 Hearth")
            self.queue_scene(story.journal_scene(self))
        elif aid == "repaint":
            s.business.decor = min(100.0, s.business.decor + 30)
            out.append("+30% Decor")
        elif aid == "prep":
            s.flags["prepped_specials"] = self.day
            out.append("Tomorrow: +6% trade")
        elif aid == "sit_pot":
            self.adjust_hearth(1)
            self.queue_scene(story.pot_scene(self))
        elif aid == "thank_staff":
            for m in s.business.staff:
                m.morale = min(100.0, m.morale + 12)
                m.thanked_day = self.day
            self.adjust_hearth(1)
            out += ["+12 Staff morale", "+1 Hearth"]
        elif aid == "buy_round":
            s.business.reputation = min(100.0, s.business.reputation + 1.5)
            for cid in self.people_here():
                people.apply_facets(s, cid, {"friendship": 2} if not people.is_romanceable(cid) else {"comfort": 1, "respect": 1})
                self._social(cid, 0.5)
            out += ["+1.5 Standing"]
            self.queue_scene(story.buy_round_scene(self))
        elif aid == "gossip":
            self.queue_scene(story.gossip_scene(self))
        elif aid == "rent_room":
            out += self.rent_room()
        elif aid == "inn_bed":
            s.flags["inn_night"] = self.day
            out.append("Garrick hands you a key for the night")
        elif aid == "flowers_shop":
            s.business.decor = min(100.0, s.business.decor + 10)
            out.append("+10% Decor")
        elif aid == "read_records":
            self.queue_scene(story.records_scene(self))
        elif aid == "watch_barges":
            self.adjust_hearth(1)
            out.append("+1 Hearth")
            self.queue_scene(story.ambient_scene(self, "docks"))
        elif aid == "river_walk":
            self.adjust_hearth(2)
            out += ["+2 Hearth", "+4 Energy"]
            self.queue_scene(story.ambient_scene(self, "riverside"))
        elif aid == "stargaze":
            gain = config.section("hearth")["stargazing"]
            self.adjust_hearth(gain)
            out.append(f"+{gain:.0f} Hearth")
            self.queue_scene(story.stargaze_scene(self, at_home=False))
        elif aid == "view":
            self.adjust_hearth(1)
            out.append("+1 Hearth")
            self.queue_scene(story.ambient_scene(self, "hilltop"))
        elif aid == "dine_bistro":
            s.flags["scouted_bistro"] = self.day
            self.queue_scene(story.bistro_dinner(self))
        return out

    # ---------------------------------------------------------------- upkeep: tidying and projects
    def at_business(self) -> bool:
        """Standing where you work (the cot sleeper wakes up at the cart)."""
        return self.location == "shop" or (self.location == "home" and self.s.player.housing == "cot")

    def upkeep_actions(self) -> list[Action]:
        s = self.s
        if self.phase not in ("morning", "free") or not self.at_business():
            return []
        out: list[Action] = []
        e = s.player.energy
        late = self.hour >= 24
        mins, en = self.cleanup_cost()
        if mins:
            out.append(Action("cleanup", "Clean up everything", self._cleanup_desc(), mins, 0, -en, icon="broom",
                              enabled=e > min(en, 6) + 1 and not late,
                              reason="Too tired." if e <= min(en, 6) + 1 else "It's too late for that."))
        for p in upkeep.projects_here(s):
            if p["id"] in s.business.projects:
                continue
            ok = s.player.cash >= p["cost"] and e > p["energy"] + 1 and not late
            why = ("Not enough cash." if s.player.cash < p["cost"] else "Too tired." if e <= p["energy"] + 1
                   else "It's too late for that.")
            out.append(Action(f"project:{p['id']}", p["name"], p["desc"], p["minutes"], -float(p["cost"]), -float(p["energy"]),
                              icon=p.get("icon", "hammer"), enabled=ok, reason="" if ok else why))
        return out

    # ---------------------------------------------------------------- jobs: spills, crumbs, bowls, mud, bins
    def _staff_free(self, sess) -> list:
        return [m for m in biz.present_staff(self.s) if m.uid not in sess.busy]

    def _tick_jobs(self, sess, res) -> None:
        s = self.s
        for j in jobs.finish_due(s, sess.minute):
            pass
        new = jobs.spawn(s, self.rng, res.served, res.arrivals)
        if new and s.flags.get("jobs_hint") is None:
            s.flags["jobs_hint"] = self.day
            self.toast("Somebody's spilled their soup. Click the mess to deal with it yourself, or send a helper. "
                       "While you're wiping tables, nobody's serving.", "info", "broom")
        # Staff pick up jobs when the queue lets them; so do friends who've dropped by to help.
        waiting = jobs.open_jobs(s)
        q = sess.queue_len
        for m in self._staff_free(sess):
            if not waiting:
                break
            if q <= config.section("jobs")["staff_auto_queue"] or len(waiting) >= 4:
                self._start_job(sess, waiting.pop(0), m.uid)
        dropin = sess.dropin.get("cid") if sess.dropin.get("arrived") and not sess.dropin.get("gone") else None
        if dropin in ("clara", "sarah") and dropin not in sess.busy:
            kinds = ("spill", "crumbs", "bins", "mud") if dropin == "clara" else ("dishes", "closing")
            pick = next((j for j in jobs.open_jobs(s) if j.kind in kinds), None)
            if pick:
                self._start_job(sess, pick, dropin)

    def _start_job(self, sess, j, who: str) -> None:
        mins = jobs.minutes(j)
        j.who = who
        j.done_at = (sess.minute if sess else self.minute) + mins
        if sess:
            sess.busy[who] = sess.busy.get(who, 0.0) + mins

    def job_options(self, uid: int) -> list[tuple[str, str, bool, str]]:
        """(who, label, enabled, reason) for a job: do it yourself, or send someone."""
        j = next((x for x in self.s.business.jobs if x.uid == uid), None)
        if not j or j.who:
            return []
        mins, en = jobs.minutes(j), jobs.energy(j)
        out = []
        alone = not biz.present_staff(self.s) and not (self.session and self.session.helpers)
        warn = " · nobody serves meanwhile" if (self.phase == "service" and alone) else ""
        busy = self.session.busy.get("player", 0) > 0 if self.session else False
        out.append(("player", f"{jobs.kind(j.kind)['verb']} yourself ({mins} min, -{en:.0f} energy){warn}",
                    self.s.player.energy > en + 1 and not busy, "Too tired." if self.s.player.energy <= en + 1 else "You're busy."))
        if self.phase == "service" and self.session:
            for m in biz.present_staff(self.s):
                free = m.uid not in self.session.busy
                out.append((m.uid, f"Send {m.name} ({mins} min)", free, f"{m.name} is busy."))
        return out

    def assign_job(self, uid: int, who: str = "player") -> list[str]:
        s = self.s
        j = next((x for x in s.business.jobs if x.uid == uid), None)
        if not j or j.who:
            raise ValueError("Someone's already on it.")
        if self.phase not in ("morning", "free", "service") or not self.at_business():
            raise ValueError("You'd have to be there.")
        mins, en = jobs.minutes(j), jobs.energy(j)
        if who == "player":
            if s.player.energy <= en + 1:
                raise ValueError("Too tired.")
            if self.phase == "service" and self.session:
                if self.session.busy.get("player", 0) > 0:
                    raise ValueError("You're already busy.")
                s.player.energy = max(0.0, s.player.energy - en * health.energy_mult(s))
                self._start_job(self.session, j, "player")
                return [f"{jobs.kind(j.kind)['verb']} · {mins} min · -{en:.0f} energy"]
            self._spend(mins, -en)
            s.business.jobs.remove(j)
            return [f"{jobs.kind(j.kind)['verb']} · {mins} min · -{en:.0f} energy"]
        if self.phase != "service" or not self.session:
            raise ValueError("Your staff have gone home.")
        m = next((x for x in biz.present_staff(s) if x.uid == who), None)
        if not m or who in self.session.busy:
            raise ValueError("They're busy.")
        self._start_job(self.session, j, who)
        return [f"{m.name}: {jobs.kind(j.kind)['verb'].lower()}"]

    def _closing_jobs(self, worked: float) -> None:
        """Closing time: the washing-up joins whatever jobs are left. Staff on shift stay and share it."""
        s = self.s
        if worked < 0.5:
            return
        chores = biz.chore_hours(s)
        mins = chores * 60
        en = chores * config.section("service")["chore_energy_per_hour"]
        staff = biz.present_staff(s)
        if staff:
            share = max(0.2, 1.0 - config.section("jobs")["staff_close_share"] * len(staff))
            mins, en = mins * share, en * share
            handled = [j for j in s.business.jobs if not j.who][:3 * len(staff)]
            s.business.jobs = [j for j in s.business.jobs if j not in handled]
            names = ", ".join(m.name for m in staff)
            if handled:
                self.toast(f"{names} stayed on to clear {len(handled)} job{'s' if len(handled) > 1 else ''}.", "good", "hands")
        for j in s.business.jobs:
            j.who, j.done_at = "", -1
        jobs.add(s, "closing", self.rng, minutes_=int(round(mins / 5) * 5) or 10, energy_=round(en, 1))
        m_, e_ = self.cleanup_cost()
        self.toast(f"Closed. The washing-up and the mess are waiting: about {m_ // 60}h{m_ % 60:02d} and {e_:.0f} energy to "
                   f"clean up. Leave it and it'll still be there in the morning.", "info", "broom")

    def cleanup_cost(self) -> tuple[int, float]:
        s = self.s
        m, e = jobs.total_cost(s, [j for j in s.business.jobs if not j.who])
        for sid, kind in upkeep.dirty_sites(s):
            info = upkeep.kind_info(kind)
            m += info["minutes"]
            e += info["energy"]
        return int(m), round(e, 1)

    def _cleanup_desc(self) -> str:
        s = self.s
        parts = {}
        for j in s.business.jobs:
            if not j.who:
                parts[jobs.label(j)] = parts.get(jobs.label(j), 0) + 1
        for sid, kind in upkeep.dirty_sites(s):
            n = upkeep.kind_info(kind)["name"]
            parts[n] = parts.get(n, 0) + 1
        return ", ".join(f"{k.lower()}{f' ×{v}' if v > 1 else ''}" for k, v in parts.items())

    def cleanup(self) -> list[str]:
        """The one big clean: every job and every bit of mess, as far as your energy goes."""
        s = self.s
        if self.phase not in ("morning", "free") or not self.at_business():
            raise ValueError("You'd have to be there.")
        if self.hour >= 24:
            raise ValueError("It's too late for that.")
        todo = [("job", j) for j in s.business.jobs if not j.who] + [("site", x) for x in upkeep.dirty_sites(s)]
        if not todo:
            raise ValueError("Nothing to clean.")
        done, mins_t, en_t = 0, 0, 0.0
        for kind_, item in todo:
            if kind_ == "job":
                m, e = jobs.minutes(item), jobs.energy(item)
            else:
                info = upkeep.kind_info(item[1])
                m, e = info["minutes"], info["energy"]
            if s.player.energy - e <= 2:
                break
            self._spend(m, -e)
            mins_t += m
            en_t += e
            done += 1
            if kind_ == "job":
                s.business.jobs.remove(item)
            else:
                s.business.mess[item[0]] = 0.0
        if not done:
            raise ValueError("Too tired.")
        left = len(todo) - done
        out = [f"Cleaned up · {mins_t // 60}h{mins_t % 60:02d} · -{en_t:.0f} energy"]
        if left:
            out.append(f"{left} left: you ran out of energy")
        elif self.s.flags.get("spotless_toast") != self.day:
            self.s.flags["spotless_toast"] = self.day
            self.toast("The place is spotless. People notice that kind of thing, even when they don't know they do.",
                       "good", "sparkle")
        return out

    # ---------------------------------------------------------------- friends who drop by to help
    def _roll_dropin(self, sess, helpers: list[str]) -> None:
        s = self.s
        dc = config.section("dropins")
        cands = []
        for cid in ("clara", "sarah", "victoria"):
            b = people.bond(s, cid)
            if not b.met or cid in helpers or b.hurt >= 40:
                continue
            p = dc["chance"].get(b.stage, 0.0)
            if p <= 0 or self.day - s.business.last_dropin.get(cid, -99) < dc["cooldown_days"]:
                continue
            cands.append((cid, p))
        self.rng.shuffle(cands)
        span = sess.close_hour - sess.open_hour
        for cid, p in cands:
            if span >= 3 and self.rng.random() < p:
                lo, hi = dc["hours"]
                length = self.rng.uniform(lo, hi)
                start = self.rng.uniform(sess.open_hour + 0.5, max(sess.open_hour + 0.6, sess.close_hour - length))
                sess.dropin = {"cid": cid, "start": int(start * 60), "end": int(min(sess.close_hour, start + length) * 60)}
                s.business.last_dropin[cid] = self.day
                return

    def _tick_dropin(self, sess) -> None:
        d = sess.dropin
        if not d:
            return
        from ..content import helpers as helping
        cid = d["cid"]
        if not d.get("arrived") and sess.minute >= d["start"]:
            d["arrived"] = True
            if cid not in sess.helpers:
                sess.helpers.append(cid)
            self.queue_scene(helping.arrive_scene(self, cid))
        elif d.get("arrived") and not d.get("gone") and sess.minute >= d["end"]:
            d["gone"] = True
            if cid in sess.helpers and cid not in [c for c in people.committed(self.s) if people.helping_today(self.s, c)]:
                sess.helpers.remove(cid)
            people.apply_facets(self.s, cid, {"comfort": 2, "trust": 2} if cid != "victoria" else {"respect": 2, "trust": 2})
            self._social(cid, 1.0)
            people.add_memory(self.s, cid, "Helped out at the shop for an afternoon.", "warm", 1.5, key=f"helped_{self.day}")
            self.toast(helping.leave_line(self, cid), "love", "heart")

    def tend(self, target: str) -> list[str]:
        """Deal with a kind of mess ("weeds") or one spot of it ("street_weeds_a")."""
        s = self.s
        if self.phase not in ("morning", "free") or not self.at_business():
            raise ValueError("You'd have to be there.")
        kinds = config.section("upkeep")["kinds"]
        dirty = upkeep.dirty_sites(s)
        sids = [sid for sid, k in dirty if (k == target if target in kinds else sid == target)]
        if not sids:
            raise ValueError("Nothing to do there.")
        kind = next(k for sid, k in dirty if sid == sids[0])
        info = upkeep.kind_info(kind)
        mins, en = info["minutes"] * len(sids), info["energy"] * len(sids)
        if s.player.energy <= en + 1:
            raise ValueError("Too tired.")
        if self.hour >= 24:
            raise ValueError("It's too late for that.")
        self._spend(mins, -en)
        for sid in sids:
            s.business.mess[sid] = 0.0
        out = [f"{info['verb']} · {mins} min · −{en} energy"]
        if not upkeep.dirty_sites(s):
            out.append("Spotless")
            if self.s.flags.get("spotless_toast") != self.day:
                self.s.flags["spotless_toast"] = self.day
                self.toast("The place is spotless. People notice that kind of thing, even when they don't know they do.",
                           "good", "sparkle")
        return out

    def do_project(self, pid: str) -> list[str]:
        s = self.s
        acts = {a.aid: a for a in self.upkeep_actions()}
        a = acts.get(f"project:{pid}")
        if a is None:
            raise ValueError("Not here.")
        if not a.enabled:
            raise ValueError(a.reason)
        p = upkeep.project(pid)
        if p["cost"]:
            self._cash(-float(p["cost"]), "Fittings", p["name"])
        self._spend(p["minutes"], -float(p["energy"]))
        s.business.projects.append(pid)
        self.adjust_hearth(1.0)
        self.toast(f"Done: {p['name'].lower()}. You stand back and look at it for a long moment.", "good", p.get("icon", "hammer"))
        return [p["name"], "+1 Hearth"]

    # ---------------------------------------------------------------- decor and layout
    def decor_catalog(self, where: str) -> list[dict]:
        s = self.s
        items = s.business.decor_items if where == "shop" else s.player.decor_items
        cap = config.section("decor_caps")["max_items"]
        out = []
        for d in config.decor_list():
            if d["where"] not in (where, "both"):
                continue
            it = dict(d)
            it["owned"] = sum(1 for i in items if i.split("#")[0] == d["id"])
            it["affordable"] = s.player.cash >= d["cost"]
            it["full"] = len(items) >= cap
            out.append(it)
        return out

    def buy_decor(self, did: str, where: str) -> list[str]:
        s = self.s
        d = config.decor(did)
        if d["where"] not in (where, "both"):
            raise ValueError("That doesn't belong there.")
        if where == "home" and s.player.housing == "cot":
            raise ValueError("A cot under the stars has no room for that.")
        items = s.business.decor_items if where == "shop" else s.player.decor_items
        if len(items) >= config.section("decor_caps")["max_items"]:
            raise ValueError("There's no more room.")
        if s.player.cash < d["cost"]:
            raise ValueError("Not enough cash.")
        n = 1 + max([int(i.split("#")[1]) for i in items if i.split("#")[0] == did] or [0])
        items.append(f"{did}#{n}")
        self._cash(-float(d["cost"]), "Fittings" if where == "shop" else "Home", d["name"])
        if where == "home":
            self.adjust_hearth(0.5)
        return [f"{d['name']} delivered", "Arrange it where you like"]

    def sell_decor(self, inst: str, where: str) -> list[str]:
        s = self.s
        items = s.business.decor_items if where == "shop" else s.player.decor_items
        if inst not in items:
            raise ValueError("You don't have that.")
        d = config.decor(inst.split("#")[0])
        items.remove(inst)
        for lay in s.layouts.values():
            lay.pop(f"decor:{inst}", None)
        back = round(d["cost"] * 0.5, 2)
        self._cash(back, "Misc", f"Sold {d['name']}")
        return [f"Sold the {d['name'].lower()} for ${back:.0f}"]

    def set_layout(self, sid: str, key: str, pos: list) -> None:
        self.s.layouts.setdefault(sid, {})[key] = [float(pos[0]), float(pos[1]), float(int(pos[2]) % 4)]

    def reset_layout(self, sid: str) -> None:
        self.s.layouts.pop(sid, None)

    def can_arrange(self) -> bool:
        return self.phase in ("morning", "free") and (self.at_business() or self.location == "home")

    # ---------------------------------------------------------------- people actions
    def person_actions(self, cid: str) -> list[Action]:
        s = self.s
        b = people.bond(s, cid)
        c = chars.get(cid)
        acts: list[Action] = []
        rel = config.section("relationships")
        acts.append(Action("talk", "Talk", "Spend some time together.", rel["talk_minutes"], icon="speech", target=cid,
                           enabled=b.talks_today < 3, reason="You've talked plenty today."))
        if self.location == "tavern" and cid not in ("lily",):
            acts.append(Action("drink", "Buy a drink", f"${rel['drink_cost']:.0f}. Sit a while.", rel["drink_minutes"],
                               -rel["drink_cost"], icon="mug", target=cid,
                               enabled=b.drink_day != self.day and s.player.cash >= rel["drink_cost"],
                               reason="One drink is company; two is a habit." if b.drink_day == self.day else "Not enough cash."))
        has_any_gift = any(n > 0 for n in s.player.gifts.values())
        acts.append(Action("gift", "Give a gift", "Something chosen with them in mind.", rel["gift_minutes"], icon="gift",
                           target=cid, enabled=has_any_gift and b.gift_day != self.day,
                           reason="You have nothing to give." if not has_any_gift else "One gift a day."))
        if c.romanceable and b.stage in people.ROMANTIC_STAGES:
            ok = self.hour <= 21.5 and s.player.energy >= 12 and b.date_day != self.day
            why = ("You've already had tonight together." if b.date_day == self.day
                   else "Too late tonight." if self.hour > 21.5 else "Too tired.")
            acts.append(Action("date", "Go on a date", "A whole evening, together.", 170, icon="heart", target=cid,
                               enabled=ok, reason="" if ok else why))
        if c.romanceable and b.stage in ("Friend", "Close") + people.ROMANTIC_STAGES and not s.dating_banned:
            pending = any(ap.cid == cid and ap.status == "pending" for ap in s.appointments)
            acts.append(Action("plan", "Make plans", "Pick an evening and a place.", 0, icon="calendar", target=cid,
                               enabled=not pending, reason="You already have plans."))
        if c.romanceable and b.stage == "Engaged" and "wedding_ready" in s.flags:
            pass
        if c.romanceable and b.stage == "Partner" and s.player.has_ring and s.player.housing == "cottage" \
                and people.level(s, cid) >= rel["engage_affection_required"]:
            acts.append(Action("propose", "Propose", "The ring has been in your pocket for days.", 30, icon="ring", target=cid))
        return acts

    def talk(self, cid: str) -> ScenePlayer:
        from ..content import dialogue
        s = self.s
        b = people.bond(s, cid)
        b.talks_today += 1
        b.met = True
        self._advance(config.section("relationships")["talk_minutes"])
        sc = dialogue.build_talk(self, cid)
        self._social(cid, 0.6)
        self._check_jealousy(cid, "talk")
        self._check_hard_bedtime()
        return ScenePlayer(self, sc)

    def buy_drink(self, cid: str) -> ScenePlayer:
        from ..content import dialogue
        rel = config.section("relationships")
        b = people.bond(self.s, cid)
        b.drink_day = self.day
        self._spend(rel["drink_minutes"], 0, -rel["drink_cost"], f"Drink with {chars.get(cid).name}")
        deltas = {"comfort": 2, "spark": 1} if people.is_romanceable(cid) else {"friendship": 3}
        applied = people.apply_facets(self.s, cid, deltas)
        self._social(cid, 1.0)
        self._check_jealousy(cid, "drink")
        sc = dialogue.drink_scene(self, cid, self._facet_summary(cid, applied))
        return ScenePlayer(self, sc)

    def give_gift(self, cid: str, gid: str) -> ScenePlayer:
        from ..content import dialogue
        s = self.s
        if s.player.gifts.get(gid, 0) <= 0:
            raise ValueError("You don't have that.")
        b = people.bond(s, cid)
        s.player.gifts[gid] -= 1
        b.gift_day = self.day
        s.stats.gifts_given += 1
        self._advance(config.section("relationships")["gift_minutes"])
        c = chars.get(cid)
        if gid in c.loves:
            verdict, deltas = "love", {"spark": 4, "comfort": 3, "trust": 1}
        elif gid in c.likes:
            verdict, deltas = "like", {"spark": 2, "comfort": 2}
        elif gid in c.dislikes:
            verdict, deltas = "dislike", {"comfort": -3}
        else:
            verdict, deltas = "neutral", {"comfort": 1}
        if not c.romanceable:
            deltas = {"friendship": sum(deltas.values()) * 0.8}
        applied = people.apply_facets(s, cid, deltas)
        self._social(cid, 1.0)
        if verdict in ("love", "like"):
            people.add_memory(s, cid, f"You gave me {config.gift(gid)['name'].lower()}.",
                              "joy" if verdict == "love" else "warm", 1.5 if verdict == "love" else 1.0, key=f"gift_{gid}")
        self._check_jealousy(cid, "gift")
        sc = dialogue.gift_scene(self, cid, gid, verdict, self._facet_summary(cid, applied))
        return ScenePlayer(self, sc)

    def go_on_date(self, cid: str) -> ScenePlayer:
        from ..content import story
        people.bond(self.s, cid).date_day = self.day
        self._check_jealousy(cid, "date")
        sc = story.date_scene(self, cid, self.location, planned=False)
        return ScenePlayer(self, sc)

    def plan_options(self, cid: str) -> list[dict]:
        """Concrete appointment offers: day, hour, place."""
        from ..content import story
        return story.plan_offers(self, cid)

    def make_plans(self, cid: str, offer: dict) -> list[str]:
        return [self._make_appointment(offer, cid)]

    def _make_appointment(self, v: dict, focus: str) -> str:
        cid = focus if v.get("cid", "@") == "@" else v["cid"]
        day = self.day + v.get("in_days", 1)
        if "weekday" in v:
            target = v["weekday"]
            d = self.day + 1
            while clock.weekday(d) != target:
                d += 1
            day = d
        ap = Appointment(cid=cid, day=day, hour=float(v.get("hour", 19.0)), location=v.get("location", "riverside"),
                         kind=v.get("kind", "date"), note=self.render_text(v.get("note", "")))
        self.s.appointments.append(ap)
        where = LOCATIONS[ap.location]["name"]
        return f"Plans: {chars.get(cid).name}, {clock.weekday(day)} {clock.fmt_hour(ap.hour)} at {where}"

    def propose(self, cid: str) -> ScenePlayer:
        from ..content import story
        return ScenePlayer(self, story.proposal_scene(self, cid))

    def _check_jealousy(self, cid: str, kind: str) -> None:
        """Being warm with one person in front of a partner has a cost."""
        s = self.s
        if not people.is_romanceable(cid):
            return
        witnesses = people.is_jealousy_witness(s, cid, self.location) if self.phase == "free" else []
        if not witnesses:
            return
        from ..content import story
        target_romantic = people.bond(s, cid).stage in people.ROMANTIC_STAGES
        if target_romantic:
            # Two partners, one room: the scandal.
            self.queue_scene(story.scandal_scene(self, [cid] + witnesses, self.location), front=True)
            return
        if kind in ("talk",) and people.level(s, cid) < 30:
            return
        for w in witnesses:
            wb = people.bond(s, w)
            loss = 4 + people.level(s, w) * 0.08
            if kind in ("gift", "date", "drink"):
                loss *= 1.6
            wb.trust = people.clamp(wb.trust - loss)
            wb.hurt = people.clamp(wb.hurt + loss * 1.5)
            people.add_memory(s, w, f"Saw you with {chars.get(cid).name} at {LOCATIONS[self.location]['name']}.", "hurt", 2.0,
                              key=f"jealous_{cid}_{self.day}")
            self.toast(f"{chars.get(w).name} saw that. Their smile didn't reach their eyes.", "bad", "heartbreak")

    # ---------------------------------------------------------------- stages
    def set_stage(self, cid: str, stage: str) -> list[str]:
        s = self.s
        b = people.bond(s, cid)
        old = b.stage
        if stage in ("Dating", "Partner", "Engaged", "Married") and s.dating_banned:
            return ["The court order still stands. Not yet."]
        b.stage = stage
        if stage == "Partner" and b.partner_since < 0:
            b.partner_since = self.day
        if stage == "Married":
            b.married_day = self.day
        if stage in ("Acquaintance", "Friend", "Close", "Stranger"):
            people.refresh_stage(b)
        s.journal.append(f"Day {self.day}: {chars.get(cid).name} — {old} → {b.stage}")
        self.toast(f"{chars.get(cid).name}: {b.stage}", "love" if stage in people.ROMANTIC_STAGES else "info", "heart")
        return [f"{chars.get(cid).name} · {b.stage}"]

    # ================================================================ management
    def set_price(self, price: float) -> None:
        lo, hi = biz.price_range(self.s)
        self.s.business.price = round(max(lo * 0.5, min(hi * 1.5, price)) * 4) / 4

    def next_tier_cost(self) -> Optional[float]:
        t = self.s.business.tier
        if t >= config.max_tier():
            return None
        return float(config.tier(t + 1)["upgrade_cost"])

    def can_upgrade_tier(self) -> tuple[bool, str]:
        cost = self.next_tier_cost()
        if cost is None:
            return False, "This is as big as it gets."
        if self.phase not in ("morning", "free"):
            return False, "Not during service."
        if self.s.player.cash < cost:
            return False, f"Needs ${cost:,.0f}"
        nxt = self.s.business.tier + 1
        need_rep = {1: 0, 2: 30, 3: 42, 4: 55}[nxt]
        if self.s.business.reputation < need_rep:
            return False, f"Needs {need_rep} standing — landlords ask around."
        return True, ""

    def upgrade_tier(self) -> list[str]:
        ok, why = self.can_upgrade_tier()
        if not ok:
            raise ValueError(why)
        cost = self.next_tier_cost()
        self._cash(-cost, "Expansion", f"Moved up to {config.tier(self.s.business.tier + 1)['name']}")
        b = self.s.business
        b.tier += 1
        lo, hi = biz.price_range(self.s)
        b.price = round((lo + (hi - lo) * 0.45) * 4) / 4
        b.decor = 100.0
        self.s.flags[f"tier_{b.tier}"] = self.day
        from ..content import story
        self.queue_scene(story.tier_up_scene(self, b.tier))
        for cid in people.romantic(self.s):
            # Partners notice when you build something real; Victoria most of all.
            people.apply_facets(self.s, cid, {"respect": 5, "spark": 2} if cid == "victoria" else {"respect": 3})
        people.apply_facets(self.s, "barnaby", {"friendship": 2})
        self.toast(f"{config.tier(b.tier)['name']} is open for business.", "good", "star")
        return [f"Now: {config.tier(b.tier)['name']}"]

    def available_upgrades(self) -> list[dict]:
        out = []
        for u in config.upgrades():
            item = dict(u)
            item["owned"] = u["id"] in self.s.business.upgrades
            item["locked"] = u["tier"] > self.s.business.tier
            item["affordable"] = self.s.player.cash >= u["cost"]
            out.append(item)
        return out

    def buy_upgrade(self, uid: str) -> list[str]:
        u = config.upgrade(uid)
        b = self.s.business
        if uid in b.upgrades:
            raise ValueError("Already owned.")
        if u["tier"] > b.tier:
            raise ValueError(f"Needs {config.tier(u['tier'])['short']}.")
        if self.s.player.cash < u["cost"]:
            raise ValueError("Not enough cash.")
        cost = u["cost"]
        if uid == "flower_box" and people.level(self.s, "clara") >= 28:
            cost = round(cost * 0.6, 2)
        self._cash(-cost, "Fittings", u["name"])
        b.upgrades.append(uid)
        self.toast(f"Installed: {u['name']}", "good", "hammer")
        return [f"Installed {u['name']}"]

    # ---------------------------------------------------------------- staff
    def _refresh_candidates(self, force: bool = False) -> None:
        b = self.s.business
        wk = clock.week(self.day)
        if not force and b.candidates_week == wk:
            return
        b.candidates_week = wk
        st = config.section("staff")
        taken = {m.name for m in b.staff}
        names = [n for n in st["first_names"] if n not in taken]
        self.rng.shuffle(names)
        traits = list(st["traits"])
        cands = []
        for i in range(st["candidates_per_week"]):
            trait = self.rng.choice(traits)
            skill = round(self.rng.uniform(0.3, 0.92), 2)
            if trait == "Old Hand":
                skill = max(skill, 0.6 + self.rng.uniform(0, 0.25))
            rel = round(min(0.99, self.rng.uniform(0.7, 0.97) + st["traits"][trait].get("reliability", 0.0)), 2)
            wage = round(st["wage_base"] + st["wage_per_skill"] * skill ** 1.3 + self.rng.uniform(-3, 3), 0)
            cands.append(StaffMember(uid=f"s{self.day}_{i}_{self.rng.randrange(9999)}", name=names[i % len(names)],
                                     look=self.rng.randrange(chars.TOWNSFOLK_COUNT), skill=round(skill, 2),
                                     reliability=rel, wage=wage, trait=trait))
        b.candidates = cands

    def hire(self, uid: str) -> list[str]:
        b = self.s.business
        cap = config.tier(b.tier)["max_staff"]
        if len(b.staff) >= cap:
            raise ValueError(f"{config.tier(b.tier)['short']} can only hold {cap} staff.")
        cand = next((c for c in b.candidates if c.uid == uid), None)
        if not cand:
            raise ValueError("They've found other work.")
        b.candidates.remove(cand)
        # Hired in the morning: they start today. Hired later: tomorrow's roll decides.
        cand.present_today = self.phase == "morning"
        b.staff.append(cand)
        when = "today" if cand.present_today else "tomorrow"
        self.toast(f"{cand.name} starts {when}. ${cand.wage:.0f}/day.", "good", "hands")
        return [f"Hired {cand.name}"]

    def fire(self, uid: str) -> list[str]:
        b = self.s.business
        m = next((c for c in b.staff if c.uid == uid), None)
        if not m:
            raise ValueError("No such worker.")
        b.staff.remove(m)
        severance = round(m.wage * 2, 2)
        self._cash(-severance, "Wages", f"Severance for {m.name}")
        for o in b.staff:
            o.morale = max(0.0, o.morale - 8)
        self.adjust_hearth(-1)
        return [f"{m.name} let go (−${severance:.0f} severance)"]

    def raise_wage(self, uid: str) -> list[str]:
        m = next((c for c in self.s.business.staff if c.uid == uid), None)
        if not m:
            raise ValueError("No such worker.")
        m.wage_bonus += 0.1
        m.morale = min(100.0, m.morale + 20)
        return [f"{m.name}: +10% wage, +20 morale"]

    # ---------------------------------------------------------------- bank
    def loan_limit(self) -> float:
        return float(config.tier(self.s.business.tier)["loan_limit"])

    def take_loan(self, amount: float) -> list[str]:
        amount = round(amount, 2)
        room = self.loan_limit() - self.s.loan.balance
        if amount <= 0 or amount > room + 0.01:
            raise ValueError(f"Mr. Quill will lend you at most ${max(0, room):,.0f}.")
        self.s.loan.balance = round(self.s.loan.balance + amount, 2)
        self.s.loan.total_borrowed += amount
        self._cash(amount, "Loan", "Oakhaven Savings & Loan")
        self.s.flags["ever_borrowed"] = self.day
        return [f"Borrowed ${amount:,.0f}"]

    def repay_loan(self, amount: float) -> list[str]:
        amount = round(min(amount, self.s.loan.balance, self.s.player.cash), 2)
        if amount <= 0:
            raise ValueError("Nothing to repay.")
        self.s.loan.balance = round(self.s.loan.balance - amount, 2)
        self._cash(-amount, "Loan repayment", "Paid down principal")
        if self.s.loan.balance <= 0.005:
            self.s.loan.balance = 0.0
            self.toast("Loan paid in full. Mr. Quill almost smiled.", "good", "coin")
        return [f"Repaid ${amount:,.0f}"]

    # ---------------------------------------------------------------- rival counters
    def counter_marketing(self) -> list[str]:
        rv = self.s.rival
        cost = config.section("rival")["moves"]["Advertising Blitz"]["counter_cost"]
        if not (rv.active and rv.move == "Advertising Blitz" and rv.move_days_left > 0):
            raise ValueError("Nothing to counter.")
        if rv.counter_today:
            raise ValueError("Already countered today.")
        if self.s.player.cash < cost:
            raise ValueError("Not enough cash.")
        self._cash(-cost, "Marketing", "Counter-posters")
        rv.counter_today = True
        return [f"Counter-marketing (−${cost:.0f}): blitz blunted today"]

    def renovate_facade(self) -> list[str]:
        rv = self.s.rival
        cost = config.section("rival")["moves"]["Grand Renovation"]["counter_cost"]
        if rv.renovation_drain <= 0:
            raise ValueError("Your facade holds up fine.")
        if self.s.player.cash < cost:
            raise ValueError("Not enough cash.")
        self._cash(-cost, "Fittings", "Facade renovation")
        rv.renovation_drain = 0.0
        self.s.business.decor = 100.0
        return ["Facade renovated. The Bistro's gilt looks gaudy now."]

    # ---------------------------------------------------------------- home & life
    def rent_room(self) -> list[str]:
        if self.s.player.housing != "cot":
            raise ValueError("You already have a bed.")
        if self.s.business.tier < config.section("housing")["room"]["min_tier"]:
            raise ValueError("Garrick wants to see you can pay first.")
        self.s.player.housing = "room"
        self.toast("Garrick hands you a key with a copper kettle on the fob.", "good", "key")
        return ["Moved into the room above the Copper Kettle"]

    def buy_cottage(self) -> list[str]:
        h = config.section("housing")["cottage"]
        if self.s.player.housing == "cottage":
            raise ValueError("You already live there.")
        if self.s.business.tier < h["min_tier"]:
            raise ValueError("The bank won't sign the deed for a cart.")
        if self.s.player.cash < h["price"]:
            raise ValueError(f"Needs ${h['price']:,.0f}.")
        self._cash(-h["price"], "Home", "Willow Cottage deed")
        self.s.player.housing = "cottage"
        self.s.flags["owns_cottage"] = self.day
        from ..content import story
        self.queue_scene(story.cottage_scene(self))
        for cid in people.committed(self.s):
            people.apply_facets(self.s, cid, {"trust": 8, "comfort": 6})
        return ["Willow Cottage is yours."]

    def buy_furniture(self, fid: str) -> list[str]:
        f = config.furniture(fid)
        pl = self.s.player
        if pl.housing != "cottage":
            raise ValueError("You need a home to furnish.")
        if fid in pl.furniture:
            raise ValueError("Already have one.")
        if pl.cash < f["cost"]:
            raise ValueError("Not enough cash.")
        self._cash(-f["cost"], "Home", f["name"])
        pl.furniture.append(fid)
        self.adjust_hearth(2)
        return [f"{f['name']} delivered", "+2 Hearth"]

    def buy_gift(self, gid: str, qty: int = 1) -> list[str]:
        g = config.gift(gid)
        cost = g["cost"] * qty
        if self.s.player.cash < cost:
            raise ValueError("Not enough cash.")
        self._cash(-cost, "Gifts", g["name"])
        self.s.player.gifts[gid] = self.s.player.gifts.get(gid, 0) + qty
        return [f"Bought {g['name']}"]

    def buy_ring(self) -> list[str]:
        cost = config.section("relationships")["ring_cost"]
        if self.s.player.has_ring:
            raise ValueError("It's already in your pocket.")
        if self.s.player.cash < cost:
            raise ValueError(f"Needs ${cost:,.0f}.")
        if not people.committed(self.s):
            raise ValueError("A ring for whom?")
        self._cash(-cost, "Life", "A ring")
        self.s.player.has_ring = True
        return ["A small velvet box. It weighs nothing. It weighs everything."]

    def pay_court_pardon(self) -> list[str]:
        fee = config.section("relationships")["court_pardon_fee"]
        if not self.s.dating_banned:
            raise ValueError("There is no court order.")
        if self.s.player.cash < fee:
            raise ValueError(f"Needs ${fee:,.0f}.")
        self._cash(-fee, "Legal", "Court pardon fee")
        self.s.dating_banned = False
        self.s.flags["pardoned"] = self.day
        return ["The court record is sealed. You can start again."]

    # ================================================================ effect hooks (fx_*)
    def fx_collapse(self) -> list[str]:
        s = self.s
        s.player.collapses.append(self.day)
        self.adjust_hearth(-5)
        s.flags["collapsed_today"] = self.day
        if self.session:
            self.session = None
        s.world.phase = "free"
        s.world.location = "home"
        s.world.minute = max(s.world.minute, 22 * 60)
        from ..content import story
        self.queue_scene(story.collapse_scene(self), front=True)
        return ["You collapsed."]

    def fx_hire_lily(self) -> list[str]:
        self.s.flags["lily_apprentice"] = self.day
        people.apply_facets(self.s, "lily", {"friendship": 15})
        return ["Lily is your apprentice"]

    def fx_break_up(self, cid: str) -> list[str]:
        b = people.bond(self.s, cid)
        if b.stage == "Married":
            return self._divorce([cid])
        b.stage = "Ex"
        b.trust = people.clamp(b.trust * 0.4)
        b.comfort = people.clamp(b.comfort * 0.4)
        b.spark = people.clamp(b.spark * 0.3)
        b.hurt = 60
        b.last_contact_day = self.day
        self.s.appointments = [a for a in self.s.appointments if a.cid != cid]
        self.adjust_hearth(-10)
        return [f"{chars.get(cid).name} and you are over", "−10 Hearth"]

    def fx_scandal(self, *cids: str) -> list[str]:
        s = self.s
        involved = list(cids) or people.romantic(s)
        married = [c for c in people.romantic(s) if people.bond(s, c).stage == "Married"]
        out: list[str] = []
        if married:
            out += self._divorce(people.romantic(s))
        else:
            for c in people.romantic(s):
                b = people.bond(s, c)
                b.stage = "Ex"
                b.trust, b.comfort, b.spark = 0.0, people.clamp(b.comfort * 0.2), people.clamp(b.spark * 0.2)
                b.hurt = 80
                b.memories = [m for m in b.memories if m.feeling in ("hurt", "angry")]
                b.last_contact_day = self.day
            out.append("Every relationship you had is over.")
        s.appointments = []
        s.business.reputation = people.clamp(s.business.reputation - 10)
        self.adjust_hearth(-25)
        s.flags["scandal"] = self.day
        out += ["−10 Standing", "−25 Hearth"]
        return out

    def _divorce(self, cids: list[str]) -> list[str]:
        s = self.s
        rel = config.section("relationships")
        alimony = max(rel["alimony_minimum"], s.player.cash * rel["alimony_fraction"])
        alimony = round(alimony, 2)
        self._cash(-alimony, "Legal", "Alimony settlement")
        out = [f"−${alimony:,.0f} alimony"]
        if s.player.housing == "cottage":
            s.player.housing = "room" if s.business.tier >= 1 else "cot"
            s.player.furniture = []
            s.flags.pop("owns_cottage", None)
            out.append("The court seized Willow Cottage and everything in it.")
        for c in people.romantic(s):
            b = people.bond(s, c)
            b.stage = "Ex"
            b.trust = 0.0
            b.comfort = people.clamp(b.comfort * 0.15)
            b.spark = people.clamp(b.spark * 0.15)
            b.hurt = 90
            b.memories = [m for m in b.memories if m.feeling in ("hurt", "angry")]
            b.last_contact_day = self.day
        s.player.has_ring = False
        s.dating_banned = True
        out.append("A court order bars you from courting anyone.")
        return out

    def fx_marry(self, cid: str) -> list[str]:
        self.s.flags["married"] = self.day
        self.s.flags[f"married_{cid}"] = self.day
        self.s.player.has_ring = False
        out = self.set_stage(cid, "Married")
        cost = config.section("relationships")["wedding_cost"]
        self._cash(-cost, "Life", "The wedding")
        self.adjust_hearth(15)
        return out + [f"−${cost:,.0f}", "+15 Hearth"]

    def fx_engage(self, cid: str) -> list[str]:
        self.s.flags["engaged"] = self.day
        self.s.flags[f"wedding_{cid}"] = self.day + 3
        return self.set_stage(cid, "Engaged")

    def fx_start_cookoff(self) -> list[str]:
        rv = self.s.rival
        if rv.cookoff_day < 0:
            rv.cookoff_day = self.day + 7
        return [f"The Founder's Cook-Off: Day {rv.cookoff_day}"]

    def fx_cookoff_result(self, result: str) -> list[str]:
        rv = self.s.rival
        rv.cookoff_result = result
        rv.move = ""
        rv.move_days_left = 0
        if result == "won":
            rv.renovation_drain = 0.0
            self.s.business.reputation = people.clamp(self.s.business.reputation + 8)
            return ["+8 Standing", "Sebastian's campaign is broken"]
        self.s.business.reputation = people.clamp(self.s.business.reputation - 6)
        return ["−6 Standing"]

    def fx_rival_resolve(self) -> list[str]:
        self.s.rival.resolved = True
        self.s.rival.move = ""
        self.s.rival.move_days_left = 0
        return ["The rivalry is over"]

    def fx_rival_poach(self, outcome: str) -> list[str]:
        b = self.s.business
        if not b.staff:
            return []
        best = max(b.staff, key=lambda m: m.skill)
        if outcome == "match":
            best.wage_bonus += 0.25
            best.morale = min(100.0, best.morale + 10)
            return [f"{best.name}'s wage +25%"]
        if outcome == "loyalty":
            if self.rng.random() < 0.35 + best.morale / 200:
                best.reliability = min(0.99, best.reliability + 0.1)
                best.morale = min(100.0, best.morale + 15)
                return [f"{best.name} stays. +Reliability"]
            b.staff.remove(best)
            return [f"{best.name} took Sebastian's offer."]
        b.staff.remove(best)
        return [f"{best.name} leaves for Bistro Gourmet."]

    def fx_staff_quit(self) -> list[str]:
        b = self.s.business
        if b.staff:
            lowest = min(b.staff, key=lambda m: m.morale)
            b.staff.remove(lowest)
            return [f"{lowest.name} quit"]
        return []

    def fx_lose_day_hours(self, hours: float) -> list[str]:
        if self.session:
            self.session.close_hour = max(self.hour + 0.25, self.session.close_hour - hours)
        return []

    def fx_promise_relax(self, cid: str) -> list[str]:
        self.s.promises.append(Promise(cid=cid, key="short_day", text="Close by 17:00 tomorrow", due_day=self.day + 1))
        return ["Promise: close by 17:00 tomorrow"]

    def fx_set_close(self, hour: float) -> list[str]:
        if self.session:
            self.session.close_hour = max(self.hour + 0.25, min(self.session.close_hour, hour))
        return []

    # ================================================================ events hooks
    def _maybe_morning_event(self) -> None:
        from ..content import events
        sc = events.roll(self, "morning")
        if sc:
            self.queue_scene(sc)

    def _maybe_service_moment(self) -> None:
        from ..content import events
        if self.scene_queue:
            return
        if self.rng.random() < config.section("events")["service_moment_chance"]:
            sc = events.roll(self, "service")
            if sc:
                self.queue_scene(sc)

    # ================================================================ night
    def sleep(self) -> NightReport:
        assert self.phase == "free", self.phase
        s = self.s
        from ..content import events, story
        led = s.ledger
        rep_before = led.rep_start
        hearth_before_day = led.hearth_start
        energy_before = s.player.energy
        notes: list[str] = []

        # Overhead.
        overhead = biz.overhead_lines(s)
        for line in overhead:
            self._cash(-line.amount, line.category, line.note)
        interest = biz.loan_interest(s)
        if interest:
            s.loan.balance = round(s.loan.balance + interest, 2)
            s.loan.interest_paid += interest

        # Staff morale & attendance for tomorrow.
        for m in list(s.business.staff):
            m.days_employed += 1
            if led.hours_open > 10:
                m.morale -= 4
            if self.day - m.thanked_day <= 2:
                m.morale += 1
            m.morale += float(config.section("staff")["traits"].get(m.trait, {}).get("morale_drift", 0.0))
            m.morale += (s.player.hearth - 50) / 50.0
            m.morale = people.clamp(m.morale)
            if m.morale < 12 and self.rng.random() < 0.5:
                s.business.staff.remove(m)
                notes.append(f"{m.name} left a note on the counter: they've quit.")
                continue
            if m.skill < 0.95 and m.present_today:
                m.skill = round(min(0.95, m.skill + 0.003), 3)

        # Hearth: the life side of the ledger.
        h = config.section("hearth")
        worked = led.hours_worked
        dh = -(h["baseline_decay"] + s.player.hearth / h["decay_per_hearth"])
        if worked >= 12:
            dh += h["overwork_12h"]
            notes.append("Twelve hours on your feet. Something in you is fraying.")
        elif worked >= 10:
            dh += h["overwork_10h"]
        if worked == 0 and "collapsed_today" not in s.flags:
            dh += h["day_off"]
            s.player.days_off += 1
        if led.social_contacts == 0:
            s.stats.days_since_social += 1
            dh += h["lonely_day"]
            if s.stats.days_since_social >= 4:
                dh -= 1.0
                if s.stats.days_since_social in (4, 7, 10):
                    notes.append(f"{s.stats.days_since_social} days without a real conversation. The pot sounds louder at night.")
        else:
            s.stats.days_since_social = 0
        if s.player.cash > h["hoarding_cash"] and s.player.housing != "cottage":
            dh += h["hoarding_penalty"]
            if "hoard_note" not in s.flags:
                s.flags["hoard_note"] = self.day
                notes.append("Money is piling up in a tin under the cot. What is it for?")
        sp = people.spouse(s)
        if sp and people.level(s, sp) >= 60:
            dh += 1.0
        self.adjust_hearth(dh)

        # Promises & appointments.
        for ap in s.appointments:
            if ap.status == "pending" and ap.day <= self.day:
                ap.status = "missed"
                s.stats.promises_broken += 1
                c = chars.get(ap.cid)
                b = people.bond(s, ap.cid)
                mult = 1.5 if ap.cid == "sarah" else 1.0
                b.trust = people.clamp(b.trust - 8 * mult)
                b.comfort = people.clamp(b.comfort - 4)
                b.hurt = people.clamp(b.hurt + 25 * mult)
                people.add_memory(s, ap.cid, f"Waited at {LOCATIONS[ap.location]['name']}. You didn't come.", "hurt", 3.0,
                                  key=f"missed_{ap.day}")
                self.adjust_hearth(h["broken_promise"])
                notes.append(f"You never made it to {LOCATIONS[ap.location]['name']}. {c.name} waited until the lamps went out.")
        s.appointments = [a for a in s.appointments if a.status == "pending" or self.day - a.day < 7]
        for pr in s.promises:
            if pr.status != "pending" or pr.due_day > self.day:
                continue
            kept = self._promise_kept(pr)
            pr.status = "kept" if kept else "broken"
            b = people.bond(s, pr.cid)
            mult = 1.5 if pr.cid == "sarah" else 1.0
            if kept:
                people.apply_facets(s, pr.cid, {"trust": 6 * mult, "respect": 3})
                self.adjust_hearth(h["kept_promise"])
                s.stats.promises_kept += 1
                people.add_memory(s, pr.cid, f"You kept your word: {pr.text.lower()}.", "warm", 2.0, key=f"kept_{pr.key}_{pr.due_day}")
                notes.append(f"You kept your promise to {chars.get(pr.cid).name}. It mattered.")
            else:
                b.trust = people.clamp(b.trust - 10 * mult)
                b.hurt = people.clamp(b.hurt + 20)
                self.adjust_hearth(h["broken_promise"])
                s.stats.promises_broken += 1
                people.add_memory(s, pr.cid, f"You promised: {pr.text.lower()}. You didn't.", "hurt", 3.0, key=f"broke_{pr.key}_{pr.due_day}")
                notes.append(f"You broke your promise to {chars.get(pr.cid).name}.")

        notes += people.daily_update(s, self.rng)

        # Two-timing catches up with you.
        rom = people.romantic(s)
        if len(rom) >= 2 and "scandal_pending" not in s.flags:
            if self.rng.random() < config.section("relationships")["two_timing_catch_chance"]:
                s.flags["scandal_pending"] = self.day
                notes.append("Toby lingers at your door with the post, not quite meeting your eye. People are talking.")

        # Rival.
        notes += self._rival_night()

        # The place gets messier overnight; your body pays for the night you had.
        weather = s.world.weather
        notes += jobs.overnight(s)
        notes += upkeep.night(s, self.rng, led.served, weather)
        fell_out = s.flags.get("fell_asleep_out") == self.day
        here_out = self.location in OUTDOORS or (self.location in ("shop", "home") and health.sleeps_outdoors(s))
        carer = ""
        if health.sick(s):
            pid = people.main_partner(s)
            if pid and people.bond(s, pid).stage in ("Partner", "Engaged", "Married") and people.bond(s, pid).last_contact_day >= self.day - 1:
                carer = chars.get(pid).name
                people.apply_facets(s, pid, {"comfort": 2, "trust": 1})
        was_sick = health.sick(s)
        notes += health.night(s, self.rng, weather, fell_out, here_out, led.hours_worked, carer)
        if was_sick:
            self.adjust_hearth(-1.5)

        # Mishaps.
        if self.rng.random() < config.section("events")["night_mishap_chance"] and s.business.tier >= 1:
            mishap = events.mishap(self)
            if mishap:
                text, cost = mishap
                self._cash(-cost, "Repairs", text)
                notes.append(f"{text} (−${cost:.0f})")

        # Records.
        net = led.operating_net
        st = s.stats
        st.total_income += led.total_income
        st.total_expenses += led.total_expenses
        st.best_day = max(st.best_day, net)
        st.profit_streak = st.profit_streak + 1 if net > 0 else 0
        st.net_history.append(net)
        st.hearth_history.append(round(s.player.hearth, 1))
        st.rep_history.append(round(s.business.reputation, 1))
        st.cash_history.append(round(s.player.cash, 2))

        # Sleep.
        hs = config.section("housing")["room" if health.inn_tonight(s) else s.player.housing]
        rec = hs["sleep"] + sum(config.furniture(f)["sleep"] for f in s.player.furniture if s.player.housing == "cottage")
        if s.player.housing != "cot":
            rec += upkeep.decor_sum(s, "sleep", "home")
        late = max(0.0, self.hour - 24.0)
        rec -= late * 12
        cold = health.sleep_penalty(s, weather)
        if cold >= 8 and not fell_out:
            notes.append("A cold, damp night on the cot. You wake stiff and aching." if weather not in ("Rain", "Storm")
                         else "Rain drummed on the canvas all night. You barely slept.")
        rec -= cold
        if health.sick(s):
            rec *= 0.85
        if "fell_asleep_out" in s.flags and s.flags["fell_asleep_out"] == self.day:
            rec *= 0.6
        if "collapsed_today" in s.flags and s.flags["collapsed_today"] == self.day:
            rec = max(rec, 70)
        s.player.energy = people.clamp(s.player.energy + rec, 0, s.player.max_energy)
        if health.sick(s):
            s.player.energy = min(s.player.energy, config.section("health")["wake_cap"])

        report = NightReport(day=self.day, ledger=led, overhead=overhead, interest=interest,
                             energy_before=energy_before, energy_after=s.player.energy,
                             hearth_before=hearth_before_day, hearth_after=s.player.hearth,
                             rep_before=rep_before, rep_after=s.business.reputation, notes=notes,
                             cash_after=s.player.cash, loan_after=s.loan.balance)
        report.reflection = story.reflection(self, report)
        s.last_ledger = led

        # Endings.
        bankrupt = s.player.cash <= config.section("player")["bankruptcy_threshold"]
        recent = [d for d in s.player.collapses if self.day - d < 14]
        if bankrupt:
            self._end("bankrupt")
        elif len(recent) >= 3:
            self._end("burnout")
        elif self.day >= config.section("clock")["max_days"]:
            from ..content import endings
            self._end(endings.final_day_ending(self))

        # New day.
        if s.world.phase != "ended":
            self._new_day(report)
        self.last_report = report
        return report

    def _promise_kept(self, pr: Promise) -> bool:
        s = self.s
        if pr.key == "short_day":
            return s.ledger.hours_worked <= 0.01 or s.world.close_hour <= 17.0 or s.ledger.hours_open <= 9.0
        if pr.key == "day_off":
            return s.ledger.hours_worked == 0
        if pr.key.startswith("visit_"):
            return f"visited_{pr.key[6:]}" in s.flags and s.flags[f"visited_{pr.key[6:]}"] == self.day
        if pr.key == "tier_up":
            return s.business.tier >= int(s.flags.get("promise_tier_target", 99))
        if pr.key == "cottage":
            return s.player.housing == "cottage"
        return f"promise_{pr.key}" in s.flags

    def _new_day(self, report: NightReport) -> None:
        s = self.s
        w = s.world
        w.day += 1
        w.minute = int(config.section("clock")["wake_hour"] * 60)
        w.phase = "morning"
        w.location = "home"
        w.weather = w.tomorrow_weather
        w.tomorrow_weather = clock.roll_weather(self.rng, w.day + 1)
        report.weather_tomorrow = w.weather
        w.climate_days_left -= 1
        if w.climate_days_left <= 0:
            old = w.climate
            w.climate = clock.roll_climate(self.rng)
            w.climate_days_left = 7
            if w.climate != old:
                report.notes.append(f"{w.climate}: {config.section('climates')[w.climate]['text']}")
        for m in s.business.staff:
            m.present_today = self.rng.random() < m.reliability
            if not m.present_today:
                report.notes.append(f"{m.name} sent word: sick today. (Paid anyway.)")
        self._refresh_candidates()
        if s.rival.active:
            s.rival.counter_today = False
        self._begin_ledger()
        for k in [k for k, v in s.flags.items() if k.startswith("today_") and v < w.day - 1]:
            s.flags.pop(k, None)
        from ..content import events, story
        fest = clock.festival(w.day)
        if fest and fest["start"] == w.day:
            report.notes.append(f"{fest['name']}! {fest['text']}")
        if clock.weekday(w.day) == "Monday" and w.day > 1:
            self.queue_scene(story.gazette(self))
        upkeep.ensure(s)
        if health.sick(s):
            self.toast(f"You're sick ({s.player.sick_days} day{'s' if s.player.sick_days > 1 else ''}): slower, wearier, and the "
                       f"soup knows it. A warm bed and a quiet day would help.", "bad", "warning")
        self._story_checks()
        sc = events.roll(self, "dawn")
        if sc:
            self.queue_scene(sc)

    def _story_checks(self) -> None:
        """Milestone beats that fire at dawn."""
        s = self.s
        from ..content import story
        for sc in story.dawn_beats(self):
            self.queue_scene(sc)
        if "scandal_pending" in s.flags and len(people.romantic(s)) >= 2:
            s.flags.pop("scandal_pending", None)
            self.queue_scene(story.scandal_scene(self, people.romantic(s), "home"))
        elif "scandal_pending" in s.flags:
            s.flags.pop("scandal_pending", None)
        for cid in people.romantic(s):
            key = f"wedding_{cid}"
            if key in s.flags and s.flags[key] <= self.day and people.bond(s, cid).stage == "Engaged":
                s.flags.pop(key)
                self.queue_scene(story.wedding_scene(self, cid))

    def _rival_night(self) -> list[str]:
        s = self.s
        rv = s.rival
        cfg = config.section("rival")
        notes: list[str] = []
        if not rv.active:
            arrive = False
            if self.day >= cfg["earliest_day"]:
                if s.business.tier >= cfg["arrival_tier"]:
                    arrive = True
                elif s.business.tier >= cfg["fallback_tier"] and self.day >= cfg["fallback_day"]:
                    arrive = True
            if arrive:
                rv.active = True
                rv.arrived_day = self.day + 1
                rv.next_move_day = self.day + 1 + self.rng.randint(*cfg["move_interval"])
                rv.cookoff_day = self.day + 1 + cfg["cookoff_after_days"]
                s.flags["rival_arrived"] = self.day + 1
                from ..content import story
                self.queue_scene(story.rival_arrival(self))
            elif s.business.tier >= 3 and "rival_rumour" not in s.flags and self.day >= cfg["earliest_day"] - 8:
                s.flags["rival_rumour"] = self.day
                notes.append("Toby says a chef from the capital was measuring the empty corner lot on the square.")
            return notes
        if rv.resolved:
            return notes
        if rv.move_days_left > 0:
            rv.move_days_left -= 1
            if rv.move == "Harpist":
                drift = cfg["moves"]["Harpist"]["rep_drift"]
                if "stage" in s.business.upgrades:
                    drift *= 0.2
                s.business.reputation = people.clamp(s.business.reputation + drift)
            if rv.move_days_left == 0:
                rv.history.append(rv.move)
                rv.move = ""
        if self.day + 1 >= rv.next_move_day and not rv.move and rv.cookoff_result == "":
            moves = cfg["moves"]
            names = list(moves)
            choice = self.rng.choices(names, weights=[moves[n]["weight"] for n in names])[0]
            mv = moves[choice]
            rv.next_move_day = self.day + 1 + self.rng.randint(*cfg["move_interval"])
            if choice == "Grand Renovation":
                rv.renovation_drain = min(0.16, rv.renovation_drain - mv["appeal"])
                rv.history.append(choice)
            elif choice == "Poaching Letter":
                if s.business.staff:
                    from ..content import events
                    self.queue_scene(events.build_by_id(self, "rival_poach"))
                rv.history.append(choice)
            else:
                rv.move = choice
                rv.move_days_left = mv["days"]
            notes.append(f"Sebastian's move — {choice}: {mv['text']}")
        if rv.cookoff_day == self.day + 1 and rv.cookoff_result == "":
            from ..content import story
            self.queue_scene(story.cookoff_scene(self))
        return notes

    # ================================================================ endings
    def retirement_check(self) -> tuple[bool, list[tuple[str, bool]]]:
        s = self.s
        e = config.section("endings")
        sp = people.spouse(s)
        friends = len(people.close_friends(s))
        rv = s.rival
        rival_ok = (not rv.active) or rv.resolved or rv.cookoff_result != "" or (self.day - rv.arrived_day >= 30)
        reqs = [
            (f"Day {config.section('clock')['retirement_earliest_day']} or later",
             self.day >= config.section("clock")["retirement_earliest_day"]),
            ("Own the Edge-of-Town Shop or better", s.business.tier >= 3),
            ("A home of your own: Willow Cottage", s.player.housing == "cottage"),
            ("Someone to share it with — a spouse, or three true friends with a full hearth",
             bool(sp) or (friends >= e["full_table_friends"] and s.player.hearth >= e["full_table_hearth"])),
            (f"{e['profit_streak_days']} profitable days in a row ({s.stats.profit_streak}/{e['profit_streak_days']})",
             s.stats.profit_streak >= e["profit_streak_days"]),
            ("Sebastian's challenge answered", rival_ok),
            ("No debts to the Savings & Loan", s.loan.balance <= 0),
        ]
        return all(ok for _, ok in reqs), reqs

    def retire(self) -> str:
        ok, _ = self.retirement_check()
        if not ok:
            raise ValueError("Not yet.")
        from ..content import endings
        eid = endings.retirement_ending(self)
        self._end(eid)
        return eid

    def _end(self, eid: str) -> None:
        self.s.ending = eid
        self.s.world.phase = "ended"

    # ================================================================ save / load
    def to_json(self) -> str:
        self.s.rng_state = _rng_to_list(self.rng.getstate())
        data = {"seed": self.seed, "state": to_plain(self.s)}
        return json.dumps(data)

    @classmethod
    def from_json(cls, text: str) -> "Game":
        data = json.loads(text)
        g = cls.__new__(cls)
        g.seed = data["seed"]
        g.s = from_plain(GameState, data["state"])
        g.rng = random.Random()
        if g.s.rng_state:
            g.rng.setstate(_list_to_rng(g.s.rng_state))
        g.session = None
        g.scene_queue = deque()
        g.toasts = deque()
        g.last_report = None
        g.listeners = []
        if g.s.world.phase == "service":
            g.s.world.phase = "morning"
        upkeep.ensure(g.s)
        return g

    def can_save(self) -> bool:
        return self.phase in ("morning", "free") and not self.scene_queue


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _rng_to_list(state: tuple) -> list:
    return [state[0], list(state[1]), state[2]]


def _list_to_rng(lst: list) -> tuple:
    return (lst[0], tuple(lst[1]), lst[2])
