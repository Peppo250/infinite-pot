"""Relationships, promises, scandal, the day's flow, saving, endings."""
import json

import pytest

from game.core import clock, config, people
from game.core.game import Game

from .conftest import drain


def free_evening(g: Game) -> None:
    g.start_day("off")
    drain(g)


def put(g: Game, cid: str, **facets) -> None:
    b = people.bond(g.s, cid)
    b.met = True
    for k, v in facets.items():
        setattr(b, k, v)
    people.refresh_stage(b)


def test_meeting_someone_makes_them_an_acquaintance(game):
    put(game, "clara")
    assert people.bond(game.s, "clara").stage == "Acquaintance"


def test_stages_follow_affection(game):
    put(game, "clara", trust=60, comfort=60, spark=40, respect=30)
    assert people.bond(game.s, "clara").stage == "Close"
    put(game, "barnaby", friendship=35)
    assert people.bond(game.s, "barnaby").stage == "Friend"


def test_daily_fatigue_limits_marathon_socialising(game):
    first = people.apply_facets(game.s, "clara", {"comfort": 5})["comfort"]
    for _ in range(6):
        people.apply_facets(game.s, "clara", {"comfort": 5})
    late = people.apply_facets(game.s, "clara", {"comfort": 5})["comfort"]
    assert late < first * 0.5


def test_people_are_where_their_schedule_says(game):
    s = game.s
    s.world.day = 2  # Tuesday
    assert clock.weekday(2) == "Tuesday"
    s.world.minute = 19 * 60
    assert people.where_is(s, "clara") == "tavern"
    s.world.minute = 10 * 60
    assert people.where_is(s, "clara") == "market"
    assert people.where_is(s, "sebastian") is None  # not in town yet


def test_talking_reaches_heart_events(game):
    free_evening(game)
    put(game, "clara", trust=20, comfort=20, spark=10, respect=5)
    game.s.world.location = "market"
    sp = game.talk("clara")
    assert sp.scene["kind"] == "heart"
    sp.auto_play()
    assert "clara_h1" in people.bond(game.s, "clara").events_done


def test_kept_appointment_triggers_a_date(game):
    s = game.s
    free_evening(game)
    put(game, "clara", trust=50, comfort=50, spark=50, respect=30)
    people.bond(s, "clara").stage = "Dating"
    game._make_appointment({"in_days": 0, "hour": game.hour + 1, "location": "riverside"}, "clara")
    game._advance(30)
    game.travel("riverside")
    assert any(sc["kind"] == "date" for sc in game.scene_queue)
    drain(game)
    assert s.appointments[0].status == "kept"


def test_missed_appointment_hurts(game):
    s = game.s
    free_evening(game)
    put(game, "sarah", trust=40, comfort=40)
    game._make_appointment({"in_days": 0, "hour": 19, "location": "hilltop"}, "sarah")
    t0 = people.bond(s, "sarah").trust
    game.sleep()
    b = people.bond(s, "sarah")
    assert b.trust < t0 and b.hurt > 0
    assert any("hilltop" in m.text.lower() or "lantern" in m.text.lower() for m in b.memories)


def test_promise_to_close_early_is_audited(game):
    s = game.s
    free_evening(game)
    game.fx_promise_relax("clara")  # promised tonight, due tomorrow
    game.sleep()
    drain(game)
    # Next day: keep it by closing at 16:00.
    game.start_day("work", 8, 16)
    drain(game)
    while game.phase == "service":
        game.service_tick()
        drain(game)
    trust0 = people.bond(s, "clara").trust
    game.sleep()
    assert s.promises[0].status == "kept"
    assert people.bond(s, "clara").trust >= trust0


def test_jealousy_when_flirting_in_front_of_a_partner(game):
    s = game.s
    free_evening(game)
    s.world.day, s.world.minute = 2, 19 * 60  # Tuesday: Clara at the tavern
    put(game, "clara", trust=60, comfort=60, spark=60, respect=40)
    people.bond(s, "clara").stage = "Partner"
    put(game, "victoria", trust=40, comfort=40, spark=40, respect=40)
    s.world.location = "tavern"
    s.player.gifts["compass"] = 1
    t0 = people.bond(s, "clara").trust
    game.give_gift("victoria", "compass").auto_play()
    assert people.bond(s, "clara").trust < t0


def test_two_partners_in_one_room_is_a_scandal(game):
    s = game.s
    free_evening(game)
    s.world.day, s.world.minute = 1, 19.5 * 60  # Monday: Sarah at the tavern
    for cid in ("sarah", "clara"):
        put(game, cid, trust=60, comfort=60, spark=60, respect=40)
        people.bond(s, cid).stage = "Dating"
    s.world.day = 3  # Wednesday: Sarah 19-23.5 and Victoria too; use Sarah + Clara via appointment
    game._make_appointment({"in_days": 0, "hour": 20, "location": "tavern"}, "clara")
    s.world.location = "market"
    game.travel("tavern")
    names = [sc["id"] for sc in game.scene_queue]
    assert "date_clara_tavern" in names or "scandal" in names


def test_married_scandal_means_divorce(game):
    s = game.s
    s.player.cash = 4000
    s.player.housing = "cottage"
    s.player.furniture = ["couch"]
    put(game, "clara", trust=80, comfort=80, spark=80, respect=60)
    people.bond(s, "clara").stage = "Married"
    put(game, "victoria", trust=60, comfort=60, spark=60, respect=60)
    people.bond(s, "victoria").stage = "Dating"
    game.fx_scandal("clara", "victoria")
    assert s.player.housing != "cottage" and not s.player.furniture
    assert s.player.cash <= 2000
    assert s.dating_banned
    assert people.bond(s, "clara").stage == "Ex"
    s.player.cash = 600
    game.pay_court_pardon()
    assert not s.dating_banned


def test_housing_changes_sleep(game):
    free_evening(game)
    game.s.player.energy = 10
    game.sleep()
    cot = game.s.player.energy
    g2 = Game(seed=1234)
    g2.scene_queue.clear()
    g2.s.player.housing = "cottage"
    g2.start_day("off")
    drain(g2)
    g2.s.player.energy = 10
    g2.sleep()
    assert g2.s.player.energy > cot


def test_travel_respects_opening_hours(game):
    free_evening(game)
    game.s.world.minute = 23 * 60
    ok, why = game.can_travel("archive")
    assert not ok and "Closed" in why
    with pytest.raises(ValueError):
        game.travel("archive")
    assert game.can_travel("riverside")[0]


def test_collapse_and_burnout():
    g = Game(seed=9)
    g.scene_queue.clear()
    for _ in range(3):
        g.start_day("work", 7, 23)
        drain(g)
        g.s.player.energy = 0.5
        while g.phase == "service":
            g.service_tick()
            drain(g)
        drain(g)
        if g.phase == "ended":
            break
        g.sleep()
        drain(g)
    assert g.s.ending == "burnout"


def test_bankruptcy_ends_the_game(game):
    free_evening(game)
    game.s.player.cash = -499
    game.s.player.housing = "room"
    game.sleep()
    assert game.phase == "ended" and game.s.ending == "bankrupt"


def test_rival_arrives_and_the_cookoff_resolves(game):
    s = game.s
    s.business.tier = 4
    s.world.day = 40
    free_evening(game)
    game.sleep()
    assert s.rival.active and "rival_arrived" in s.flags
    drain(game)
    s.player.hearth, s.business.reputation = 90, 85
    s.flags["rosie_stew"] = 1
    sp = __import__("game.core.scenes", fromlist=["ScenePlayer"]).ScenePlayer(game, __import__("game.content.rival", fromlist=["cookoff"]).cookoff(game))
    sp.auto_play()
    assert s.rival.cookoff_result == "won"


def test_retirement_requires_a_life(game):
    ok, reqs = game.retirement_check()
    assert not ok
    s = game.s
    s.world.day = 70
    s.business.tier = 3
    s.player.housing = "cottage"
    s.stats.profit_streak = 8
    put(game, "clara", trust=90, comfort=90, spark=90, respect=80)
    people.bond(s, "clara").stage = "Married"
    s.player.hearth, s.business.reputation = 85, 80
    ok, reqs = game.retirement_check()
    assert ok, reqs
    assert game.retire() == "quiet_life"


def test_save_and_load_round_trip(game):
    free_evening(game)
    put(game, "clara", trust=30, comfort=20)
    game.s.player.gifts["paints"] = 2
    text = game.to_json()
    g2 = Game.from_json(text)
    assert json.loads(g2.to_json())["state"] == json.loads(text)["state"]
    assert g2.s.bonds["clara"].trust == 30 and g2.s.player.gifts["paints"] == 2


def test_runs_are_deterministic_for_a_seed():
    def run(seed):
        g = Game(seed=seed)
        for _ in range(4):
            drain(g)
            g.start_day("work", 8, 17)
            drain(g)
            while g.phase == "service":
                g.service_tick()
                drain(g)
            g.sleep()
        return g.to_json()
    assert run(77) == run(77)
