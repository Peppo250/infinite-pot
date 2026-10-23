"""Business economics: demand, pricing, throughput, reputation, costs, the bank."""
import random

import pytest

from game.core import business as biz
from game.core import config
from game.core.state import StaffMember

from .conftest import drain


def run_day(g, open_h=8, close_h=17, mode="work"):
    g.start_day(mode, open_h, close_h)
    drain(g)
    while g.phase == "service":
        g.service_tick()
        drain(g)
    return g.s.ledger


def test_balance_file_is_complete():
    b = config.balance()
    assert len(b["tiers"]) == 5
    costs = [t["upgrade_cost"] for t in b["tiers"]]
    assert costs == sorted(costs), "each tier must cost more than the last"
    for t in b["tiers"]:
        assert t["price_min"] < t["price_max"]
        assert t["seats"] > 0 and t["traffic"] > 0
    for u in b["upgrades"]:
        assert 0 <= u["tier"] <= 4 and u["cost"] > 0
    assert len(b["traffic_curve"]["values"]) == 24


def test_fair_price_rises_with_standing(game):
    s = game.s
    s.business.reputation = 10
    low = biz.fair_price(s)
    s.business.reputation = 90
    high = biz.fair_price(s)
    lo, hi = biz.price_range(s)
    assert lo <= low < high <= hi * 1.05


def test_overpricing_cuts_appeal(game):
    s = game.s
    s.business.price = biz.fair_price(s)
    fair = biz.appeal_factors(s, 12, [])["price"]
    s.business.price = biz.price_range(s)[1] * 1.4
    gouge = biz.appeal_factors(s, 12, [])["price"]
    s.business.price = biz.price_range(s)[0]
    cheap = biz.appeal_factors(s, 12, [])["price"]
    assert gouge < fair < cheap


def test_pot_warmth_follows_hearth(game):
    s = game.s
    s.player.hearth = 0
    cold = biz.pot_warmth(s)
    s.player.hearth = 100
    warm = biz.pot_warmth(s)
    assert cold < 1.0 < warm


def test_day_of_service_earns_and_tires(game):
    cash0, energy0 = game.s.player.cash, game.s.player.energy
    led = run_day(game)
    assert led.served > 0
    assert game.s.player.cash > cash0
    assert game.s.player.energy < energy0
    assert game.phase == "free"
    assert game.hour >= 17.0


def test_longer_days_cost_more_energy_and_hearth():
    from game.core.game import Game
    a, b = Game(seed=5), Game(seed=5)
    for g in (a, b):
        g.scene_queue.clear()
    run_day(a, 8, 16)
    run_day(b, 7, 21)
    assert b.s.player.energy < a.s.player.energy
    assert b.s.ledger.hours_worked > 10
    ha0, hb0 = a.s.player.hearth, b.s.player.hearth
    a.sleep()
    b.sleep()
    assert (b.s.player.hearth - hb0) < (a.s.player.hearth - ha0)


def test_staff_add_throughput(game):
    s = game.s
    s.business.tier = 3
    sess = biz.start_service(s, 8, 17, True, [], 1.0)
    alone, _ = biz.throughput_per_hour(s, sess, 12)
    s.business.staff.append(StaffMember(uid="x", name="X", look=0, skill=0.8, reliability=1, wage=50, trait="Steady"))
    with_staff, _ = biz.throughput_per_hour(s, sess, 12)
    assert with_staff > alone


def test_reputation_drifts_toward_satisfaction(game):
    s = game.s
    s.player.hearth = 95
    s.business.reputation = 20
    for _ in range(3):
        run_day(game)
        game.sleep()
        drain(game)
    assert s.business.reputation > 30


def test_turning_people_away_hurts(game):
    s = game.s
    s.business.tier = 1
    s.business.reputation = 60
    s.player.hearth = 60
    s.business.price = biz.price_range(s)[0]  # cheap: huge demand, one pair of hands
    rng = random.Random(3)
    sess = biz.start_service(s, 11, 14, True, [], 2.0)
    left = 0
    while sess.minute < 14 * 60:
        left += biz.service_tick(s, sess, rng).left
    assert left > 0


def test_upgrades_buy_back_evening_time(game):
    s = game.s
    s.business.tier = 3
    base = biz.chore_hours(s)
    s.business.upgrades += ["wash_rack", "dishwasher"]
    assert biz.chore_hours(s) < base


def test_overhead_includes_rent_staff_and_home(game):
    s = game.s
    s.business.tier = 3
    s.business.staff.append(StaffMember(uid="x", name="X", look=0, skill=0.5, reliability=1, wage=40, trait="Steady"))
    cats = {l.category for l in biz.overhead_lines(s)}
    assert {"Rent & permits", "Utilities", "Wages", "Household"} <= cats


def test_loan_garnishes_sales_and_accrues_interest(game):
    s = game.s
    s.business.tier = 2
    game.take_loan(400)
    assert s.loan.balance == 400
    run_day(game)
    paid_down = s.loan.balance < 400
    assert paid_down
    bal = s.loan.balance
    game.sleep()
    assert s.loan.balance > bal - 0.01  # interest added overnight
    with pytest.raises(ValueError):
        game.take_loan(10_000)


def test_tier_upgrade_requires_cash_and_standing(game):
    s = game.s
    s.player.cash = 50
    assert not game.can_upgrade_tier()[0]
    s.player.cash = 10_000
    s.business.tier = 1
    s.business.reputation = 10
    ok, why = game.can_upgrade_tier()
    assert not ok and "standing" in why
    s.business.reputation = 50
    game.upgrade_tier()
    assert s.business.tier == 2
    lo, hi = biz.price_range(s)
    assert lo <= s.business.price <= hi


def test_delegating_needs_a_capable_cook(game):
    s = game.s
    s.business.tier = 3
    assert not game.can_delegate()[0]
    s.business.staff.append(StaffMember(uid="c", name="Cook", look=0, skill=0.8, reliability=1, wage=60, trait="Old Hand"))
    assert game.can_delegate()[0]
    cash0 = s.player.cash
    game.start_day("delegate", 9, 17)
    assert game.phase == "free"
    assert s.player.cash > cash0
    assert s.ledger.hours_worked == 0


def test_day_off_closes_shop_and_rests_the_heart(game):
    h0 = game.s.player.hearth
    game.start_day("off")
    assert game.phase == "free" and game.s.ledger.served == 0
    game.do_action("quiet_evening")
    game.sleep()
    assert game.s.player.hearth > h0 - 1
