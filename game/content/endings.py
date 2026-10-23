"""How it ends: the answer to 'when is enough enough?'

Endings are chosen from the shape of your life, then told as a short
sequence of slides whose details depend on everything you did.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..core import config, people
from . import characters as chars

if TYPE_CHECKING:
    from ..core.game import Game

TITLES = {
    "quiet_life": ("The Quiet Life", "You stopped at enough, and found it was a place you could live."),
    "tycoon": ("The Respected Tycoon", "You built something grand without letting it eat the people you built it for."),
    "full_table": ("A Full Table", "No ring, no regrets: a table that never has an empty chair."),
    "lonely_success": ("Lonely Success", "Deep pockets. An empty porch. A question you answered too late."),
    "simmering": ("The Pot Still Simmers", "No ending, exactly. Just a life, still cooking."),
    "little_cart": ("The Little Cart", "You never needed more than the corner of Lamp Street."),
    "bankrupt": ("The Pot Is Taken", "The Savings & Loan came for the one thing you couldn't replace."),
    "burnout": ("Running on Nothing", "Your body made the decision you kept postponing."),
}


def retirement_ending(game: "Game") -> str:
    s = game.s
    e = config.section("endings")
    h, rep, tier = s.player.hearth, s.business.reputation, s.business.tier
    married = bool(people.spouse(s))
    friends = len(people.close_friends(s))
    if married and tier >= 4 and h >= e["tycoon_hearth"] and rep >= e["tycoon_rep"]:
        return "tycoon"
    if married and h >= e["quiet_life_hearth"] and rep >= e["quiet_life_rep"]:
        return "quiet_life"
    if not married and h >= e["full_table_hearth"] and friends >= e["full_table_friends"] and s.player.housing == "cottage":
        return "full_table"
    if married and h >= 50:
        return "quiet_life" if tier <= 3 else "tycoon"
    return "lonely_success"


def final_day_ending(game: "Game") -> str:
    s = game.s
    if s.player.hearth < 40 and (s.player.cash > 3000 or s.business.tier >= 3):
        return "lonely_success"
    ok, _ = game.retirement_check()
    if ok:
        return retirement_ending(game)
    if s.player.hearth >= 60:
        friends = len(people.close_friends(s))
        if friends >= 3 and not people.spouse(s) and s.player.housing == "cottage":
            return "full_table"
        if s.business.tier <= 1:
            return "little_cart"
    return "simmering"


def epilogue(game: "Game", eid: str) -> list[dict]:
    """Returns slides: {"title", "location", "lines": [...]}."""
    s = game.s
    name = s.player.name
    sp = people.spouse(s) or people.main_partner(s)
    spn = chars.get(sp).name if sp else ""
    tier_name = config.tier(s.business.tier)["name"]
    slides: list[dict] = []
    title, tagline = TITLES[eid]

    if eid == "bankrupt":
        return [
            {"title": title, "location": "business", "lines": [
                "Mr. Quill comes himself, with two men and a handcart. He is not unkind about it. He is not anything about it.",
                "They lift the pot onto the cart. It is cold for the first time since your grandmother's kitchen.",
                "You stand in the empty doorway and try to remember the last time you counted something other than money."]},
            {"title": "Afterwards", "location": "riverside", "lines": [
                "You find work in someone else's kitchen. It's hard, honest, ordinary work.",
                "Some evenings, walking home past the Savings & Loan, you swear you can hear something humming in the vault.",
                "Feed people. Don't count the bowls. You counted. You'll do better. There's always another pot."]},
        ]
    if eid == "burnout":
        return [
            {"title": title, "location": "home", "lines": [
                "The third time, you don't get up for a week.",
                "The healer is very calm about it, which is how you know it's serious. 'Rest,' she says. 'Months. Not days.'",
                f"{tier_name} closes its shutters. The pot sits on your windowsill, glowing faintly, waiting."]},
            {"title": "Slowly", "location": "hilltop", "lines": [
                "It takes the whole winter. You learn to sit. You learn to be bored. You learn the names of the birds.",
                (f"{spn} brings soup — real soup, made badly, by hand. It's the best thing you've ever eaten." if sp
                 else "Barnaby brings soup — real soup, made badly, by hand. It's the best thing you've ever eaten."),
                "When you finally lift the pot's lid again, in spring, the steam is gold. It waited. Of course it did."]},
        ]

    # Opening slide.
    opening = {
        "quiet_life": [f"You hand the keys of {tier_name} to someone younger, on a Tuesday, without ceremony.",
                       "The sign stays. The soup stays. You go home at five and stay there."],
        "tycoon": [f"{tier_name} is the heart of the square. There's a queue every evening and a waiting list for Sundays.",
                   "You retire at the top. Not because you had to. Because you'd finally learned what the top was for."],
        "full_table": ["You never married. People asked, for a while. Then they stopped asking, because the answer was obvious every Sunday:",
                       "the cottage table, every chair full, someone always bringing one more chair from the porch."],
        "lonely_success": [f"{tier_name} thrives. The ledgers are immaculate. The cottage is beautiful and very quiet.",
                           "You retire with more money than you ever imagined, and nobody in particular to tell."],
        "simmering": ["Day one hundred and twenty comes and goes like any other. The pot simmers. The town eats.",
                      "There's no ending, exactly. You're still in the middle of it. Maybe that's the point."],
        "little_cart": ["The cart is still on the corner of Lamp Street. The umbrella has been re-striped twice. The stools wobble.",
                        "People told you to grow. You grew in a different direction: toward the people who stopped at the cart."],
    }[eid]
    slides.append({"title": title, "location": "business", "lines": opening + [tagline]})

    # The people.
    people_lines = []
    if sp and people.bond(s, sp).stage == "Married":
        arc = {
            "clara": ("clara_mural", "Clara's mural still covers the wall. It hasn't faded. She repaints one small corner every spring, 'for practice.'"),
            "sarah": ("sarah_pages", "Sarah's book on the Great Hearth is in every library in the county. The dedication reads: 'For the cook who answered plainly.'"),
            "victoria": ("victoria_burned_deed", "Victoria takes every Sunday off. She has a hammock. She has opinions about hammocks. She has never been happier."),
        }
        flag, text = arc.get(sp, ("", ""))
        if eid == "lonely_success":
            people_lines.append(f"{spn} still lives in the cottage. You eat at opposite ends of the table. Neither of you can remember when that started.")
        elif flag and flag in s.flags:
            people_lines.append(text)
        else:
            people_lines.append(f"You and {spn} grow old in the cottage, quarrelling about the curtains, holding hands on the porch swing.")
    if "lily_apprentice" in s.flags:
        people_lines.append("Lily runs the shop now. The sign says LILY'S, in gold. Big. She still sweeps the corners herself.")
    elif s.stats.kids_fed >= 2:
        people_lines.append("The children from Saint Brigid's grew up. Every one of them can cook barley stew. You checked.")
    if "barnaby_blessing" in s.flags:
        people_lines.append("Barnaby lived to ninety-one. Rosie's ladle hangs above your stove. You use it every Sunday.")
    elif "rosie_stew" in s.flags:
        people_lines.append("Barnaby ate Rosie's stew at your counter every Thursday until the end. He never once stopped slurping.")
    if s.rival.resolved and "sebastian_friend" in s.flags:
        people_lines.append("Sebastian comes to supper every Sunday. He brings wine and complains about the soup. He always has seconds.")
    elif s.rival.cookoff_result == "won":
        people_lines.append("Sebastian sends a card every Founder's Feast. It says, every year: 'Insufferable. Correct. — S.M.'")
    elif s.rival.active:
        people_lines.append("Bistro Gourmet still glitters on the square. You nod to each other in the street. It's almost friendship.")
    if "enough_people" in s.flags:
        people_lines.append("Garrick painted your answer on the tavern wall: 'When the people I love are fed and I'm at the table with them.'")
    if people_lines:
        slides.append({"title": "The People", "location": "tavern", "lines": people_lines[:4]})

    # The closing image.
    closing = {
        "quiet_life": ["Rain over Oakhaven. The porch swing creaks. Inside, the pot simmers on the cottage stove, golden and unhurried.",
                       "Enough, it turns out, is a place you can live."],
        "tycoon": ["On the mantel: a photograph of your staff, a mayoral award, and a bowl Lily made in her first week, which is lopsided.",
                   "You built something grand. You remembered why. That was the hard part."],
        "full_table": ["The table is too small. It's always been too small. Nobody minds.",
                       "Feed people. Don't count the bowls. You never did. You counted the chairs instead."],
        "lonely_success": ["You sit on the porch swing at dusk and watch the lights of Oakhaven come on, one by one, in other people's windows.",
                           "Somewhere, a long time ago, someone asked you when you'd have enough. You wish you'd listened to your answer."],
        "simmering": ["Tomorrow there'll be bowls to fill and people to sit with, and a choice, again, about which comes first.",
                      "The pot doesn't mind. It's infinite. You're not. You're learning to like that."],
        "little_cart": ["Every evening at five you fold the umbrella, and the whole of Oakhaven is waiting to say goodnight.",
                        "Enough was a pushcart, a pot and a corner. You found it on the first day. It took you a while to notice."],
    }[eid]
    slides.append({"title": "Years Later", "location": "porch", "lines": closing})
    return slides


def summary_stats(game: "Game") -> list[tuple[str, str]]:
    s = game.s
    st = s.stats
    return [
        ("Days", str(game.day)),
        ("Bowls served", f"{s.business.meals_total:,}"),
        ("Golden meals", str(s.business.golden_meals)),
        ("Money earned", f"${st.total_income:,.0f}"),
        ("Hearth", f"{s.player.hearth:.0f}"),
        ("Standing", f"{s.business.reputation:.0f}"),
        ("Days off", str(s.player.days_off)),
        ("Dates", str(st.dates)),
        ("Promises kept / broken", f"{st.promises_kept} / {st.promises_broken}"),
        ("Children fed", str(st.kids_fed)),
    ]
