"""Everyday chatter, so the same three lines don't come round every evening.

Lines are picked from per-person pools, flavoured by the weather, season, time
and what's happening in your life, and the last several used are remembered so
they don't repeat.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from ..core import clock, people

if TYPE_CHECKING:
    from ..core.game import Game

Line = tuple[str, str]   # (expression, text)

POOL: dict[str, list[Line]] = {
    "clara": [
        ("happy", "I traded a bunch of tulips for a pear today. Best trade of my life. It was a very good pear."),
        ("thoughtful", "Do you think flowers know they're beautiful? I hope not. I hope they just get on with it."),
        ("laugh", "A child asked me if I was a witch because of the paint. I said yes. I'm a very colourful witch."),
        ("happy", "The baker gave me yesterday's loaf for a sprig of rosemary. I'm basically a merchant prince."),
        ("thoughtful", "I mixed a new green today. It's the green of a leaf with the sun behind it. I can't stop looking at it."),
        ("laugh", "Mrs. Pell bought marigolds to 'keep the neighbours honest.' I don't know what it means. I respect it."),
        ("shy", "I sketched your cart from across the square. Don't be cross. You looked very serious with the ladle."),
        ("neutral", "My hands smell of hyacinth and turpentine. It's the smell of a good day, mostly."),
        ("happy", "Somebody left a thank-you note in my till. No name. Just 'the daffodils helped.' I'm keeping it forever."),
        ("thoughtful", "I've been painting the river every morning for a week. It's never the same river twice."),
    ],
    "sarah": [
        ("thoughtful", "Today's fact: the oldest recipe in the archive is for barley stew. Year two. It says 'ask who's hungry first.'"),
        ("neutral", "I reshelved two hundred books today. I spoke to nobody. It was blissful. Now I'm speaking to you. Also blissful."),
        ("happy", "I found a pressed flower in a tax ledger from year thirty. Someone was in love during an audit."),
        ("thoughtful", "Did you know Oakhaven had a mayor who was a goat? For a week. Year forty-one. It was a protest. It worked."),
        ("neutral", "The Registrar asked me to 'simplify the filing.' I nearly resigned. I've made it more complicated. He hasn't noticed."),
        ("shy", "I wrote your shop into the commercial register in my best hand. Nobody will ever see it. I'll know."),
        ("happy", "A boy came in asking about his great-grandmother. We found her. She ran the first bakery. He cried. I cried. Good day."),
        ("thoughtful", "I'm reading about the old winter markets. They used to roast chestnuts on the frozen river. Imagine."),
        ("neutral", "The mice in the east wing have eaten the minutes of three council meetings. I'm told nobody minds."),
        ("laugh", "Mr. Quill tried to pay his library fine in IOUs. I rejected them. He respected that. We're practically friends."),
    ],
    "victoria": [
        ("neutral", "Grain prices are up four percent. Nobody cares but me. Pretend to care. ...Thank you. That was very convincing."),
        ("happy", "I beat a Dunmere factor at cards and won a barge. A whole barge. I don't need a barge."),
        ("thoughtful", "I watched the sunset today. All of it. Start to finish. Don't tell anyone."),
        ("laugh", "A bargeman proposed to me today. Over a contract. I said I'd have my lawyer look at it."),
        ("neutral", "Three ships late from Kessel. Fog, they say. Fog doesn't cost me forty crowns a day. Fog does now."),
        ("happy", "I took lunch today. A whole hour. I sat on a bollard and ate an apple. It was sensational."),
        ("thoughtful", "My clerk asked for a raise. I gave him one. Then I gave him the afternoon off. Then I hid in my office in shock."),
        ("shy", "I bought a dress that isn't grey. It's blue. I haven't worn it. I'm working up to it."),
        ("neutral", "The harbourmaster's new ledger system is a disaster. I've drawn him a better one. He'll pretend it was his idea."),
        ("laugh", "Someone at the docks called you 'the soup witch.' I corrected them. 'Soup sorcerer.' Much more dignified."),
    ],
    "barnaby": [
        ("happy", "River's high. Means a good harvest. Or a bad one. Depends who you ask. I ask the river."),
        ("neutral", "My knees say rain tomorrow. My knees have been wrong eleven times this year. But they're very confident."),
        ("thoughtful", "Caught a fish today. Let him go. He looked like he had somewhere to be."),
        ("laugh", "The miller's boy asked me what the mill was like in my day. I said 'louder.' He looked disappointed."),
        ("happy", "Your soup reminds me of my Agnes's. Not as good. Don't tell her. She's been gone twenty years, but don't tell her."),
        ("neutral", "Saw a heron on the weir. Stood there for an hour, the both of us. Neither of us caught anything."),
    ],
    "garrick": [
        ("neutral", "Busy night. Three proposals, two fights, one man who thought he was a goose. Usual Wednesday."),
        ("thoughtful", "Clock's four minutes fast. Don't fix it. Gives everyone four more minutes to change their mind."),
        ("laugh", "Someone tried to pay with a chicken today. Live one. I took it. Her name's Duchess now."),
        ("neutral", "The cellar's flooded again. The cider's fine. The cider's always fine. It's the cider's world, we just live in it."),
        ("happy", "You've been good for business, you know. People come in hungry and leave talking about your soup. Then they drink."),
        ("thoughtful", "Heard the old songs tonight. Somebody always starts 'The Willow Girl' when it's raining."),
    ],
    "lily": [
        ("happy", "I found a button! It's brass! I'm going to be rich."),
        ("neutral", "Is it true the pot's older than the town? Toby said. Toby says lots of things."),
        ("laugh", "I taught the baker's cat to sit. Well. It sat. I was there. I'm counting it."),
        ("thoughtful", "When I grow up I'm going to have a shop with a bell on the door. A big bell. Everyone will know I'm open."),
        ("happy", "I helped Martha carry the slates and she gave me a whole apple. A WHOLE one."),
    ],
    "martha": [
        ("neutral", "Three of my pupils want to be cooks now. I blame you entirely. Thank you."),
        ("thoughtful", "Your grammar is improving, dear. I notice these things."),
        ("happy", "We did fractions with soup today. Half a bowl, a quarter bowl. They understood instantly. Hunger is a fine teacher."),
        ("laugh", "Little Pip wrote that the moon is made of bread. I gave him full marks for confidence."),
        ("thoughtful", "I taught your Clara her letters, you know. She drew flowers in every margin. I let her. Best decision I ever made."),
    ],
    "toby": [
        ("happy", "Hot tip: the baker's daughter is courting the blacksmith's son. Or he's courting her. Somebody's courting somebody."),
        ("neutral", "Delivered forty-one letters today. Read none of them. Well. Read one. It was boring."),
        ("laugh", "A dog chased me down Lamp Street. Then he walked me home. We're friends now. His name's Biscuit."),
        ("thoughtful", "Mr. Quill gets more letters than anyone in town. All from the capital. All very thick. I wonder."),
        ("happy", "Victoria tipped me a whole crown today. I didn't even deliver anything. I just said good morning."),
    ],
    "sebastian": [
        ("neutral", "Your price is too low. It insults us both."),
        ("thoughtful", "I tasted your soup again. I'm still angry about it."),
        ("neutral", "My sous-chef has quit. He said I was 'impossible.' I am. That's the point."),
        ("thoughtful", "In the capital, nobody eats with their hands around the bowl like they do here. Like it's warming them. ...I've started doing it."),
    ],
}

# Lines for the moment you're in: weather, time, season, your life.
Situation = tuple[Callable[["Game"], bool], Line]

SITUATIONAL: dict[str, list[Situation]] = {
    "_any": [
        (lambda g: g.s.world.weather in ("Rain", "Storm"), ("thoughtful", "Listen to that rain. Good night for being inside with soup.")),
        (lambda g: g.s.world.weather == "Snow", ("happy", "Snow! Everything's gone quiet. I love it when the town goes quiet.")),
        (lambda g: g.s.world.weather == "Fog", ("thoughtful", "Couldn't see the end of the street this morning. The whole valley disappeared.")),
        (lambda g: clock.season(g.day) == "Autumn" and g.s.world.weather == "Clear", ("happy", "The trees are turning. Gold everywhere. Even the puddles are gold.")),
        (lambda g: clock.season(g.day) == "Spring", ("happy", "Blossom on every branch. Spring always makes me want to start something.")),
        (lambda g: clock.season(g.day) == "Summer" and g.hour >= 20, ("happy", "Still light at this hour. Summer evenings go on forever.")),
        (lambda g: g.s.player.sick_days > 0, ("thoughtful", "You sound terrible. Go home. Drink something hot. I mean it.")),
        (lambda g: g.s.player.energy < 25, ("thoughtful", "You look done in. Sit. You can stand up again in a minute.")),
        (lambda g: bool(g.s.business.jobs) and g.location == "shop", ("thoughtful", "You've got a sticky table over there. I'm only saying.")),
        (lambda g: clock.festival(g.day) is not None, ("happy", "The whole town's out! Have you ever seen it this busy?")),
    ],
}

REPLIES = {
    "warm": ["You always ask. Most people don't.", "That's kind. Really.", "Stay a bit, then.", "I'm glad it's you I'm telling.",
             "You make it easy to talk.", "Thank you for listening. Properly listening."],
    "witty": ["Ha! You're terrible.", "Oh, that's dreadful. Again.", "Don't make me laugh, I'll spill.", "Stop it. No, go on.",
              "You're impossible. I like it.", "That's the worst thing I've ever heard. Tell it to me again tomorrow."],
    "honest": ["Really? Me too.", "I thought it was just me.", "Good. Then we agree.", "That's the most honest thing I've heard all day.",
               "I needed someone to say that.", "Yes. Exactly that."],
}

REPLY_PROMPTS = {
    "warm": ["\"Tell me more.\"", "\"How did that feel?\"", "\"I love hearing about your day.\""],
    "witty": ["Make a joke of it.", "\"That's the best thing I've heard all week.\"", "Pull a face."],
    "honest": ["\"I've been thinking the same thing.\"", "\"Honestly? Same.\"", "\"I know exactly what you mean.\""],
}


def _key(text: str) -> int:
    import zlib
    return zlib.crc32(text.encode("utf-8")) & 0xFFFF


def _remember(game: "Game", cid: str, key: str, keep: int = 8) -> None:
    b = people.bond(game.s, cid)
    b.topics_seen.append(key)
    mine = [k for k in b.topics_seen if k.startswith("st:")]
    if len(mine) > keep:
        b.topics_seen.remove(mine[0])


def line(game: "Game", cid: str) -> Line:
    """A fresh line for this person right now (situational a third of the time)."""
    b = people.bond(game.s, cid)
    recent = {k for k in b.topics_seen if k.startswith("st:")}
    sits = [ln for cond, ln in SITUATIONAL.get(cid, []) + SITUATIONAL["_any"] if cond(game)]
    pool = POOL.get(cid, [("neutral", "Nice evening.")])
    cands = [ln for ln in pool if f"st:{_key(ln[1])}" not in recent]
    if sits and game.rng.random() < 0.35:
        cands = [ln for ln in sits if f"st:{_key(ln[1])}" not in recent] or cands
    if not cands:
        cands = pool
    ln = game.rng.choice(cands)
    _remember(game, cid, f"st:{_key(ln[1])}")
    return ln


def reply(game: "Game", tone: str) -> str:
    return game.rng.choice(REPLIES[tone])


def prompt(game: "Game", tone: str) -> str:
    return game.rng.choice(REPLY_PROMPTS[tone])
