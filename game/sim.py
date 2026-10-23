"""Headless bots that play whole games. Used for balance tuning and tests.

    python -m game.sim                 # run the standard strategy matrix
    python -m game.sim balanced 7      # one strategy, one seed, verbose
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Optional

from .core import business as biz
from .core import config, health, people
from .core.game import Game
from .core.scenes import Beat, ScenePlayer
from .content import characters as chars


@dataclass
class Strategy:
    name: str
    open_hour: float = 8.0
    close_hour: float = 17.0
    tones: tuple[str, ...] = ("warm", "honest", "witty", "flirty", "ambitious", "reserved")
    romance: Optional[str] = "clara"
    second_romance: Optional[str] = None
    social: bool = True
    friends: tuple[str, ...] = ("barnaby", "garrick")
    upgrade_tiers: bool = True
    buy_upgrades: bool = True
    hire: bool = True
    cottage: bool = True
    marry: bool = True
    retire: bool = True
    price_bias: float = 0.0
    day_off: str = "Sunday"
    delegate: bool = True
    feed_kids: bool = True
    cash_buffer: float = 120.0
    loans: bool = False
    stop_tier: int = 4
    retire_needs_marriage: bool = True
    mind_energy: bool = True
    upkeep: bool = True


STRATEGIES = {
    "balanced": Strategy("balanced"),
    "grinder": Strategy("grinder", open_hour=7, close_hour=23, tones=("ambitious", "honest", "witty", "warm", "reserved", "flirty"),
                        romance=None, social=False, friends=(), day_off="", delegate=False, feed_kids=False, retire=True,
                        cottage=False, marry=False, price_bias=0.15, mind_energy=False, upkeep=False),
    "workaholic": Strategy("workaholic", open_hour=7, close_hour=20, tones=("ambitious", "honest", "witty", "warm", "reserved", "flirty"),
                           romance=None, social=False, friends=(), day_off="", delegate=True, feed_kids=False, marry=False, price_bias=0.1),
    "romantic": Strategy("romantic", open_hour=9, close_hour=16, romance="sarah", friends=("barnaby", "lily", "garrick")),
    "victoria": Strategy("victoria", open_hour=8, close_hour=18, romance="victoria", tones=("ambitious", "honest", "witty", "warm", "flirty", "reserved")),
    "modest": Strategy("modest", open_hour=9, close_hour=17, romance="clara", stop_tier=3, friends=("barnaby", "lily", "garrick", "martha")),
    "friends": Strategy("friends", open_hour=9, close_hour=17, romance=None, friends=("barnaby", "garrick", "lily", "martha", "toby")),
    "two_timer": Strategy("two_timer", romance="clara", second_romance="victoria"),
    "lazy": Strategy("lazy", open_hour=11, close_hour=15, romance="clara", upgrade_tiers=False, buy_upgrades=False, hire=False),
    "debtor": Strategy("debtor", open_hour=8, close_hour=19, loans=True, romance="victoria"),
}


@dataclass
class RunResult:
    strategy: str
    seed: int
    ending: str
    day: int
    tier_days: dict[int, int] = field(default_factory=dict)
    cash: float = 0.0
    hearth: float = 0.0
    rep: float = 0.0
    stages: dict[str, str] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    cottage_day: int = -1
    married_day: int = -1
    rival_day: int = -1
    cookoff: str = ""
    scenes_played: int = 0
    choices_made: int = 0
    min_cash: float = 0.0
    log: list[str] = field(default_factory=list)


class Bot:
    def __init__(self, strat: Strategy, seed: int, verbose: bool = False) -> None:
        self.st = strat
        self.g = Game(seed=seed, name="Bot")
        self.verbose = verbose
        self.res = RunResult(strategy=strat.name, seed=seed, ending="", day=0)
        self.res.min_cash = self.g.s.player.cash

    # ------------------------------------------------------------ scenes
    def pick(self, beat: Beat) -> int:
        enabled = [c for c in beat.choices if c.enabled]
        for tone in self.st.tones:
            for c in enabled:
                if c.tone == tone:
                    if not self.st.feed_kids and "Feed them" in c.text:
                        continue
                    return c.index
        return enabled[0].index

    def play_scenes(self) -> None:
        guard = 0
        while self.g.scene_queue and guard < 20:
            guard += 1
            sp = self.g.pop_scene()
            self._play(sp)

    def _play(self, sp: ScenePlayer) -> None:
        self.res.scenes_played += 1
        steps = 0
        while steps < 400:
            steps += 1
            beat = sp.next()
            if beat is None:
                break
            if beat.kind == "choice":
                sp.choose(self.pick(beat))
                self.res.choices_made += 1
        if self.verbose and sp.scene.get("kind") in ("heart", "story", "event"):
            self.say(f"  [scene] {sp.scene.get('title') or sp.scene['id']}")

    def say(self, msg: str) -> None:
        self.res.log.append(f"D{self.g.day:03d} {msg}")
        if self.verbose:
            print(f"D{self.g.day:03d} {msg}")

    # ------------------------------------------------------------ day
    def run(self, max_days: int = 125) -> RunResult:
        g = self.g
        while g.phase != "ended" and g.day <= max_days:
            self.day()
        self._finish()
        return self.res

    def day(self) -> None:
        g, st = self.g, self.st
        self.play_scenes()
        if g.phase == "ended":
            return
        self.manage()
        if g.phase == "ended":
            return
        wd = g.s.world
        from .core.clock import weekday
        mode = "work"
        tired = g.s.player.energy < 30
        if st.day_off and weekday(g.day) == st.day_off or tired:
            mode = "off"
            if st.delegate and g.can_delegate()[0]:
                mode = "delegate"
        if not st.day_off and tired and g.s.player.energy < 12:
            mode = "off"
        close = st.close_hour
        for ap in g.s.appointments:
            if ap.status == "pending" and ap.day == g.day:
                close = min(close, ap.hour - 1.0)
        for pr in g.s.promises:
            if pr.status == "pending" and pr.due_day == g.day and pr.key == "short_day":
                close = min(close, 16.5)
        close = max(close, st.open_hour + 2)
        if mode == "work" and st.mind_energy:
            # Close before you drop: a day at the pot early on empties you.
            close = min(close, st.open_hour + self.affordable_hours())
            close = max(close, st.open_hour + 2)
        self.tidy()
        g.start_day(mode, st.open_hour, close)
        self.play_scenes()
        while g.phase == "service":
            g.service_tick()
            self.play_scenes()
            self.service_jobs()
        self.play_scenes()
        if g.phase == "free":
            self.tidy()
            self.evening()
        if g.phase == "free" and self.st.mind_energy and g.s.player.housing == "cot" and health.sleeps_outdoors(g.s):
            from .core.clock import season
            bad = g.s.world.weather in ("Rain", "Storm", "Snow", "Fog") or season(g.day) == "Winter"
            inn = config.section("housing")["inn_night"]
            if bad and g.s.player.cash >= inn + 20:
                if g.location != "tavern" and g.can_travel("tavern")[0]:
                    g.travel("tavern")
                    self.play_scenes()
                if g.phase == "free" and g.location == "tavern":
                    g.do_action("inn_bed")
        if g.phase == "free" and g.location == "tavern" and health.inn_tonight(g.s):
            rep = g.sleep()
            self.res.min_cash = min(self.res.min_cash, g.s.player.cash)
            self.play_scenes()
            return
        if g.phase == "free":
            if g.location != "home":
                if g.location == "shop" and g.s.player.housing == "cot":
                    pass
                elif g.can_travel("home")[0]:
                    g.travel("home")
                    self.play_scenes()
            rep = g.sleep()
            self.res.min_cash = min(self.res.min_cash, g.s.player.cash)
            if self.verbose:
                led = rep.ledger
                self.say(f"net {led.net:+7.2f} cash {g.s.player.cash:8.2f} rep {g.s.business.reputation:5.1f} "
                         f"hearth {g.s.player.hearth:5.1f} en {g.s.player.energy:5.1f} served {led.served:3d} "
                         f"away {led.turned_away:3d} hrs {led.hours_worked:4.1f} tier {g.s.business.tier}")
            self.play_scenes()

    def service_jobs(self) -> None:
        """When the queue is empty, a sensible owner wipes a table rather than stand idle."""
        g = self.g
        if g.phase != "service" or not g.session or not self.st.upkeep:
            return
        from .core import jobs
        waiting = jobs.open_jobs(g.s)
        if waiting and g.session.queue_len == 0 and g.s.player.energy > 25 and "player" not in g.session.busy:
            g.assign_job(waiting[0].uid, "player")

    def affordable_hours(self) -> float:
        g = self.g
        s = g.s
        t = biz.tier_cfg(s)
        n = len(biz.present_staff(s))
        relief = 1.0 / (1.0 + config.section("service")["staff_energy_relief"] * n)
        rate = t["energy_per_hour"] * 0.95 * relief * (1.0 + biz.upgrade_sum(s, "energy")) * health.energy_mult(s, s.world.weather)
        chores = biz.chore_hours(s) * config.section("service")["chore_energy_per_hour"] * health.energy_mult(s)
        spare = s.player.energy - 30 - chores   # keep enough for the clean-up and the walk home
        return max(2.0, int(spare / max(0.5, rate) * 2) / 2)

    def tidy(self) -> None:
        """Deal with the mess and do the cheap projects, when there's energy to spare."""
        g, st = self.g, self.st
        if not st.upkeep:
            return
        if g.phase in ("morning", "free") and g.at_business():
            m, e = g.cleanup_cost()
            if m and g.s.player.energy > e + (22 if g.phase == "free" else 45):
                g.cleanup()
        for a in g.upkeep_actions():
            if not a.enabled:
                continue
            if a.aid.startswith("project:") and g.phase == "morning" and g.s.player.energy > 72                     and -a.cash <= g.s.player.cash - st.cash_buffer and g.hour < 7.5:
                g.do_project(a.aid[8:])

    def manage(self) -> None:
        g, st = self.g, self.st
        s = g.s
        wants = (not st.retire_needs_marriage) or people.spouse(s) or g.day >= 95 or not st.marry
        if st.retire and wants and g.retirement_check()[0]:
            eid = g.retire()
            self.say(f"RETIRED -> {eid}")
            return
        # Tier.
        if st.upgrade_tiers and s.business.tier < st.stop_tier:
            cost = g.next_tier_cost()
            ok, _ = g.can_upgrade_tier()
            if ok and s.player.cash >= cost + st.cash_buffer * (1 + s.business.tier):
                g.upgrade_tier()
                self.res.tier_days[s.business.tier] = g.day
                self.say(f"TIER UP -> {s.business.tier}")
                self.play_scenes()
            elif st.loans and cost and s.business.reputation >= {1: 0, 2: 30, 3: 42, 4: 55}.get(s.business.tier + 1, 99):
                room = g.loan_limit() - s.loan.balance
                nt = config.tier(s.business.tier + 1)
                need = cost + 40 + 2 * (nt["rent"] + nt["utilities"]) - s.player.cash
                if 0 < need <= room:
                    g.take_loan(need)
                    g.upgrade_tier()
                    self.res.tier_days[s.business.tier] = g.day
                    self.say(f"TIER UP (loan) -> {s.business.tier}")
                    self.play_scenes()
        # Price at what the town thinks is fair.
        g.set_price(biz.fair_price(s) * (1 + st.price_bias))
        # Upgrades: cheapest useful first.
        if st.buy_upgrades:
            for u in sorted(g.available_upgrades(), key=lambda x: x["cost"]):
                if u["owned"] or u["locked"]:
                    continue
                if s.player.cash >= u["cost"] + st.cash_buffer * 2 + (g.next_tier_cost() or 0) * 0.5:
                    g.buy_upgrade(u["id"])
        # Staff.
        if st.hire:
            cap = config.tier(s.business.tier)["max_staff"]
            while len(s.business.staff) < cap and s.business.candidates:
                c = max(s.business.candidates, key=lambda c: c.skill - c.wage / 200)
                if s.player.cash < c.wage * 6 + st.cash_buffer:
                    break
                g.hire(c.uid)
        # Loan repayment.
        if s.loan.balance > 0 and s.player.cash > s.loan.balance + 300:
            g.repay_loan(s.loan.balance)
        # Housing.
        if s.player.housing == "cot" and s.business.tier >= 1 and s.player.cash > 150:
            g.rent_room()
        if st.cottage and s.player.housing != "cottage" and s.business.tier >= 2:
            price = config.section("housing")["cottage"]["price"]
            partnered = bool(people.committed(s)) or (st.romance is None and s.business.tier >= 3)
            if partnered and s.player.cash >= price + 200:
                g.buy_cottage()
                self.res.cottage_day = g.day
                self.say("BOUGHT COTTAGE")
                self.play_scenes()
        # Ring.
        if st.marry and people.committed(s) and not s.player.has_ring and s.player.housing == "cottage":
            if s.player.cash >= config.section("relationships")["ring_cost"] + 400:
                try:
                    g.buy_ring()
                    self.say("BOUGHT RING")
                except ValueError:
                    pass
        # Furniture.
        if s.player.housing == "cottage":
            for f in sorted(config.furniture_list(), key=lambda f: f["cost"]):
                if f["id"] not in s.player.furniture and s.player.cash > f["cost"] + 900:
                    g.buy_furniture(f["id"])
        if s.dating_banned and s.player.cash > 900:
            g.pay_court_pardon()

    def evening(self) -> None:
        g, st = self.g, self.st
        s = g.s
        if not st.social:
            if g.location != "home" and g.can_travel("home")[0]:
                g.travel("home")
                self.play_scenes()
            return
        targets = [c for c in (st.romance, st.second_romance) if c] + list(st.friends)
        visited = 0
        for _ in range(4):
            if g.phase != "free" or g.hour > 22.5 or s.player.energy < 12:
                break
            # Keep appointments first.
            ap = next((a for a in s.appointments if a.status == "pending" and a.day == g.day), None)
            if ap and g.hour <= ap.hour + 1.0:
                if g.location != ap.location and g.can_travel(ap.location)[0]:
                    if g.hour + 0.34 < ap.hour - 0.75:
                        g._advance(int((ap.hour - 0.75 - g.hour - 0.34) * 60))
                    g.travel(ap.location)
                    self.play_scenes()
                    continue
            target = None
            for cid in targets:
                loc = people.where_is(s, cid)
                if loc and (loc == g.location or g.can_travel(loc)[0]) and people.bond(s, cid).talks_today == 0:
                    target = (cid, loc)
                    break
            if not target:
                break
            cid, loc = target
            if g.location != loc:
                g.travel(loc)
                self.play_scenes()
            if g.phase != "free" or people.where_is(s, cid) != g.location:
                continue
            self._play(g.talk(cid))
            self.play_scenes()
            visited += 1
            acts = {a.aid: a for a in g.person_actions(cid)}
            if cid in (st.romance, st.second_romance):
                c = chars.get(cid)
                gift = next((x for x in c.loves + c.likes if s.player.gifts.get(x, 0) > 0), None)
                if gift and acts.get("gift") and acts["gift"].enabled:
                    self._play(g.give_gift(cid, gift))
                if "date" in acts and acts["date"].enabled and g.rng.random() < 0.5:
                    self._play(g.go_on_date(cid))
                    self.play_scenes()
                elif "plan" in acts and acts["plan"].enabled and g.rng.random() < 0.35:
                    offers = g.plan_options(cid)
                    if offers:
                        g.make_plans(cid, offers[0])
                if "propose" in acts and acts["propose"].enabled and st.marry:
                    self._play(g.propose(cid))
                    self.play_scenes()
                    self.say(f"PROPOSED to {cid}")
            if "drink" in acts and acts["drink"].enabled and s.player.cash > 60:
                self._play(g.buy_drink(cid))
        # Buy a gift for tomorrow if at market.
        if st.romance and g.phase == "free":
            c = chars.get(st.romance)
            want = c.loves[0] if c.loves else None
            if want and s.player.gifts.get(want, 0) == 0 and s.player.cash > config.gift(want)["cost"] + 80:
                if g.location == "market" or (g.can_travel("market")[0] and g.hour < 19.5):
                    if g.location != "market":
                        g.travel("market")
                        self.play_scenes()
                    if g.location == "market":
                        g.buy_gift(want)
        if g.phase == "free" and g.location != "home" and g.can_travel("home")[0]:
            g.travel("home")
            self.play_scenes()
        if g.phase == "free" and g.location == "home":
            acts = {a.aid: a for a in g.location_actions()}
            if "evening_with" in acts and acts["evening_with"].enabled:
                g.do_action("evening_with")
            elif "quiet_evening" in acts and acts["quiet_evening"].enabled and g.hour < 22:
                g.do_action("quiet_evening")
            self.play_scenes()

    def _finish(self) -> None:
        g = self.g
        s = g.s
        r = self.res
        r.ending = s.ending or "(running)"
        r.day = g.day
        r.cash, r.hearth, r.rep = s.player.cash, s.player.hearth, s.business.reputation
        r.stages = {cid: b.stage for cid, b in s.bonds.items() if b.met}
        r.flags = sorted(s.flags)
        r.married_day = s.flags.get("married", -1)
        r.rival_day = s.rival.arrived_day
        r.cookoff = s.rival.cookoff_result


def run(strategy: str, seed: int, verbose: bool = False) -> RunResult:
    return Bot(STRATEGIES[strategy], seed, verbose).run()


def matrix(seeds: range = range(6)) -> None:
    print(f"{'strategy':10} {'seed':>4} {'ending':16} {'day':>4} {'t1':>4} {'t2':>4} {'t3':>4} {'t4':>4} {'cott':>4} {'wed':>4} "
          f"{'rival':>5} {'cook':>5} {'cash':>9} {'minc':>8} {'hrth':>5} {'rep':>5}  stages")
    for name in STRATEGIES:
        for seed in seeds:
            r = run(name, seed)
            td = r.tier_days
            stages = ",".join(f"{k[:3]}:{v[:4]}" for k, v in r.stages.items() if k in ("clara", "sarah", "victoria"))
            print(f"{name:10} {seed:4d} {r.ending:16} {r.day:4d} {td.get(1, -1):4d} {td.get(2, -1):4d} {td.get(3, -1):4d} {td.get(4, -1):4d} "
                  f"{r.cottage_day:4d} {r.married_day:4d} {r.rival_day:5d} {r.cookoff[:5]:>5} {r.cash:9.0f} {r.min_cash:8.0f} "
                  f"{r.hearth:5.1f} {r.rep:5.1f}  {stages}")


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        res = run(sys.argv[1], int(sys.argv[2]), verbose=True)
        print("ENDING:", res.ending, "day", res.day, "stages", res.stages)
    else:
        matrix()
