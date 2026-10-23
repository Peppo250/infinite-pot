"""Content lint: every scene in the game is well-formed and playable down every branch.

Static checks walk every node (speakers, expressions, effect and condition
keys, text placeholders). Dynamic checks play each scene repeatedly, taking
a different option at each choice, on a fresh game, so a typo in any
effect or condition surfaces here rather than in somebody's evening.
"""
import string

import pytest

from game.content import characters as C
from game.content import dates, dialogue, endings, events, gazette, hearts, rival, story
from game.core import config, people
from game.core.game import LOCATIONS, Game
from game.core.scenes import ScenePlayer

EFFECT_KEYS = {"cash", "cash_note", "energy", "hearth", "rep", "decor", "time", "rel", "bond", "hurt", "flag", "unflag",
               "memory", "stage", "appointment", "promise", "gift", "staff_morale", "kids_fed", "met", "rival_respect",
               "call", "scene", "toast", "journal"}
COND_KEYS = {"flag", "not_flag", "any_flag", "min_cash", "max_cash", "min_energy", "min_rep", "max_rep", "min_hearth",
             "max_hearth", "tier_min", "tier_max", "min_day", "max_day", "housing", "stage", "not_stage", "affection",
             "max_affection", "facet", "has_staff", "staff_present", "best_staff_skill", "rival_active", "weather",
             "not_weather", "season", "weekday", "min_hour", "max_hour", "has_partner", "committed", "married", "has_ring",
             "has_gift", "has_upgrade", "has_furniture", "worked_hours_min", "chance", "present", "location",
             "dating_banned", "kids_fed_min", "friends_min", "min_staff", "loan", "phase", "cookoff"}
PLACEHOLDERS = {"name", "they", "them", "their", "They", "Their", "themself", "shop", "day", "season", "weekday", "time",
                "partner", "price", "rep", "cash", "rival", "are", "were"}
SPEAKERS = set(C.CHARACTERS) | {"you", "note"}
CALLS = {n[3:] for n in dir(Game) if n.startswith("fx_")}


def walk(nodes, out):
    for n in nodes:
        out.append(n)
        if "choice" in n:
            for o in n["choice"]:
                out.append({"_option": o})
                walk(o.get("then", []), out)
        if "then" in n and "choice" not in n:
            walk(n.get("then", []), out)
            walk(n.get("else", []), out)
        if "pick" in n:
            for br in n["pick"]:
                walk(br, out)


def lint_scene(sc: dict) -> list[str]:
    errs = []
    nodes: list = []
    walk(sc["nodes"], nodes)
    fmt = string.Formatter()

    def text_ok(t: str, where: str):
        for _, field, _, _ in fmt.parse(t):
            if field is not None and field not in PLACEHOLDERS:
                errs.append(f"{sc['id']}: unknown placeholder {{{field}}} in {where}")

    def effects_ok(fx: dict):
        for k, v in fx.items():
            if k not in EFFECT_KEYS:
                errs.append(f"{sc['id']}: unknown effect '{k}'")
            if k == "call":
                calls = v if isinstance(v, list) and v and isinstance(v[0], list) else [v]
                for c in calls:
                    name = c[0] if isinstance(c, list) else c
                    if name not in CALLS:
                        errs.append(f"{sc['id']}: unknown call '{name}'")
            if k in ("rel", "bond", "hurt", "stage"):
                for cid in v:
                    if cid != "@" and cid not in C.CHARACTERS:
                        errs.append(f"{sc['id']}: unknown character '{cid}' in {k}")
            if k == "gift":
                for gid in v:
                    config.gift(gid)

    def cond_ok(cd: dict):
        for k in cd:
            if k not in COND_KEYS:
                errs.append(f"{sc['id']}: unknown condition '{k}'")

    for n in nodes:
        if "_option" in n:
            o = n["_option"]
            text_ok(o["text"], "option")
            if o.get("tone") and o["tone"] not in C.TONES:
                errs.append(f"{sc['id']}: unknown tone {o['tone']}")
            effects_ok(o.get("effects", {}))
            cond_ok(o.get("if", {}))
            cond_ok(o.get("req", {}))
            continue
        if "say" in n:
            if n["say"] not in SPEAKERS:
                errs.append(f"{sc['id']}: unknown speaker {n['say']}")
            elif n["say"] in C.CHARACTERS:
                exprs = C.CHARACTERS[n["say"]].expressions
                alias = {"laugh": "happy", "shy": "happy", "angry": "sad", "thoughtful": "neutral", "surprised": "neutral"}
                if n["expr"] not in exprs and alias.get(n["expr"], "neutral") not in exprs:
                    errs.append(f"{sc['id']}: {n['say']} has no expression {n['expr']}")
            text_ok(n["text"], "line")
        if "narrate" in n:
            text_ok(n["narrate"], "narration")
        if "effects" in n:
            effects_ok(n["effects"])
        if "if" in n and isinstance(n["if"], dict):
            cond_ok(n["if"])
    return errs


def play_all_branches(make_scene, setup=None, rounds: int = 4) -> None:
    """Play a scene `rounds` times, taking option k (mod n) at every choice."""
    for k in range(rounds):
        g = Game(seed=100 + k)
        g.scene_queue.clear()
        if setup:
            setup(g)
        sc = make_scene(g)
        if sc is None:
            continue
        sp = ScenePlayer(g, sc)

        def picker(beat, k=k):
            enabled = [c for c in beat.choices if c.enabled]
            return enabled[k % len(enabled)].index
        sp.auto_play(picker)
        assert sp.finished


def rich(g: Game) -> None:
    """A mid-game state where most conditions can be met."""
    s = g.s
    s.player.cash = 5000
    s.player.hearth = 70
    s.business.tier = 3
    s.business.reputation = 70
    for cid in C.CHARACTERS:
        people.bond(s, cid).met = True


ALL_SCENES = []


def _collect():
    out = []
    g = Game(seed=1)
    out.append(("prologue", lambda g: story.prologue()))
    for loc in LOCATIONS:
        out.append((f"arrive_{loc}", lambda g, l=loc: story.arrival_scene(g, l)))
    out += [("home", story.home_moment), ("journal", story.journal_scene), ("pot", story.pot_scene),
            ("round", story.buy_round_scene), ("gossip", story.gossip_scene), ("records", story.records_scene),
            ("bistro", story.bistro_dinner), ("cottage", story.cottage_scene), ("collapse", story.collapse_scene),
            ("rival_arrival", story.rival_arrival), ("gazette", story.gazette), ("cookoff", rival.cookoff)]
    for at_home in (True, False):
        out.append((f"stars_{at_home}", lambda g, h=at_home: story.stargaze_scene(g, h)))
    for loc in ("docks", "riverside", "hilltop"):
        out.append((f"ambient_{loc}", lambda g, l=loc: story.ambient_scene(g, l)))
    for t in range(1, 5):
        out.append((f"tier_{t}", lambda g, t=t: story.tier_up_scene(g, t)))
    for cid in C.ROMANCEABLE:
        out.append((f"spouse_{cid}", lambda g, c=cid: story.spouse_evening(g, c)))
        out.append((f"proposal_{cid}", lambda g, c=cid: hearts.proposal(g, c)))
        out.append((f"wedding_{cid}", lambda g, c=cid: hearts.wedding(g, c)))
        for loc in list(story.DATE_PREFS[cid]):
            for planned in (True, False):
                out.append((f"date_{cid}_{loc}_{planned}", lambda g, c=cid, l=loc, p=planned: story.date_scene(g, c, l, p)))
    out.append(("scandal", lambda g: story.scandal_scene(g, ["clara", "sarah"], "tavern")))
    for cid, arc in hearts.HEARTS.items():
        for h in arc:
            out.append((h["id"], h["build"]))
    for e in events.EVENTS:
        out.append((f"event_{e['id']}", e["build"]))
    for cid in C.CHARACTERS:
        out.append((f"drink_{cid}", lambda g, c=cid: dialogue.drink_scene(g, c, [])))
        for gid in ("wildflowers", "paints", "ledger"):
            for verdict in ("love", "like", "neutral", "dislike"):
                out.append((f"gift_{cid}_{gid}_{verdict}", lambda g, c=cid, x=gid, v=verdict: dialogue.gift_scene(g, c, x, v, [])))
    return out


SCENES = _collect()


def needs_setup(name: str):
    def setup(g):
        rich(g)
        s = g.s
        if name.startswith(("anniversary", "event_anniversary", "event_partner_crisis", "event_visit")):
            people.bond(s, "clara").stage = "Partner"
            people.bond(s, "clara").partner_since = 1
            g.s.world.day = 40
        if name in ("event_staff_squabble",):
            from game.core.state import StaffMember
            for i in range(2):
                s.business.staff.append(StaffMember(uid=f"s{i}", name=f"S{i}", look=0, skill=0.5, reliability=1, wage=30, trait="Steady"))
        if name == "event_festival":
            s.world.day = 18
        if name.startswith(("event_smear", "event_sabotage", "event_rival_poach", "cookoff")):
            s.rival.active = True
            s.flags["rival_arrived"] = 1
        if name.startswith("wedding"):
            for c in C.ROMANCEABLE:
                people.bond(s, c).stage = "Engaged"
    return setup


@pytest.mark.parametrize("name,maker", SCENES, ids=[n for n, _ in SCENES])
def test_scene_is_well_formed_and_playable(name, maker):
    g = Game(seed=7)
    g.scene_queue.clear()
    needs_setup(name)(g)
    sc = maker(g)
    if sc is None:
        pytest.skip("scene not applicable in this state")
    errs = lint_scene(sc)
    assert not errs, "\n".join(errs)
    play_all_branches(maker, needs_setup(name))


@pytest.mark.parametrize("cid", list(dialogue.TOPICS))
def test_every_topic_lints_and_plays(cid):
    for t in dialogue.TOPICS[cid]:
        sc = {"id": t["id"], "nodes": t["nodes"], "focus": cid}
        errs = lint_scene(sc)
        assert not errs, "\n".join(errs)
        for k in range(3):
            g = Game(seed=k)
            g.scene_queue.clear()
            rich(g)
            sp = ScenePlayer(g, sc)
            sp.auto_play(lambda beat, k=k: [c for c in beat.choices if c.enabled][k % len([c for c in beat.choices if c.enabled])].index)


def test_greetings_cover_every_character():
    g = Game(seed=3)
    g.scene_queue.clear()
    rich(g)
    for cid in C.CHARACTERS:
        node = dialogue.greeting(g, cid)
        assert node["text"]


def test_epilogues_exist_for_every_ending():
    for eid in endings.TITLES:
        g = Game(seed=4)
        rich(g)
        slides = endings.epilogue(g, eid)
        assert slides and all(sl["lines"] for sl in slides)


def test_character_data_is_consistent():
    gift_ids = {gf["id"] for gf in config.gifts()}
    for c in C.CHARACTERS.values():
        for gid in c.loves + c.likes + c.dislikes:
            assert gid in gift_ids, f"{c.cid} references unknown gift {gid}"
        for r in c.schedule:
            assert r.location in LOCATIONS, f"{c.cid} scheduled at unknown place {r.location}"
        for tone in c.tones:
            assert tone in C.TONES


def test_talk_builds_for_everyone_at_every_stage():
    for stage in ("Acquaintance", "Friend", "Close", "Dating", "Partner", "Married", "Ex"):
        g = Game(seed=11)
        g.scene_queue.clear()
        rich(g)
        for cid in C.CHARACTERS:
            b = people.bond(g.s, cid)
            b.stage = stage if C.CHARACTERS[cid].romanceable or stage in ("Acquaintance", "Friend", "Close") else "Friend"
            sp = g.talk(cid)
            sp.auto_play()
            assert sp.finished
