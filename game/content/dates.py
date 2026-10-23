"""Date scripts: each character, each place, a small scene with one real choice."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..core.scenes import C, N, O, S

if TYPE_CHECKING:
    from ..core.game import Game


def _raining(game: "Game") -> bool:
    return game.s.world.weather in ("Rain", "Storm")


def body(game: "Game", cid: str, loc: str, pref: int, planned: bool) -> list[dict]:
    fn = _SCRIPTS.get((cid, loc)) or _GENERIC[cid]
    nodes = fn(game)
    if planned and pref >= 2:
        nodes.insert(0, S(cid, "happy", game.rng.choice([
            "You came. I had a whole speech ready in case you didn't. It was very dignified.",
            "There you are. I was starting to compose a strongly worded letter.",
            "You're on time. Do you know how rare that is in a person?",
        ])))
    return nodes


# ------------------------------------------------------------------ Clara
def _clara_riverside(game: "Game") -> list[dict]:
    if _raining(game):
        return [
            N("Rain pocks the river into a thousand tiny bowls. You shelter under Willow Bridge, shoulder to shoulder."),
            S("clara", "laugh", "Look at it! Every drop's a little ring and every ring touches the next one. It's like the whole river's holding hands."),
            C(O("Take her hand.", "flirty", then=[S("clara", "shy", "...Oh. Yes. Like that."), ], effects={"rel": {"clara": {"spark": 3}}}),
              O("\"Paint it. Right now. I'll hold the umbrella.\"", "warm", then=[
                  N("She paints with rain in her brushes. It's a mess. It's the best thing she's made all month."),
                  S("clara", "happy", "It'll never dry. It'll be wet forever. Perfect.")], effects={"rel": {"clara": {"comfort": 3}}}),
              O("\"We should go somewhere dry.\"", "reserved", then=[S("clara", "sad", "Oh. Right. Yes, of course.")])),
        ]
    return [
        N("The willows trail their fingers in the water. Clara sets up her easel without asking, and you sit on the bank and watch her watch the light."),
        S("clara", "thoughtful", "Can I tell you a secret? I don't actually paint what I see. I paint what I'm afraid I'll forget."),
        C(O("\"What are you afraid you'll forget about tonight?\"", "warm", then=[
              S("clara", "shy", "The way you're looking at the river like it owes you nothing. Nobody looks at anything like that anymore.")],
              effects={"rel": {"clara": {"comfort": 3, "spark": 2}}}),
          O("\"Paint me. I'll try not to be forgettable.\"", "flirty", then=[
              S("clara", "laugh", "Too late. Already in the sketchbook. Page forty. You have a very serious nose.")],
              effects={"rel": {"clara": {"spark": 4}}}),
          O("\"That's not a secret. That's a philosophy.\"", "witty", then=[
              S("clara", "happy", "Ooh. Don't tell anyone. They'll make me teach a class.")], effects={"rel": {"clara": {"spark": 2, "comfort": 1}}})),
    ]


def _clara_hilltop(game: "Game") -> list[dict]:
    return [
        N("Lantern Hill at dusk. Clara spreads a blanket that is mostly paint stains and lies back with her arms wide."),
        S("clara", "happy", "My mother brought me up here once. She said the valley was too small for her. I thought it was the biggest thing I'd ever seen."),
        S("clara", "thoughtful", "I still do. Is that childish?"),
        C(O("\"It's the most grown-up thing anyone's said to me all year.\"", "warm", then=[
              S("clara", "shy", "Oh, stop. ...No, don't stop.")], effects={"rel": {"clara": {"comfort": 3, "trust": 2}}}),
          O("\"Small places hold more. Ask my pot.\"", "witty", then=[
              S("clara", "laugh", "Your pot is not a philosophy! ...Is it? It might be.")], effects={"rel": {"clara": {"spark": 3}}}),
          O("\"I'd like to see the capital someday.\"", "ambitious", then=[
              S("clara", "sad", "Yes. Everyone would."), N("She goes quiet for a long time.")], effects={"rel": {"clara": {"comfort": -2}}})),
    ]


def _clara_market(game: "Game") -> list[dict]:
    return [
        N("Market Row after closing: half the stalls shuttered, the other half selling whatever's left for whatever you've got."),
        S("clara", "happy", "Close your eyes. I'm going to buy you something and you're not allowed to know what until it's in your hand."),
        N("It's a ribbon. A very ugly ribbon, mustard and violet."),
        S("clara", "laugh", "It's hideous. I love it. Tie it on your pot. Now every time you cook, the pot's wearing something I chose."),
        C(O("Tie it on right now, with great ceremony.", "warm", then=[
              S("clara", "happy", "Beautiful. Hideous. Both.")], effects={"rel": {"clara": {"comfort": 3, "spark": 2}}, "flag": "clara_ribbon"}),
          O("\"It clashes with everything I own.\"", "witty", then=[
              S("clara", "laugh", "Exactly! That's the point! Now you'll never forget it.")], effects={"rel": {"clara": {"spark": 3}}, "flag": "clara_ribbon"})),
    ]


def _clara_home(game: "Game") -> list[dict]:
    return [
        N("Clara arrives at the cottage with an armful of foxgloves and leaves paint on your doorframe. You're never washing it off."),
        S("clara", "thoughtful", "It's so quiet here. I thought I'd hate quiet. In my mother's house, quiet meant something was wrong."),
        C(O("\"Here it just means we're home.\"", "warm", then=[S("clara", "shy", "Home. Say it again. No — don't. Once is enough. Once is perfect.")],
            effects={"rel": {"clara": {"comfort": 4, "trust": 2}}}),
          O("Put on some music instead of answering.", "reserved", then=[
              N("She dances badly in the kitchen. You join in. Worse."),
              S("clara", "laugh", "We are terrible. We are SO terrible.")], effects={"rel": {"clara": {"spark": 3}}})),
    ]


def _clara_generic(game: "Game") -> list[dict]:
    return [
        S("clara", "happy", game.rng.choice([
            "Tell me the colour of your day. Not the events. The colour.",
            "I sold every peony today! Every one! Someone's getting married. Or apologising. Same flowers.",
        ])),
        C(O("\"Gold. Gold and a little grey at the edges.\"", "warm", then=[S("clara", "happy", "Gold with grey edges. I can work with that.")],
            effects={"rel": {"clara": {"comfort": 2}}}),
          O("\"Now that you're here? Pink.\"", "flirty", then=[S("clara", "shy", "That's cheating. That's — I'll allow it.")],
            effects={"rel": {"clara": {"spark": 3}}}),
          O("\"Ledger-green. I did the accounts.\"", "honest", then=[S("clara", "laugh", "Ugh! The worst green. We'll fix it.")],
            effects={"rel": {"clara": {"trust": 2}}})),
    ]


# ------------------------------------------------------------------ Sarah
def _sarah_hilltop(game: "Game") -> list[dict]:
    if _raining(game) or game.s.world.weather in ("Cloudy", "Fog", "Snow"):
        return [
            N("No stars tonight; the clouds sit low over Lantern Hill. Sarah stares up at them anyway, notebook open."),
            S("sarah", "thoughtful", "I came prepared for stars. I have a chart and a lamp and a list. I didn't prepare for nothing."),
            C(O("\"Then let's just talk.\"", "warm", then=[
                  S("sarah", "shy", "Talk. Without an agenda. That's — all right. I'll try. Tell me something nobody else knows.")],
                  effects={"rel": {"sarah": {"comfort": 3, "trust": 2}}}),
              O("Draw her a constellation on the back of her chart.", "witty", then=[
                  S("sarah", "laugh", "'The Ladle.' You've named a constellation 'The Ladle.' That's — accurate, actually. It does look like a ladle.")],
                  effects={"rel": {"sarah": {"spark": 3}}})),
        ]
    return [
        N("The sky is enormous. Sarah lies on her back in the grass with a star chart held up against the real thing, comparing them like a proofreader."),
        S("sarah", "happy", "There. The Hearthstar. The founding texts say it rose over the chimney of the first Hearth every midwinter."),
        S("sarah", "thoughtful", "I've been coming up here alone for six years. I didn't realise until right now that I was waiting for someone to show it to."),
        C(O("\"Show me everything. All of them.\"", "warm", then=[
              S("sarah", "happy", "All of them? That'll take — years, probably. ...That's a yes, isn't it. You're saying yes to years.")],
              effects={"rel": {"sarah": {"comfort": 4, "trust": 2}}}),
          O("\"I'd rather look at you.\"", "flirty", then=[
              S("sarah", "shy", "That's — statistically the oldest line in the valley. It works. I'm embarrassed that it works.")],
              effects={"rel": {"sarah": {"spark": 4}}}),
          O("\"Which one is the brightest?\"", "honest", then=[
              S("sarah", "thoughtful", "Brightest isn't closest. Most of the bright ones are enormous and very far away. The faint ones next to us are the ones that matter.")],
              effects={"rel": {"sarah": {"respect": 3, "trust": 1}}})),
    ]


def _sarah_archive(game: "Game") -> list[dict]:
    return [
        N("After hours, the Hall of Records is all lamplight and long shadows. Sarah has made tea on a spirit lamp, which is absolutely against regulations."),
        S("sarah", "shy", "I've never brought anyone here after closing. It feels like letting someone read my diary."),
        S("sarah", "happy", "Pick a box. Any box. I'll tell you its story."),
        C(O("Pick the dustiest box on the highest shelf.", "witty", then=[
              N("It's the parish register from year twelve. Births, marriages, and a recipe for plum wine pencilled in the margin."),
              S("sarah", "laugh", "Every archivist hides recipes. It's our only vice.")], effects={"rel": {"sarah": {"spark": 3, "comfort": 1}}}),
          O("\"Tell me yours instead.\"", "warm", then=[
              S("sarah", "thoughtful", "Mine? My box is very small. 'Daughter of a miller who trusted a handshake. Reads too much. Afraid of being lied to.' That's the whole file."),
              S("sarah", "shy", "...You can add a page, if you want.")], effects={"rel": {"sarah": {"comfort": 3, "trust": 3}}})),
    ]


def _sarah_home(game: "Game") -> list[dict]:
    return [
        N("Sarah arrives at the cottage with a stack of books and reorganises your one bookshelf before she takes her coat off."),
        S("sarah", "thoughtful", "Alphabetical by author, then by date of first printing. I'm not apologising."),
        C(O("\"Do mine next. I'm a mess.\"", "witty", then=[S("sarah", "laugh", "I'd file you under 'Miscellaneous, Delightful.'")],
            effects={"rel": {"sarah": {"spark": 3}}}),
          O("Make her chamomile and sit with her in silence while she reads.", "reserved", then=[
              N("An hour passes. Neither of you says a word. It's the most intimate hour you've spent in years."),
              S("sarah", "shy", "Thank you. Most people think silence is something to fix.")], effects={"rel": {"sarah": {"comfort": 4, "trust": 2}}})),
    ]


def _sarah_generic(game: "Game") -> list[dict]:
    return [
        S("sarah", "neutral", game.rng.choice([
            "I've been asked to give a lecture on Oakhaven's founding. To the Ladies' Horticultural Society. Twelve people. I'm terrified.",
            "I found a misfiled deed today. From year sixty. The mayor's family doesn't technically own their house. I'm sitting on this.",
        ])),
        C(O("\"Tell me everything.\"", "warm", then=[S("sarah", "happy", "Everything? Get comfortable.")],
            effects={"rel": {"sarah": {"comfort": 3}}}),
          O("\"You should tell the truth. Always.\"", "honest", then=[S("sarah", "thoughtful", "Yes. Yes, I should. Thank you for not making it easy.")],
            effects={"rel": {"sarah": {"trust": 3, "respect": 1}}}),
          O("\"Blackmail. Obviously.\"", "witty", then=[S("sarah", "laugh", "I'm reporting you to myself.")],
            effects={"rel": {"sarah": {"spark": 3}}})),
    ]


# ------------------------------------------------------------------ Victoria
def _victoria_riverside(game: "Game") -> list[dict]:
    if "victoria_h3" in game.s.flags:
        return [
            N("Victoria takes off her shoes at Willow Bridge and puts her feet in the river. You have never seen her do anything this unproductive."),
            S("victoria", "laugh", "It's freezing. It's absolutely freezing. Why do people do this? Why am I still doing this?"),
            S("victoria", "thoughtful", "...Because nobody needs anything from me here. Even the fish don't care."),
            C(O("Put your feet in too.", "warm", then=[S("victoria", "happy", "Oh, now we're both idiots. Good.")],
                effects={"rel": {"victoria": {"comfort": 4, "spark": 2}}}),
              O("\"The fish are definitely judging your margins.\"", "witty", then=[
                  S("victoria", "laugh", "Their margins are terrible. Everything they eat, they find. No overheads. ...Oh no. They're you.")],
                  effects={"rel": {"victoria": {"spark": 4}}})),
        ]
    return [
        N("Victoria stands on Willow Bridge as if it were a meeting she'd scheduled. She checks her pocket watch twice in five minutes."),
        S("victoria", "neutral", "I don't really... do this. Walks. Rivers. What's the objective?"),
        C(O("\"No objective. That's the objective.\"", "warm", then=[
              S("victoria", "thoughtful", "That's either very wise or very lazy. I'll let you know which."),
              N("She doesn't check the watch again.")], effects={"rel": {"victoria": {"comfort": 3}}}),
          O("\"Race you to the other bank.\"", "witty", then=[
              N("She wins. Obviously. She's insufferable about it for twenty minutes. She's also laughing."),
          ], effects={"rel": {"victoria": {"spark": 4}}}),
          O("\"Tell me about the barges. Where they go.\"", "ambitious", then=[
              S("victoria", "happy", "Oh, you'll regret asking. Pull up a bollard.")], effects={"rel": {"victoria": {"respect": 3}}})),
    ]


def _victoria_tavern(game: "Game") -> list[dict]:
    return [
        N("A corner booth at the Copper Kettle. Victoria orders for both of you without asking, and gets it exactly right."),
        S("victoria", "neutral", "I've been told I'm 'a lot.' By several people. In writing, once."),
        C(O("\"You're exactly the right amount.\"", "warm", then=[
              S("victoria", "shy", "...You can't just say things like that. I don't have a counter-offer prepared.")],
              effects={"rel": {"victoria": {"comfort": 4, "trust": 1}}}),
          O("\"In writing? Show me. I'll rebut it.\"", "witty", then=[
              S("victoria", "laugh", "I burned it. Ceremonially. With brandy. You'd have liked it.")], effects={"rel": {"victoria": {"spark": 4}}}),
          O("\"A lot is what gets things done.\"", "ambitious", then=[
              S("victoria", "happy", "Yes. Finally. Someone who reads the right column of the ledger.")], effects={"rel": {"victoria": {"respect": 4}}})),
    ]


def _victoria_hilltop(game: "Game") -> list[dict]:
    return [
        N("From Lantern Hill, Victoria points out every warehouse, every mill, every barge she has a contract with. Then she stops."),
        S("victoria", "thoughtful", "I've never seen it from up here. It's all so small. All of it. Everything I've been killing myself over fits under my thumb."),
        C(O("\"Small isn't the same as unimportant.\"", "honest", then=[S("victoria", "thoughtful", "No. No, it isn't. Say that again sometime when I've forgotten.")],
            effects={"rel": {"victoria": {"trust": 3, "comfort": 2}}}),
          O("Take her thumb away from her eye. Hold her hand instead.", "flirty", then=[
              S("victoria", "shy", "That's... a better use of a hand, I suppose. Don't tell my board.")], effects={"rel": {"victoria": {"spark": 4}}})),
    ]


def _victoria_home(game: "Game") -> list[dict]:
    return [
        N("Victoria arrives at the cottage with a bottle of plum wine and a leather folder. You confiscate the folder at the door."),
        S("victoria", "angry", "That has the Dunmere grain figures in it! ...Fine. FINE. Hold it hostage. See if I care."),
        S("victoria", "laugh", "I care so much. Pour the wine."),
        C(O("Hide the folder somewhere she'll never find it.", "witty", then=[S("victoria", "happy", "This is war. You know that? This is war.")],
            effects={"rel": {"victoria": {"spark": 4}}}),
          O("\"Tonight, the only figure is you.\"", "flirty", then=[S("victoria", "shy", "Oh, that was terrible. Do it again.")],
            effects={"rel": {"victoria": {"spark": 3, "comfort": 2}}}),
          O("Cook together, badly, without the pot.", "warm", then=[
              S("victoria", "laugh", "We've burned the onions. We've burned ONIONS. How is that possible? This is the best night I've had in a year.")],
              effects={"rel": {"victoria": {"comfort": 4, "trust": 1}}})),
    ]


def _victoria_generic(game: "Game") -> list[dict]:
    return [
        S("victoria", "neutral", game.rng.choice([
            "Ashford's board wants me in the capital for a month. I said no. I've never said no to them before. I feel sick. I feel fantastic.",
            "Do you know what I did today? Nothing, for twenty minutes. On purpose. I timed it. I know. Baby steps.",
        ])),
        C(O("\"I'm proud of you.\"", "warm", then=[S("victoria", "shy", "Don't. ...Do. Say it again.")],
            effects={"rel": {"victoria": {"comfort": 3, "trust": 1}}}),
          O("\"Next week, try twenty-one minutes.\"", "witty", then=[S("victoria", "laugh", "Ambitious. I like it.")],
            effects={"rel": {"victoria": {"spark": 3}}}),
          O("\"What do you actually want?\"", "honest", then=[
              S("victoria", "thoughtful", "Nobody's ever asked me that without a contract attached. I'll get back to you.")],
              effects={"rel": {"victoria": {"trust": 3, "respect": 1}}})),
    ]


_SCRIPTS = {
    ("clara", "riverside"): _clara_riverside, ("clara", "hilltop"): _clara_hilltop,
    ("clara", "market"): _clara_market, ("clara", "home"): _clara_home,
    ("sarah", "hilltop"): _sarah_hilltop, ("sarah", "archive"): _sarah_archive, ("sarah", "home"): _sarah_home,
    ("victoria", "riverside"): _victoria_riverside, ("victoria", "tavern"): _victoria_tavern,
    ("victoria", "hilltop"): _victoria_hilltop, ("victoria", "home"): _victoria_home,
}
_GENERIC = {"clara": _clara_generic, "sarah": _sarah_generic, "victoria": _victoria_generic}
