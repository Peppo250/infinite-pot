"""Developer sandbox: jump to any stage of a life, with whatever numbers you like.

    g = debug.new_game({"tier": 3, "housing": "cottage", "cash": 2500, "partner": "clara"})
    debug.apply(g, {"weather": "Snow", "hour": 21})

Sandbox games are flagged so they never overwrite the autosave.
"""
from __future__ import annotations

from typing import Any, Optional

from . import business as biz
from . import config, people, upkeep
from .game import LOCATIONS, Game

ROMANCES = ("clara", "sarah", "victoria")
FRIENDS = ("barnaby", "garrick", "lily", "martha", "toby")
STAGE_FACETS = {"Dating": 52.0, "Partner": 68.0, "Engaged": 82.0, "Married": 88.0}

DEFAULTS: dict[str, Any] = {
    "tier": 0, "housing": "cot", "day": 1, "phase": "morning", "location": "shop", "hour": 9.0, "weather": "Clear",
    "cash": 60.0, "energy": 90.0, "hearth": 45.0, "rep": 25.0, "upgrades": "none", "furniture": False, "decor": False,
    "staff": 0, "partner": "", "partner_stage": "Partner", "friends": False, "rival": False, "sick": 0,
    "mess": "as is", "projects": "none",
}

CHOICES: dict[str, list] = {
    "tier": [0, 1, 2, 3, 4],
    "housing": ["cot", "room", "cottage"],
    "phase": ["morning", "free", "service"],
    "location": list(LOCATIONS),
    "weather": ["Clear", "Cloudy", "Rain", "Storm", "Fog", "Snow"],
    "upgrades": ["none", "this tier", "all"],
    "partner": ["", *ROMANCES],
    "partner_stage": ["Dating", "Partner", "Engaged", "Married"],
    "mess": ["as is", "clean", "messy"],
    "projects": ["none", "all"],
}


def options_from(game: Game) -> dict[str, Any]:
    """The current game expressed as sandbox options (to edit a live game)."""
    s = game.s
    pid = people.main_partner(s) or ""
    return {
        "tier": s.business.tier, "housing": s.player.housing, "day": game.day, "phase": game.phase if game.phase != "ended" else "free",
        "location": game.location, "hour": round(game.hour * 4) / 4, "weather": s.world.weather,
        "cash": round(s.player.cash), "energy": round(s.player.energy), "hearth": round(s.player.hearth),
        "rep": round(s.business.reputation), "upgrades": "none", "furniture": False, "decor": False,
        "staff": len(s.business.staff), "partner": pid, "partner_stage": people.bond(s, pid).stage if pid else "Partner",
        "friends": False, "rival": s.rival.active, "sick": s.player.sick_days, "mess": "as is", "projects": "none",
    }


def new_game(opts: dict, name: str = "Rin", look: int = 0, pronoun: str = "they", seed: Optional[int] = None) -> Game:
    g = Game(seed=seed, name=name, look=look, pronoun=pronoun)
    g.scene_queue.clear()
    g.s.flags["sandbox"] = 1
    g.s.flags["prologue_done"] = 1
    for cid in g.s.bonds:
        people.bond(g.s, cid).met = True
    apply(g, dict(DEFAULTS, **opts))
    return g


def apply(g: Game, opts: dict) -> list[str]:
    """Bend the game to the given options. Returns a short summary."""
    s = g.s
    o = dict(DEFAULTS, **opts)
    out: list[str] = []
    g.session = None
    g.scene_queue.clear()
    # The calendar.
    s.world.day = max(1, min(config.section("clock")["max_days"], int(o["day"])))
    s.world.weather = o["weather"]
    # The business.
    t = max(0, min(config.max_tier(), int(o["tier"])))
    s.business.tier = t
    for k in range(1, t + 1):
        s.flags.setdefault(f"tier_{k}", s.world.day)
    lo, hi = biz.price_range(s)
    s.business.price = round((lo + (hi - lo) * 0.45) * 4) / 4
    s.business.decor = 100.0
    if o["upgrades"] != "none":
        for u in config.upgrades():
            if (o["upgrades"] == "all" or u["tier"] <= t) and u["id"] not in s.business.upgrades:
                s.business.upgrades.append(u["id"])
    cap = config.tier(t)["max_staff"]
    want = max(0, min(cap, int(o["staff"])))
    while len(s.business.staff) > want:
        s.business.staff.pop()
    guard = 0
    while len(s.business.staff) < want and guard < 10:
        guard += 1
        if not s.business.candidates:
            g._refresh_candidates(force=True)
        c = s.business.candidates.pop(0)
        s.business.staff.append(c)
    upkeep.ensure(s)
    if o["mess"] == "clean":
        for sid, _ in upkeep.sites(s):
            s.business.mess[sid] = 0.0
    elif o["mess"] == "messy":
        for sid, kind in upkeep.sites(s):
            s.business.mess[sid] = 0.9
    if o["projects"] == "all":
        for p in config.section("projects"):
            if p["id"] not in s.business.projects:
                s.business.projects.append(p["id"])
    # Home.
    s.player.housing = o["housing"]
    if s.player.housing == "cottage":
        s.flags.setdefault("owns_cottage", s.world.day)
    if o["furniture"]:
        s.player.furniture = [f["id"] for f in config.furniture_list()]
    if o["decor"]:
        for d in config.decor_list():
            if d["where"] in ("shop", "both") and not any(i.startswith(d["id"] + "#") for i in s.business.decor_items):
                s.business.decor_items.append(f"{d['id']}#1")
            if d["where"] in ("home", "both") and not any(i.startswith(d["id"] + "#") for i in s.player.decor_items):
                s.player.decor_items.append(f"{d['id']}#1")
        lim = config.section("decor_caps")["max_items"]
        s.business.decor_items = s.business.decor_items[:lim]
        s.player.decor_items = s.player.decor_items[:lim]
    # You.
    s.player.cash = float(o["cash"])
    s.player.energy = max(0.0, min(s.player.max_energy, float(o["energy"])))
    s.player.hearth = max(0.0, min(100.0, float(o["hearth"])))
    s.business.reputation = max(0.0, min(100.0, float(o["rep"])))
    s.player.sick_days = max(0, int(o["sick"]))
    s.player.sick_cause = "the sandbox" if s.player.sick_days else ""
    # People.
    if o["friends"]:
        for cid in FRIENDS:
            b = people.bond(s, cid)
            b.met = True
            b.friendship = max(b.friendship, 45.0)
            people.refresh_stage(b)
    if o["partner"]:
        cid = o["partner"]
        for other in ROMANCES:
            if other != cid and people.bond(s, other).stage in people.ROMANTIC_STAGES:
                people.bond(s, other).stage = "Friend"
        b = people.bond(s, cid)
        b.met = True
        v = STAGE_FACETS.get(o["partner_stage"], 68.0)
        for f in ("trust", "comfort", "spark", "respect"):
            setattr(b, f, max(getattr(b, f), v))
        b.last_contact_day = s.world.day
        g.set_stage(cid, o["partner_stage"])
        if o["partner_stage"] in ("Engaged", "Married"):
            s.player.has_ring = True
    # The rival.
    if o["rival"] and not s.rival.active:
        rc = config.section("rival")
        s.rival.active = True
        s.rival.arrived_day = s.world.day
        s.rival.next_move_day = s.world.day + rc["move_interval"][0]
        s.rival.cookoff_day = s.world.day + rc["cookoff_after_days"]
        s.flags["rival_arrived"] = s.world.day
    elif not o["rival"] and s.rival.active:
        s.rival.active = False
        s.flags.pop("rival_arrived", None)
    # Where and when.
    w = s.world
    g._begin_ledger()
    phase = o["phase"]
    if phase == "morning":
        w.phase = "morning"
        w.location = "home"
        w.minute = int(config.section("clock")["wake_hour"] * 60)
    elif phase == "service":
        w.phase = "morning"
        w.location = "home"
        w.minute = int(config.section("clock")["wake_hour"] * 60)
        oh = max(config.section("clock")["earliest_open"], min(20.0, float(o["hour"])))
        g.start_day("work", oh, min(config.section("clock")["latest_close"], oh + 8))
        g.scene_queue.clear()
    else:
        w.phase = "free"
        loc = o["location"]
        if LOCATIONS.get(loc, {}).get("flag") and LOCATIONS[loc]["flag"] not in s.flags:
            loc = "shop"
        w.location = loc
        w.minute = int(float(o["hour"]) * 60)
    g.toasts.clear()
    out.append(f"Day {w.day} · {config.tier(t)['short']} · {s.player.housing} · {w.phase} at {w.location}")
    return out
