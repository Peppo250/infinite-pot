"""Keeping the place, catching a chill, energy, decor, rearranging furniture and the sandbox."""
import random

import numpy as np
import pytest

from game.core import business as biz
from game.core import config, debug, health, upkeep
from game.core.game import Game


def fresh() -> Game:
    g = Game(seed=7, name="Tester")
    g.scene_queue.clear()
    return g


# ---------------------------------------------------------------- upkeep
def test_a_new_pitch_starts_overgrown_and_can_be_tidied():
    g = fresh()
    s = g.s
    assert upkeep.dirty_sites(s), "day one should show weeds to pull"
    before = upkeep.appeal_factor(s)
    e0, m0 = s.player.energy, g.minute
    out = g.tend("weeds")
    assert out and all(s.business.mess[sid] == 0 for sid, k in upkeep.sites(s) if k == "weeds")
    assert s.player.energy < e0 and g.minute > m0, "tidying costs time and energy"
    assert upkeep.appeal_factor(s) > before


def test_morning_chores_push_back_opening_time():
    g = fresh()
    lo0, _ = g.plan_limits()
    g.tend("weeds")
    g.tend("litter")
    lo1, _ = g.plan_limits()
    assert lo1 >= lo0 and lo1 * 60 >= g.minute


def test_mess_grows_with_service_and_time():
    g = fresh()
    s = g.s
    for sid, _ in upkeep.sites(s):
        s.business.mess[sid] = 0.0
    rng = random.Random(1)
    for _ in range(6):
        upkeep.night(s, rng, served=60, weather="Clear")
    assert upkeep.dirty_sites(s), "litter and weeds come back"
    assert upkeep.cleanliness(s) < 1.0


def test_puddles_follow_the_rain_and_dry():
    g = fresh()
    s = g.s
    rng = random.Random(2)
    upkeep.night(s, rng, 0, "Rain")
    assert upkeep.visible(s, "street_puddle")
    for _ in range(3):
        upkeep.night(s, rng, 0, "Clear")
    assert not upkeep.visible(s, "street_puddle")


def test_projects_stay_done_and_help():
    g = fresh()
    s = g.s
    s.player.cash = 500
    seats0 = biz.seats(s)
    g.do_project("mend_bench")
    assert "mend_bench" in s.business.projects
    assert biz.seats(s) == seats0 + 3
    a0 = biz.appeal_factors(s, 12.0, [])["upgrades"]
    s.player.energy = 90
    g.do_project("clear_verge")
    assert biz.appeal_factors(s, 12.0, [])["upgrades"] > a0
    assert not any(a.aid == "project:mend_bench" for a in g.upkeep_actions())


def test_only_at_the_business():
    g = fresh()
    g.start_day("off")
    g.travel("riverside")
    assert g.upkeep_actions() == []
    with pytest.raises(ValueError):
        g.tend("weeds")


def test_filth_brings_the_inspector():
    g = fresh()
    s = g.s
    s.business.tier = 2
    upkeep.ensure(s)
    for sid, _ in upkeep.sites(s):
        s.business.mess[sid] = 1.0
    cash = s.player.cash
    fined = False
    rng = random.Random(3)
    for _ in range(20):
        notes = upkeep.night(s, rng, 0, "Clear")
        if any("inspector" in n for n in notes):
            fined = True
            break
    assert fined and s.player.cash < cash


# ---------------------------------------------------------------- energy
def test_early_days_drain_you():
    g = fresh()
    for sid in list(g.s.business.mess):
        g.s.business.mess[sid] = 0.0
    g.start_day("work", 8, 17)
    while g.phase == "service":
        g.service_tick()
        g.scene_queue.clear()
    assert g.s.player.energy < 40, "a full day at the cart should leave you spent"


# ---------------------------------------------------------------- sickness
def test_sleeping_out_in_the_rain_can_make_you_sick():
    sick = 0
    for seed in range(20):
        g = Game(seed=seed, name="T")
        g.scene_queue.clear()
        g.start_day("off")
        g.s.world.weather = "Storm"
        g.travel("shop")
        g.sleep()
        sick += g.s.player.sick_days > 0
    assert sick >= 8, "a storm night on the cot should often end in a fever"


def test_a_warm_bed_keeps_you_well():
    for seed in range(10):
        g = Game(seed=seed, name="T")
        g.scene_queue.clear()
        g.s.player.housing = "room"
        g.start_day("off")
        g.s.world.weather = "Storm"
        g.sleep()
        assert g.s.player.sick_days == 0


def test_a_bed_at_the_inn_for_one_night():
    g = fresh()
    g.start_day("off")
    g.s.world.weather = "Storm"
    g._advance(4 * 60)
    g.travel("tavern")
    acts = {a.aid: a for a in g.location_actions()}
    assert "inn_bed" in acts and acts["inn_bed"].enabled
    g.do_action("inn_bed")
    assert not health.sleeps_outdoors(g.s)
    assert any(a.aid == "sleep" for a in g.location_actions())


def test_sickness_slows_you_and_heals_with_rest():
    g = fresh()
    s = g.s
    sess = biz.start_service(s, 8, 17, True, [], 1.0)
    well, _ = biz.throughput_per_hour(s, sess, 12.0)
    s.player.sick_days = 2
    ill, _ = biz.throughput_per_hour(s, sess, 12.0)
    assert ill < well
    assert health.energy_mult(s) > 1.0
    s.player.housing = "room"
    g.start_day("off")
    g.sleep()
    assert s.player.sick_days == 0, "a quiet day and a warm bed cures it"
    assert s.player.energy <= config.section("health")["wake_cap"] + 1e-6 or s.player.sick_days == 0


def test_tonic_at_the_market():
    g = fresh()
    g.s.player.sick_days = 2
    g.start_day("off")
    g.travel("market")
    acts = {a.aid: a for a in g.location_actions()}
    assert "tonic" in acts
    g.do_action("tonic")
    assert g.s.player.sick_days == 1


# ---------------------------------------------------------------- decor & layout
def test_decor_buy_sell_and_caps():
    g = fresh()
    s = g.s
    s.player.cash = 5000
    g.buy_decor("fern", "shop")
    g.buy_decor("fern", "shop")
    assert s.business.decor_items == ["fern#1", "fern#2"]
    with pytest.raises(ValueError):
        g.buy_decor("armchair", "shop")   # home only
    with pytest.raises(ValueError):
        g.buy_decor("fern", "home")       # the cot has no walls
    for _ in range(config.section("decor_caps")["max_items"] - 2):
        g.buy_decor("lamp_post", "shop")
    with pytest.raises(ValueError):
        g.buy_decor("barrel", "shop")
    assert upkeep.decor_sum(s, "ambience", "shop") <= config.section("decor_caps")["ambience"] + 1e-9
    g.set_layout("street", "decor:fern#1", [10, 20, 1])
    g.sell_decor("fern#1", "shop")
    assert "decor:fern#1" not in s.layouts.get("street", {})


def test_layouts_survive_a_save():
    g = fresh()
    g.set_layout("cottage", "couch", [40, 50, 3])
    g2 = Game.from_json(g.to_json())
    assert g2.s.layouts["cottage"]["couch"] == [40.0, 50.0, 3.0]


def test_old_saves_load_with_the_new_systems():
    g = fresh()
    import json
    data = json.loads(g.to_json())
    st = data["state"]
    for k in ("layouts",):
        st.pop(k)
    for k in ("mess", "projects", "decor_items"):
        st["business"].pop(k)
    for k in ("sick_days", "sick_cause", "decor_items"):
        st["player"].pop(k)
    g2 = Game.from_json(json.dumps(data))
    assert g2.s.business.mess and g2.s.layouts == {} and g2.s.player.sick_days == 0


def test_movable_transforms_agree():
    from game.render3d import layout, scenedef
    scenedef._register()
    b = scenedef.BUILDERS["shop"]()
    d = b.compile()
    m = next(x for x in d["movables"] if x["info"]["key"] == "table0")
    info = m["info"]
    for r in range(4):
        pos = [30, 40, r]
        mat = layout.model(info, pos)
        w = layout.placed(info, pos)
        for s_local, s_world in zip(info["seats"], w["seats"]):
            p = mat @ np.array([s_local["x"], 0, s_local["z"], 1.0])
            assert abs(p[0] - s_world["x"]) < 1e-6 and abs(p[2] - s_world["z"]) < 1e-6
        # The rotated mesh stays inside the reported box.
        v = m["mesh"][:, :3]
        pts = (mat @ np.c_[v, np.ones(len(v))].T).T
        x0, y0, z0, x1, y1, z1 = w["box"]
        assert pts[:, 0].min() >= x0 - 1e-4 and pts[:, 0].max() <= x1 + 1e-4
        assert pts[:, 2].min() >= z0 - 1e-4 and pts[:, 2].max() <= z1 + 1e-4


@pytest.mark.parametrize("sid", ["street", "stall", "shop", "restaurant", "room", "cottage"])
def test_default_furniture_fits_and_moves(sid):
    from game.render3d.stage import Stage
    st = Stage()
    st.set_scene(sid, lambda r: True)
    assert st.placed, f"{sid} has nothing to move"
    for p in st.placed:
        assert p["m"]["mask"].shape[0] > 0
    # Pick one up and try a few spots: some fit, the walls never do.
    p = next(q for q in st.placed if not q["m"]["info"].get("flat"))
    st.arrange_begin()
    st.arrange_pick(p["key"])
    assert not st._fits(p["key"], [0, 0, 0])
    saved = {}
    st.layout_get = lambda s: saved
    st.layout_set = lambda s, k, pos: saved.__setitem__(k, pos)
    sx, _, sz = st.base_meta["size"]
    ok = None
    for x in range(4, sx - 20, 4):
        for z in range(4, sz - 20, 4):
            if st._fits(p["key"], [x, z, 1]):
                ok = [x, z, 1]
                break
        if ok:
            break
    assert ok, f"{sid}: {p['key']} fits nowhere"
    st.arrange["pos"], st.arrange["valid"] = ok, True
    assert st.arrange_click(-1, -1) == "placed"
    assert saved[p["key"]] == ok
    moved = next(q for q in st.placed if q["key"] == p["key"])
    assert moved["pos"] == ok


def test_new_decor_finds_its_own_place():
    from game.render3d.stage import Stage
    st = Stage()
    saved = {}
    st.layout_get = lambda s: saved
    st.layout_set = lambda s, k, pos: saved.__setitem__(k, pos)
    st.decor_get = lambda s: [("fern#1", "fern", "Fern"), ("lamp_post#1", "lamp_post", "Lantern"), ("bench#1", "bench", "Bench")]
    st.set_scene("shop", lambda r: True)
    keys = {p["key"] for p in st.placed}
    assert {"decor:fern#1", "decor:lamp_post#1", "decor:bench#1"} <= keys
    assert set(saved) >= {"decor:fern#1", "decor:lamp_post#1", "decor:bench#1"}
    assert any(L.get("tag") == "lamp" or L["r"] >= 30 for L in st.meta["lights"])


# ---------------------------------------------------------------- sandbox
@pytest.mark.parametrize("tier", [0, 1, 2, 3, 4])
def test_sandbox_reaches_every_stage(tier):
    housing = ["cot", "cot", "room", "cottage", "cottage"][tier]
    g = debug.new_game({"tier": tier, "housing": housing, "phase": "free", "location": "shop", "hour": 18,
                        "upgrades": "this tier", "staff": 4, "decor": True, "furniture": True,
                        "partner": "clara", "partner_stage": "Married" if tier == 4 else "Partner", "rival": tier >= 3})
    s = g.s
    assert s.business.tier == tier and s.player.housing == housing and g.phase == "free" and g.location == "shop"
    assert s.flags.get("sandbox")
    assert len(s.business.staff) == config.tier(tier)["max_staff"]
    g.sleep()
    assert g.phase in ("morning", "ended")


def test_sandbox_service_and_live_edit():
    g = debug.new_game({"tier": 2, "phase": "service", "hour": 11})
    assert g.phase == "service" and g.session is not None
    debug.apply(g, dict(debug.options_from(g), phase="morning", cash=1234, weather="Snow", sick=2))
    assert g.phase == "morning" and g.s.player.cash == 1234 and g.s.world.weather == "Snow" and g.s.player.sick_days == 2
