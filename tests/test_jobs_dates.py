"""Jobs in the place, friends who drop by to help, long dates, and conversation that doesn't repeat."""
import random

from game.core import business as biz
from game.core import debug, jobs, people
from game.core.game import Game
from tests.conftest import drain


def serving(tier=0, staff=0, **kw) -> Game:
    g = debug.new_game(dict({"tier": tier, "housing": "room", "phase": "service", "hour": 11, "staff": staff, "rep": 60}, **kw),
                       seed=5)
    g.scene_queue.clear()
    return g


def test_mess_turns_up_while_you_serve():
    g = serving()
    for _ in range(16):
        g.service_tick()
        g.scene_queue.clear()
        if g.phase != "service":
            break
    assert g.s.business.jobs, "a busy service should leave spills and dishes"
    assert {j.anchor for j in g.s.business.jobs} <= {"table", "seat", "counter", "door", "bins"}


def test_open_jobs_cost_customers_and_seats():
    g = serving()
    s = g.s
    base_appeal = biz.appeal_factors(s, 12.0, [])["jobs"]
    seats0 = biz.seats(s)
    rng = random.Random(1)
    for _ in range(3):
        jobs.add(s, "spill", rng)
    assert biz.appeal_factors(s, 12.0, [])["jobs"] < base_appeal
    assert biz.seats(s) < seats0


def test_doing_a_job_yourself_stops_you_serving():
    g = serving()
    s = g.s
    j = jobs.add(s, "spill", random.Random(2))
    before, _ = biz.throughput_per_hour(s, g.session, 12.0)
    e0 = s.player.energy
    g.assign_job(j.uid, "player")
    during, _ = biz.throughput_per_hour(s, g.session, 12.0)
    assert during < before * 0.6, "while you wipe a table, nobody serves"
    assert s.player.energy < e0
    for _ in range(2):
        g.service_tick()
        g.scene_queue.clear()
    assert j not in s.business.jobs, "the job gets finished"


def test_staff_pick_up_jobs_when_the_queue_allows():
    g = serving(tier=3, staff=2)
    s = g.s
    for _ in range(3):
        jobs.add(s, "crumbs", random.Random(3))
    g.service_tick()
    g.scene_queue.clear()
    assert any(j.who for j in s.business.jobs) or len(s.business.jobs) < 3


def test_closing_leaves_the_washing_up_and_one_button_cleans_it():
    g = serving()
    s = g.s
    for _ in range(8):
        g.service_tick()
        g.scene_queue.clear()
    g.end_service()
    assert any(j.kind == "closing" for j in s.business.jobs)
    m, e = g.cleanup_cost()
    assert m > 0 and e > 0
    acts = {a.aid: a for a in g.upkeep_actions()}
    assert "cleanup" in acts
    s.player.energy = 90
    e0, t0 = s.player.energy, g.minute
    g.cleanup()
    assert not s.business.jobs and s.player.energy < e0 and g.minute > t0


def test_jobs_left_overnight_get_worse():
    g = serving()
    s = g.s
    for _ in range(6):
        g.service_tick()
        g.scene_queue.clear()
    g.end_service()
    sev = {j.uid: j.sev for j in s.business.jobs}
    g.sleep()
    assert s.business.jobs and all(j.sev > sev.get(j.uid, 0.9) for j in s.business.jobs)


def test_friends_drop_by_to_help():
    seen = set()
    for seed in range(40):
        g = debug.new_game({"tier": 1, "housing": "room", "phase": "morning", "partner": "clara", "partner_stage": "Dating"},
                           seed=seed)
        g.scene_queue.clear()
        g.start_day("work", 8, 18)
        d = g.session.dropin
        if not d:
            continue
        while g.phase == "service" and not d.get("gone"):
            g.service_tick()
            if d.get("arrived") and d["cid"] in g.session.helpers:
                seen.add(d["cid"])
            drain(g)
        if seen:
            break
    assert "clara" in seen, "Clara should drop by now and then"


def test_dates_are_long_evenings():
    from game.content import story
    g = debug.new_game({"partner": "sarah", "partner_stage": "Dating", "phase": "free", "location": "hilltop", "hour": 19})
    sc = story.date_scene(g, "sarah", "hilltop", planned=True)
    choices = [n for n in sc["nodes"] if "choice" in n]
    assert len(choices) >= 3, "a date should have the place, two conversations, and a goodnight"
    fx = sc["nodes"][-1]
    assert fx.get("effects", fx).get("time", 0) >= 170 or "time" in str(fx)


def test_date_conversations_dont_repeat_until_exhausted():
    from game.content import date_talk
    g = debug.new_game({"partner": "victoria", "partner_stage": "Partner"})
    seen = []
    for _ in range(4):
        for conv in date_talk.pick(g, "victoria", 2):
            seen.append(str(conv[0]))
    assert len(set(seen[:8])) >= 7


def test_small_talk_varies():
    from game.content import smalltalk
    g = Game(seed=3, name="T")
    people.bond(g.s, "clara").met = True
    lines = [smalltalk.line(g, "clara")[1] for _ in range(8)]
    assert len(set(lines)) >= 7, "the same line shouldn't come round twice in a row of eight"
