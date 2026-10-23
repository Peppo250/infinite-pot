"""The Oakhaven Gazette: a weekly paper that notices what you've done."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..core import clock, config, people
from ..core.scenes import N, scene

if TYPE_CHECKING:
    from ..core.game import Game


def issue(game: "Game") -> dict:
    s = game.s
    rng = game.rng
    day = game.day
    wk = clock.week(day)
    hist = s.stats.net_history[-7:]
    week_net = sum(hist)
    headline, sub = _headline(game, week_net)
    items: list[str] = []
    fest = clock.upcoming_festival(day, 9) or clock.festival(day)
    if fest:
        items.append(f"{fest['name'].upper()} — {fest['text']}")
    if s.rival.active and not s.rival.resolved:
        rv = s.rival
        if rv.cookoff_day > day:
            items.append(f"COOK-OFF COUNTDOWN: {rv.cookoff_day - day} days until the Founder's Cook-Off. The square is placing bets.")
        if rv.move:
            items.append(f"BISTRO WATCH: Chef Moreau's latest — {rv.move.lower()}. 'Oakhaven deserves refinement,' he says.")
    for cid, line in (("clara", "VALE BLOOMS reports record peony sales. 'Someone must be in love,' says the proprietor, blushing."),
                      ("sarah", "HALL OF RECORDS: Miss Whitlock's lecture 'The Cold Years' drew a standing crowd. Some were standing because there were no chairs."),
                      ("victoria", "ASHFORD & CO. moves its thousandth barge of the year. Factor V. Ashford declined comment, citing 'a prior engagement.'")):
        b = people.bond(s, cid)
        if b.met and people.level(s, cid) > 25 and rng.random() < 0.5:
            items.append(line)
    if "lily_apprentice" in s.flags and rng.random() < 0.5:
        items.append("YOUNGEST COOK IN THE VALLEY? An eleven-year-old apprentice was seen ladling soup with 'alarming confidence.'")
    if s.stats.kids_fed >= 3 and rng.random() < 0.6:
        items.append("SAINT BRIGID'S thanks 'a certain cook' for 'more suppers than we can count.' They have, in fact, counted.")
    items.append(f"WEATHER (by T. Finch): {s.world.weather} today, {s.world.tomorrow_weather.lower()} tomorrow. "
                 f"{rng.choice(['Bring a coat.', 'Barnaby\'s knees concur.', 'Probably.', 'Do not quote me.'])}")
    climate = config.section("climates")[s.world.climate]
    items.append(f"MARKETS: {s.world.climate}. {climate['text']}")
    cands = s.business.candidates
    if cands and config.tier(s.business.tier)["max_staff"] > 0:
        c = rng.choice(cands)
        items.append(f"SITUATIONS WANTED: {c.name}, {c.trait.lower()}, seeks kitchen work. Enquire at the Copper Kettle board.")
    rng.shuffle(items)
    body = [N(f"THE OAKHAVEN GAZETTE · Week {wk} · {clock.date_label(day)}"),
            N(headline.upper()), N(sub)] + [N(i) for i in items[:4]]
    return scene(f"gazette_{wk}", title="The Oakhaven Gazette", location="business", kind="gazette",
                 nodes=body, gazette={"week": wk, "headline": headline, "sub": sub, "items": items[:4]})


def _headline(game: "Game", week_net: float) -> tuple[str, str]:
    s = game.s
    name = config.tier(s.business.tier)["name"]
    if "scandal" in s.flags and game.day - s.flags["scandal"] <= 7:
        return "Cook in Romantic Ruin", "Town divided: 'scandalous' or 'about time someone had a social life'?"
    if s.rival.cookoff_result == "won" and game.day - s.flags.get("cookoff_done", -99) <= 7:
        return "Pot Beats Pan!", f"{name} takes the Founder's Cook-Off. Moreau 'gracious in defeat,' witnesses say, 'mostly.'"
    if s.rival.cookoff_result == "lost" and game.day - s.flags.get("cookoff_done", -99) <= 7:
        return "Craft Triumphs", "Bistro Gourmet wins the Cook-Off. The magic pot 'just a pot after all,' says Chef Moreau."
    if s.flags.get("married", -99) >= game.day - 7:
        return "Wedding Bells by the Willowrun", "The whole valley attended. Garrick cried in under four minutes."
    if s.business.tier > 0 and s.flags.get(f"tier_{s.business.tier}", -99) >= game.day - 7:
        return f"{name} Opens Its Doors", "From pushcart to proprietor. 'The soup tastes the same,' says Barnaby Crane. 'Which is to say: perfect.'"
    if s.rival.active and s.rival.arrived_day >= game.day - 7:
        return "A Chef from the Capital", "Bistro Gourmet opens on the square. 'Oakhaven has never had real cuisine,' says owner. Oakhaven disagrees."
    if s.business.reputation >= 80:
        return "The Talk of the Valley", f"Queues outside {name} stretch to the fountain. 'Worth the wait,' say diners."
    if week_net < 0:
        return "Lean Times on Lamp Street", "Local cooks feel the pinch. 'It's the rent,' says one. 'And the rain. And the rent.'"
    if s.player.hearth < 30:
        return "Is the Magic Fading?", "Regulars report the famous soup 'not quite itself lately.' The cook declined to comment. The cook looked tired."
    return "Another Week in Oakhaven", "The river runs, the bread rises, and the pot, as ever, does not run dry."
