"""The Founder's Cook-Off: where the business climax is decided by your life."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..core import business as biz
from ..core import people
from ..core.scenes import C, FX, IF, N, O, S, scene

if TYPE_CHECKING:
    from ..core.game import Game


def cookoff_score(game: "Game", approach: str) -> tuple[float, float]:
    s = game.s
    you = s.business.reputation * 0.35 + s.player.hearth * 0.45
    best = max((m.skill for m in s.business.staff), default=0.0)
    you += best * 8
    if people.committed(s):
        you += 6
    if approach == "rosie":
        you += 16
    elif approach == "grandmother":
        you += 4 + s.player.hearth / 12
    elif approach == "together":
        you += 10
    elif approach == "showpiece":
        you += game.rng.uniform(-6, 14)
    seb = 72.0
    if "victoria_used_deed" in s.flags:
        seb -= 10
    if s.rival.respect >= 30:
        seb -= 3  # He's distracted. He's started asking himself questions.
    return you, seb


def cookoff(game: "Game") -> dict:
    s = game.s
    partner = people.main_partner(s)
    pname = people.chars.get(partner).name if partner else ""
    options = []
    options.append(O("Rosie's barley stew. Barnaby's Rosie. Exactly.", "warm", cond={"flag": "rosie_stew"},
                     effects={"flag": "cookoff_rosie"}, then=_result(game, "rosie")))
    if partner and people.bond(s, partner).stage in people.COMMITTED_STAGES:
        options.append(O(f"Cook it together with {pname}.", "warm", effects={"flag": "cookoff_together"}, then=_result(game, "together")))
    options.append(O("Your grandmother's soup. The first thing the pot ever made you.", "honest", then=_result(game, "grandmother")))
    options.append(O("A showpiece: seven courses from one pot. Beat him at his own game.", "ambitious", then=_result(game, "showpiece")))
    return scene("cookoff", title="The Founder's Cook-Off", location="market", focus="sebastian", kind="story", music="hotel", nodes=[
        N("The square is packed. Bunting, braziers, a long table of judges: the mayor, Miss Pell, a farmer chosen by lot, and Arthur Pendleton, pen uncapped."),
        N("Across the square, Sebastian's station gleams: copper pans, a brigade of five, a sauce that has been reducing since Tuesday."),
        S("sebastian", "neutral", "No hard feelings, magician. Well. Some. Mostly mine."),
        N("You have one pot. You have one chance. The whole valley is watching what you choose to make."),
        C(*options, prompt="What will you cook?"),
        FX(flag="cookoff_done"),
    ])


def _result(game: "Game", approach: str) -> list[dict]:
    you, seb = cookoff_score(game, approach)
    win = you >= seb
    intro = {
        "rosie": N("You lift the lid and think of a bench by the river and two initials kept clean by a thumb. The steam comes up gold. Barnaby, in the front row, sits down very suddenly."),
        "together": N("You cook side by side. Nobody watching can tell whose hands are whose. The pot hums like it's been waiting years for this."),
        "grandmother": N("You make the simplest thing you know. Barley, thyme, onion. Ask who's hungry first. The judges lean in despite themselves."),
        "showpiece": N("Seven courses, one pot, no sleep. It's dazzling. It's exhausting. Halfway through, you realise you're cooking to win, not to feed."),
    }[approach]
    if win:
        return [intro,
                N("Pendleton tastes. Puts his pen down. Picks it up. Puts it down again."),
                S("pendleton", "surprised", "I came here to review a contest. I seem to have attended a homecoming."),
                N("The vote isn't close. The square erupts. Somewhere in the crowd, Lily is standing on a barrel screaming your name."),
                FX(call=[["cookoff_result", "won"]], hearth=6),
                S("sebastian", "sad", "...Congratulations. Truly. I'd like to hate you for it. I find I can't quite manage it."),
                C(O("Offer him your hand. \"Come and eat with us tonight.\"", "warm",
                    effects={"rival_respect": 20, "bond": {"sebastian": 15}},
                    then=[S("sebastian", "surprised", "You'd — after all of it? ...Yes. Yes, I think I would like that.")]),
                  O("\"Better luck next year.\"", "witty", effects={"rival_respect": 5},
                    then=[S("sebastian", "neutral", "There won't be a next year. Not like this. Well played.")]),
                  O("\"Now get out of my town.\"", "ambitious", effects={"rival_respect": -10, "rep": 2, "hearth": -2},
                    then=[S("sebastian", "angry", "...As you wish."), N("The crowd cheers. It feels thinner than you expected.")]))]
    return [intro,
            N("The judges confer for a long time. Sebastian's plates are perfect. Yours are... yours."),
            S("pendleton", "neutral", "Bistro Gourmet. By a hair. A good hair. A well-groomed, expensive hair."),
            FX(call=[["cookoff_result", "lost"]], hearth=-4),
            S("sebastian", "happy", "There it is. Craft over magic. Effort over luck. I knew it."),
            N("He says it loudly. He doesn't look happy. He looks like a man who has won the only thing he knows how to want."),
            C(O("\"Congratulations. You earned it.\"", "honest", effects={"rival_respect": 12, "hearth": 2},
                then=[S("sebastian", "surprised", "...Thank you. That's — thank you.")]),
              O("Walk away without a word.", "reserved", effects={"rival_respect": -4}))]
