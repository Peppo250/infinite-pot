"""Whole-game playthroughs by strategy bots: every pathway reaches a sensible end.

These are the balance guard-rails: if a tuning change makes the game
trivially easy, or a strategy stops reaching its ending, a test fails.
"""
import pytest

from game.sim import STRATEGIES, run

SEEDS = (0, 1)


@pytest.mark.parametrize("strategy", list(STRATEGIES))
def test_strategy_completes_without_errors(strategy):
    for seed in SEEDS:
        r = run(strategy, seed)
        assert r.ending, f"{strategy}/{seed} never ended"
        assert r.day <= 121


def test_balanced_life_builds_and_marries():
    r = run("balanced", 2)
    assert r.ending in ("tycoon", "quiet_life", "full_table")
    assert 7 <= r.tier_days.get(1, 99) <= 30, "the first upgrade should take one or two hard weeks at the cart"
    assert r.tier_days.get(3, 999) >= 35, "the shop should take over a month of work"
    assert r.married_day > 0 and r.married_day <= r.tier_days.get(4, 999), "love should keep pace with the business"
    assert r.hearth < 99.5, "a full heart should take effort to keep, not be automatic"


def test_workaholic_ends_alone():
    r = run("workaholic", 0)
    assert r.ending == "lonely_success"
    assert r.hearth < 20


def test_sixteen_hour_days_burn_out():
    assert run("grinder", 0).ending == "burnout"


def test_staying_small_with_love_is_a_valid_ending():
    assert run("lazy", 0).ending == "little_cart"


def test_modest_life_reaches_quiet_life():
    assert run("modest", 0).ending == "quiet_life"


def test_economy_stays_in_bounds():
    for strat in ("balanced", "debtor", "victoria"):
        r = run(strat, 3)
        assert r.cash < 200_000, f"{strat} hoarded ${r.cash:,.0f}: income is out of balance"
        assert r.min_cash > -500
