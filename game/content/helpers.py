"""Friends and sweethearts who drop by mid-service to lend a hand, each in their own way.

Clara wipes tables, sweeps and brightens the place (she takes the spills and crumbs).
Sarah takes the queue and the washing-up, and keeps people patient with her lists.
Victoria works the street: she drums up custom and sells a second bowl to everyone.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..core import people
from ..core.scenes import N, S, scene

if TYPE_CHECKING:
    from ..core.game import Game

ROMANTIC = ("Dating", "Partner", "Engaged", "Married")

ARRIVE = {
    "clara": {
        "friend": [
            ("happy", "I was passing with a bucket of daisies and I thought: that table looks lonely. Give me a cloth. Give me two."),
            ("laugh", "Don't argue, I've already got your apron on. It's enormous. I look like a tent. Where are the spills?"),
            ("thoughtful", "The market's dead today. I'd rather be useful here than bored there. What needs wiping?"),
        ],
        "love": [
            ("shy", "I missed you at lunch, so I've come to have lunch with you. By working. That's romantic, isn't it?"),
            ("happy", "Hello, love. I've brought flowers for every table and I'm going to wipe every one of them first."),
            ("laugh", "Put me to work. I'm told I'm very decorative while scrubbing."),
        ],
        "doing": "Clara wipes down the tables, rescues the crumbs and leaves a sprig of something in every cup.",
        "leave": ["Clara hangs up the apron, kisses the pot for luck and drifts back to Market Row.",
                  "Clara leaves you a table of perfectly arranged napkins and a smudge of yellow paint on your cheek.",
                  "\"Same time next week?\" Clara calls from the door. It isn't a question."],
    },
    "sarah": {
        "friend": [
            ("neutral", "The Hall closes at two on Thursdays. I've calculated your queue at peak. You need me. Hand me that ladle."),
            ("thoughtful", "I've brought a list of everyone who comes at noon and what they order. Don't look at me like that. It's useful."),
            ("shy", "I'm not good with people. But I'm very good with order. Point me at the washing-up and the queue."),
        ],
        "love": [
            ("happy", "I took the afternoon. I've never taken an afternoon. I'm taking it here. With you. And your dirty bowls."),
            ("shy", "I told the Registrar I had 'a personal matter.' You're the personal matter. Where do you keep the clean cloths?"),
            ("neutral", "Queue, washing-up, tips in the jar. I've made a system. You'll love it. Say you love it."),
        ],
        "doing": "Sarah takes the queue in hand (names, orders, a quiet word for anyone who sighs) and keeps the bowls coming back clean.",
        "leave": ["Sarah dries the last bowl, leaves you a neatly ruled note of the afternoon's takings and slips away.",
                  "\"Forty-one served while I was here,\" Sarah says. \"I counted. I always count.\" She's smiling.",
                  "Sarah squeezes your hand once, briskly, like signing a document, and goes back to her boxes."],
    },
    "victoria": {
        "friend": [
            ("neutral", "Your frontage is wasted. Give me an hour on the street and I'll double your queue. No, I don't want paying."),
            ("happy", "I've just closed a deal and I've got energy to burn. Let me sell your soup. I could sell soup to a river."),
            ("thoughtful", "I want to see the business from your side of the counter. Purely professional curiosity. Hand me a bowl."),
        ],
        "love": [
            ("shy", "I cancelled the Dunmere meeting. For you. And your soup. Mostly you. Where do you want me?"),
            ("happy", "I'm going to stand outside and be charming at people until they're hungry. It's what I'm for."),
            ("laugh", "Watch and learn. By four o'clock every barge crew on the river will be in this queue."),
        ],
        "doing": "Victoria works the street like a market crier with a ledger: in come the barge crews, and everyone leaves with a second bowl.",
        "leave": ["Victoria hands you a scrap of paper with your takings up a third. \"Told you.\" She's insufferable. She's wonderful.",
                  "\"Same arrangement next week,\" Victoria says, already halfway out the door. \"I'll draw up terms. Terms are kisses.\"",
                  "Victoria leaves with two contracts, a new supplier and soup on her cuff. She looks happier than you've ever seen her."],
    },
}


def _band(game: "Game", cid: str) -> str:
    return "love" if people.bond(game.s, cid).stage in ROMANTIC else "friend"


def arrive_scene(game: "Game", cid: str) -> dict:
    data = ARRIVE[cid]
    expr, line = game.rng.choice(data[_band(game, cid)])
    return scene(f"dropin_{cid}", kind="ambient", focus=cid, location="shop",
                 title="A helping hand", nodes=[S(cid, expr, line), N(data["doing"])])


def leave_line(game: "Game", cid: str) -> str:
    return game.rng.choice(ARRIVE[cid]["leave"])
