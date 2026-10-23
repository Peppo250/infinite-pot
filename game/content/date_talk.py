"""The long middle and the end of a date: conversations that go somewhere, and a goodnight.

A date is three acts: the place (dates.py), two real conversations picked from
the pools below (never the same one twice until you've had them all), and a
closing beat that fits how far the two of you have come.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..core import people
from ..core.scenes import C, N, O, S

if TYPE_CHECKING:
    from ..core.game import Game

ROMANTIC = ("Dating", "Partner", "Engaged", "Married")


def _fx(cid: str, **facets) -> dict:
    return {"rel": {cid: facets}}


def D(tid: str, nodes: list, min_stage: str = "Friend") -> dict:
    return {"id": tid, "nodes": nodes, "min": min_stage}


ORDER = ["Stranger", "Acquaintance", "Friend", "Close", "Dating", "Partner", "Engaged", "Married"]

TALK: dict[str, list[dict]] = {
    "clara": [
        D("cd_first_painting", [
            S("clara", "thoughtful", "Do you want to know the first thing I ever painted? A crow. On my mother's good tablecloth. With jam."),
            S("clara", "laugh", "She didn't speak to me for three days. On the fourth she framed the tablecloth. It's still on her wall."),
            C(O("\"So she was proud of you.\"", "warm", then=[S("clara", "shy", "In her way. Her way was very quiet and involved a lot of jam.")],
                effects=_fx("clara", comfort=3, trust=1)),
              O("\"What colour was the jam?\"", "witty", then=[S("clara", "happy", "Blackberry. The crow was furious-looking. Very accurate.")],
                effects=_fx("clara", spark=3)),
              O("\"Do you still talk to her?\"", "honest", then=[
                  S("clara", "sad", "Letters. Short ones. She asks if I've 'settled.' I never know what to write."),
                  S("clara", "thoughtful", "Maybe I'll write about tonight.")], effects=_fx("clara", trust=3))),
        ]),
        D("cd_flower_language", [
            S("clara", "happy", "Every flower means something. Did you know? Yellow roses are friendship. Red tulips are a declaration."),
            S("clara", "shy", "Foxgloves mean insincerity, so I never sell them to couples. I'm a very ethical florist."),
            C(O("\"What would you give me?\"", "flirty", then=[S("clara", "shy", "That's a trap. I'm not answering. ...Sweet peas. Don't look it up.")],
                effects=_fx("clara", spark=4)),
              O("\"Teach me five. I'll remember them.\"", "warm", then=[
                  N("She teaches you twelve. You remember four. She is delighted with all four.")], effects=_fx("clara", comfort=3)),
              O("\"Do customers ever ask for the wrong flowers on purpose?\"", "witty", then=[
                  S("clara", "laugh", "A man once bought basil for his mother-in-law. Basil means hatred. I didn't stop him.")],
                effects=_fx("clara", spark=2, comfort=1))),
        ]),
        D("cd_leaving", [
            S("clara", "thoughtful", "Sometimes I pack a bag. Just in my head. The capital, the coast, anywhere with a bigger sky."),
            S("clara", "sad", "Then I unpack it, every time, because who'd water the window boxes?"),
            C(O("\"If you went, I'd miss you terribly.\"", "warm", then=[S("clara", "shy", "Would you? ...Then I'll keep the bag in my head. For now.")],
                effects=_fx("clara", comfort=3, trust=2)),
              O("\"Go. See it. Come back and paint it for me.\"", "honest", then=[
                  S("clara", "happy", "You'd really say that? Nobody says that. Everybody says 'stay.'")], effects=_fx("clara", trust=3, respect=2)),
              O("\"We could go somewhere together. Some day.\"", "flirty", then=[S("clara", "laugh", "Some day! You said 'we.' I heard it.")],
                effects=_fx("clara", spark=3))),
        ], "Close"),
        D("cd_paint_you", [
            N("Clara pulls a charcoal stick from her pocket and starts drawing you on the back of a seed packet."),
            S("clara", "thoughtful", "Hold still. No — look at me. No, that's too much looking. Somewhere in between."),
            C(O("Hold perfectly still and look at her.", "flirty", then=[
                  S("clara", "shy", "That's — you've made my hand shake. That's never happened. Hold still anyway.")], effects=_fx("clara", spark=4)),
              O("Make faces until she gives up.", "witty", then=[
                  S("clara", "laugh", "I'm drawing the faces! You're immortal now! Ridiculous and immortal!")], effects=_fx("clara", spark=2, comfort=2)),
              O("Ask to draw her back.", "warm", then=[
                  N("Your drawing of Clara is mostly hair. She keeps it in her purse anyway.")], effects=_fx("clara", comfort=4))),
        ]),
        D("cd_rain_day", [
            S("clara", "happy", "Rainy days are my favourite at the stall. Nobody comes, so I sit under the canvas and sketch the puddles."),
            S("clara", "thoughtful", "Puddles are the best mirrors. They make everything upside down and a bit more beautiful."),
            C(O("\"Next rainy day, I'll close the shop and sit with you.\"", "warm", then=[
                  S("clara", "shy", "You'd close? For puddles? For me?")], effects=_fx("clara", comfort=3, trust=2)),
              O("\"I'll bring soup. Puddles and soup.\"", "witty", then=[S("clara", "laugh", "That's our whole religion now.")],
                effects=_fx("clara", spark=2, comfort=2)),
              O("\"Rainy days are terrible for business.\"", "ambitious", then=[S("clara", "sad", "Oh. Yes. I suppose they are.")],
                effects=_fx("clara", comfort=-1))),
        ]),
        D("cd_future_garden", [
            S("clara", "thoughtful", "If I ever have a garden of my own, a real one, not window boxes, I'll plant it so something is always flowering."),
            S("clara", "happy", "Snowdrops in winter. Then crocus. Then everything, all at once, all summer."),
            C(O("\"Willow Cottage has room for a garden.\"", "flirty", then=[
                  S("clara", "shy", "Are you — is that — I'm going to pretend you didn't say that so I can think about it later.")],
                effects=_fx("clara", spark=3, trust=2)),
              O("\"Plan it. Draw me the plan.\"", "warm", then=[
                  N("She draws it on a napkin: paths, a bench, a corner marked 'for sitting with you.'")], effects=_fx("clara", comfort=4))),
        ], "Dating"),
        D("cd_fears", [
            S("clara", "sad", "Can I tell you something embarrassing? I'm afraid of being ordinary. Of making pretty things that nobody remembers."),
            C(O("\"I'll remember. That's not nothing.\"", "warm", then=[S("clara", "shy", "No. It's not nothing. It's — it's quite a lot, actually.")],
                effects=_fx("clara", trust=3, comfort=2)),
              O("\"Ordinary is underrated. Ask my soup.\"", "witty", then=[S("clara", "laugh", "Your soup is extraordinary and you know it.")],
                effects=_fx("clara", spark=2, comfort=1)),
              O("\"Then make something enormous. The mural.\"", "ambitious", then=[
                  S("clara", "thoughtful", "Enormous. Yes. Something you can't walk past.")], effects=_fx("clara", respect=3))),
        ], "Close"),
        D("cd_dance", [
            N("Somewhere a fiddle starts up. Clara is on her feet before the first bar's finished."),
            S("clara", "laugh", "Dance with me. I can't dance. Nobody here can dance. That's what makes it fun."),
            C(O("Dance badly with her.", "warm", then=[N("You step on her foot twice. She steps on yours four times. She counts.")],
                effects=_fx("clara", spark=3, comfort=2)),
              O("\"I'll watch. You're better at it.\"", "reserved", then=[S("clara", "sad", "Spoilsport. Fine. Watch, then.")],
                effects=_fx("clara", comfort=-1))),
        ], "Dating"),
    ],
    "sarah": [
        D("sd_quill_story", [
            S("sarah", "thoughtful", "My father kept his accounts with a goose quill until the day he died. He said steel nibs had no conscience."),
            S("sarah", "sad", "He trusted a handshake once. It cost him the mill. I've been keeping very careful records ever since."),
            C(O("\"He'd be proud of how careful you are.\"", "warm", then=[S("sarah", "shy", "I hope so. I think he'd also tell me to stop counting everything.")],
                effects=_fx("sarah", comfort=3, trust=2)),
              O("\"I'll never ask you to trust a handshake.\"", "honest", then=[
                  S("sarah", "thoughtful", "Thank you. Put it in writing. ...That was a joke. Mostly.")], effects=_fx("sarah", trust=4)),
              O("\"Sounds like he had some backbone.\"", "ambitious", then=[S("sarah", "neutral", "He did. It didn't help.")],
                effects=_fx("sarah", respect=2))),
        ]),
        D("sd_favourite_book", [
            S("sarah", "happy", "Ask me my favourite book. Go on. I've been waiting all week for someone to ask."),
            C(O("\"What's your favourite book?\"", "warm", then=[
                  S("sarah", "happy", "'A Grammar of the Valley Dialects.' Seven hundred pages. It's a love story, if you read the footnotes."),
                  S("sarah", "shy", "...I've never told anyone that and not had them laugh.")], effects=_fx("sarah", comfort=3, trust=2)),
              O("\"Let me guess. Something with a map in the front.\"", "witty", then=[
                  S("sarah", "laugh", "Two maps. And an index. You know me terribly well.")], effects=_fx("sarah", spark=3))),
        ]),
        D("sd_lecture", [
            S("sarah", "neutral", "I gave the lecture. Twelve people came. One fell asleep. One asked a question. I think about the question constantly."),
            S("sarah", "thoughtful", "He asked: 'If the founders were so wise, why did they build the town in a flood plain?'"),
            C(O("\"What did you tell him?\"", "honest", then=[
                  S("sarah", "happy", "That wisdom and good planning are different departments. He laughed. I wrote it down.")], effects=_fx("sarah", respect=3)),
              O("\"I'd have come. I'd have stayed awake.\"", "warm", then=[S("sarah", "shy", "Next time. Front row. I'll know where to look.")],
                effects=_fx("sarah", comfort=3, spark=1)),
              O("\"Because the soup was good here.\"", "witty", then=[S("sarah", "laugh", "That is, historically, not impossible.")],
                effects=_fx("sarah", spark=3))),
        ], "Close"),
        D("sd_lists", [
            N("Sarah takes out a small notebook. It's full of lists: books to read, roofs to fix, questions to ask Mr. Quill, and one titled 'You.'"),
            C(O("Ask what's on the 'You' list.", "flirty", then=[
                  S("sarah", "shy", "Item one: 'Laughs at the right moments.' Item two is private. Item three is also private. They're all private.")],
                effects=_fx("sarah", spark=4)),
              O("Pretend you didn't see it.", "reserved", then=[
                  S("sarah", "thoughtful", "Thank you. You saw it. I know you saw it. Thank you for pretending.")], effects=_fx("sarah", trust=3)),
              O("Add something to her book-list.", "warm", then=[
                  N("You write down a cookbook. She underlines it twice.")], effects=_fx("sarah", comfort=3))),
        ], "Close"),
        D("sd_secret_place", [
            S("sarah", "thoughtful", "There's a room in the Hall nobody uses. A reading room with one round window. I go there when the world is too loud."),
            S("sarah", "shy", "I've never shown anyone. I'm considering showing you. I'm weighing it carefully."),
            C(O("\"I'd be honoured. No rush.\"", "warm", then=[S("sarah", "happy", "No rush. Yes. That's exactly the right answer.")],
                effects=_fx("sarah", trust=4)),
              O("\"Show me now. Tonight.\"", "flirty", then=[S("sarah", "shy", "Tonight? That's — no. Soon. You're very — soon.")],
                effects=_fx("sarah", spark=3, trust=-1))),
        ], "Dating"),
        D("sd_truth_game", [
            S("sarah", "neutral", "Let's play a game. We each tell one true thing we've never told anyone. I'll go first, so you know I'm serious."),
            S("sarah", "shy", "I cried at your shop once. Week two. The soup tasted like my father's kitchen. I pretended it was the steam."),
            C(O("Tell her the truth about the pot.", "honest", then=[
                  S("sarah", "thoughtful", "It never empties. You mean that literally. ...I believe you. That's the strangest thing I've ever believed.")],
                effects=_fx("sarah", trust=5)),
              O("Tell her you're afraid of being alone.", "warm", then=[S("sarah", "sad", "Oh. Oh, me too. Every day. We could be less alone together.")],
                effects=_fx("sarah", comfort=4)),
              O("Make something up, charmingly.", "witty", then=[S("sarah", "neutral", "That's not true. I can tell. I always can.")],
                effects=_fx("sarah", trust=-3, spark=1))),
        ], "Close"),
        D("sd_rain_reading", [
            S("sarah", "happy", "Rainy evenings are for reading aloud. Do you know nobody's read aloud to me since I was nine?"),
            C(O("Read to her from whatever's nearest.", "warm", then=[
                  N("It's a seed catalogue. You read it like an epic. She laughs so hard she has to sit down.")], effects=_fx("sarah", comfort=3, spark=2)),
              O("\"Read to me instead.\"", "flirty", then=[
                  N("She reads you a page of the parish register like it's poetry. Somehow it is.")], effects=_fx("sarah", spark=3))),
        ]),
        D("sd_future_house", [
            S("sarah", "thoughtful", "I've drawn plans for a house. Not a big one. One room just for books, one just for sleeping, and a kitchen big enough for someone who cooks."),
            C(O("\"Someone who cooks. Anyone in particular?\"", "flirty", then=[S("sarah", "shy", "I'm not answering that. The answer is in the plans. Page two.")],
                effects=_fx("sarah", spark=4)),
              O("\"Show me the plans. I'll tell you where the pot goes.\"", "warm", then=[
                  S("sarah", "happy", "By the window. Obviously by the window. I've already drawn it there.")], effects=_fx("sarah", comfort=3, trust=2))),
        ], "Dating"),
    ],
    "victoria": [
        D("vd_first_deal", [
            S("victoria", "happy", "My first deal: I was fourteen. I bought a cartload of bruised apples and sold them to the cider press for twice the price."),
            S("victoria", "thoughtful", "My father didn't speak to me for a week. Then he gave me his ledger. I think that was love, in our family."),
            C(O("\"You were dangerous at fourteen.\"", "witty", then=[S("victoria", "laugh", "I'm dangerous now. I'm just better dressed.")],
                effects=_fx("victoria", spark=3)),
              O("\"Did anyone ever just tell you they were proud?\"", "warm", then=[
                  S("victoria", "sad", "...No. Not in words. Words were for contracts."), N("She looks at you for a long moment.")],
                effects=_fx("victoria", comfort=3, trust=2)),
              O("\"Twice the price is a good margin.\"", "ambitious", then=[S("victoria", "happy", "Finally, someone appreciates the numbers.")],
                effects=_fx("victoria", respect=3))),
        ]),
        D("vd_capital", [
            S("victoria", "neutral", "Ashford House offered me the capital office. Corner window. Twice the salary. Nobody there knows the price of grain from smell."),
            C(O("\"Will you take it?\"", "honest", then=[
                  S("victoria", "thoughtful", "A year ago I'd have signed before they finished the sentence. Now I keep finding reasons to stay. One of them is sitting here.")],
                effects=_fx("victoria", trust=3, spark=2)),
              O("\"Take it. You'd be magnificent.\"", "ambitious", then=[S("victoria", "neutral", "I would. That's the problem. I'd be magnificent and alone.")],
                effects=_fx("victoria", respect=3, comfort=-1)),
              O("\"Stay. Please.\"", "flirty", then=[S("victoria", "shy", "That's not a negotiating position. ...It's a very effective one.")],
                effects=_fx("victoria", spark=4))),
        ], "Close"),
        D("vd_cant_cook", [
            S("victoria", "laugh", "Confession: I can't cook. At all. I once burned water. I don't know how. The kettle doesn't know how."),
            C(O("\"I'll teach you. One recipe. Soup.\"", "warm", then=[S("victoria", "happy", "You'd trust me with the pot? That's either love or madness.")],
                effects=_fx("victoria", comfort=3, spark=1)),
              O("\"Then marry a cook.\"", "flirty", then=[S("victoria", "shy", "Are you volunteering? Don't answer. I'll negotiate badly.")],
                effects=_fx("victoria", spark=4)),
              O("\"Hire someone. You can afford it.\"", "ambitious", then=[S("victoria", "neutral", "I have. Three. They all quit. I'm very particular.")],
                effects=_fx("victoria", respect=1))),
        ]),
        D("vd_watch", [
            N("Victoria takes off her pocket watch and puts it face-down on the table. It's the first time you've seen her without it."),
            S("victoria", "thoughtful", "It was my father's. It runs four minutes fast. I've never fixed it. I like being early for everything."),
            C(O("\"Tonight, let's be late for something.\"", "flirty", then=[S("victoria", "laugh", "Late! Scandalous! ...Yes. Let's.")],
                effects=_fx("victoria", spark=4)),
              O("Turn it face up and wind it for her.", "warm", then=[S("victoria", "shy", "Nobody's touched that watch since he died. ...It's all right. It's you.")],
                effects=_fx("victoria", trust=4, comfort=2))),
        ], "Close"),
        D("vd_river_rights", [
            S("victoria", "neutral", "I'm fighting the Dunmere factors over river rights. If they win, the barges stop at Kessel. Oakhaven starves slowly."),
            C(O("\"What can I do?\"", "ambitious", then=[
                  S("victoria", "happy", "Feed the bargemen. A fed crew is a loyal crew. You'd be amazed.")], effects=_fx("victoria", respect=4)),
              O("\"You'll win. You always win.\"", "warm", then=[S("victoria", "thoughtful", "Not always. But I'd like to win this one for you.")],
                effects=_fx("victoria", comfort=2, trust=2)),
              O("\"Can we not talk about work tonight?\"", "honest", then=[S("victoria", "laugh", "Fair. Fine. Ask me something frivolous.")],
                effects=_fx("victoria", comfort=2))),
        ]),
        D("vd_frivolous", [
            S("victoria", "happy", "Ask me something frivolous. I've decided to be frivolous for one hour a week. This is the hour."),
            C(O("\"Favourite colour?\"", "witty", then=[S("victoria", "laugh", "Ledger green. No — sunset. Sunset over the river. Don't tell anyone I said sunset.")],
                effects=_fx("victoria", spark=3)),
              O("\"Best day of your life?\"", "warm", then=[
                  S("victoria", "thoughtful", "I'm revising that answer. Frequently. Recently.")], effects=_fx("victoria", comfort=2, spark=2)),
              O("\"If you weren't a factor, what would you be?\"", "honest", then=[
                  S("victoria", "shy", "A bargee. Just me and a boat and the river. Isn't that ridiculous?")], effects=_fx("victoria", trust=3))),
        ]),
        D("vd_partnership", [
            S("victoria", "thoughtful", "I've been drafting terms. For us. Don't laugh. I know how it sounds. Clause one: you stop working when you're tired."),
            S("victoria", "shy", "Clause two: so do I. That's as far as I got. I kept crossing it out."),
            C(O("\"Clause three: we have dinner every Sunday.\"", "warm", then=[S("victoria", "happy", "Agreed. Initialled. Binding.")],
                effects=_fx("victoria", comfort=4, trust=2)),
              O("\"Clause three: you kiss me now.\"", "flirty", then=[S("victoria", "laugh", "That's highly irregular. Motion carried.")],
                effects=_fx("victoria", spark=4))),
        ], "Dating"),
        D("vd_rest", [
            S("victoria", "sad", "I slept twelve hours last night. First time in years. I woke up terrified I'd missed something. I hadn't. Nothing needed me."),
            C(O("\"I needed you. Rested.\"", "warm", then=[S("victoria", "shy", "...That's the nicest thing anyone's ever said to me about sleep.")],
                effects=_fx("victoria", comfort=4)),
              O("\"Do it again. Make it a habit.\"", "honest", then=[S("victoria", "thoughtful", "A habit. Rest as a habit. I'll put it in the ledger.")],
                effects=_fx("victoria", trust=3))),
        ], "Close"),
    ],
}

GOODNIGHT = {
    "friend": [
        [N("You walk back the long way, past the shuttered stalls and the bridge. Neither of you suggests the short way."),
         S("{cid}", "happy", "Same time next week? I'm asking now so you can't make an excuse later.")],
        [N("It's late when you finally stand up. The lamplighter is already putting the lamps out, one by one."),
         S("{cid}", "thoughtful", "I didn't notice the time. I always notice the time. Goodnight. Thank you. Really.")],
        [N("At the corner, you both stop, unsure whether this is a wave or a hug. It's a hug. A slightly awkward, very good hug.")],
    ],
    "love": [
        [N("You walk home with your fingers laced. At the door, there's a kiss that goes on long enough for the lamp to flicker."),
         S("{cid}", "shy", "Goodnight. No — one more. Goodnight.")],
        [N("The evening ends the way the best ones do: neither of you wanting it to, and both of you knowing there'll be another."),
         S("{cid}", "happy", "Tomorrow. Or the day after. Soon. Promise me soon.")],
        [N("You sit on the step until the night gets cold, wrapped in one coat. Somewhere a dog barks. Somewhere the pot is simmering, waiting."),
         S("{cid}", "thoughtful", "I could stay out here forever. Don't let me. You have to work. ...Five more minutes.")],
        [N("A kiss on the forehead, a kiss on the hand, a kiss on the lips. Then a laugh, because it's ridiculous, and you do it again.")],
    ],
}


def _seen_ok(t: dict, seen: list[str]) -> bool:
    return t["id"] not in seen


def pick(game: "Game", cid: str, n: int = 2) -> list[list[dict]]:
    """Up to n unheard conversations for this person at this stage (pools refill once exhausted)."""
    b = people.bond(game.s, cid)
    stage = ORDER.index(b.stage) if b.stage in ORDER else 0
    pool = [t for t in TALK.get(cid, []) if ORDER.index(t["min"]) <= stage]
    fresh = [t for t in pool if _seen_ok(t, b.topics_seen)]
    if len(fresh) < n:
        # Everything's been said once: the old conversations can come round again.
        b.topics_seen = [x for x in b.topics_seen if not x.startswith(cid[0] + "d_")]
        fresh = list(pool)
    game.rng.shuffle(fresh)
    out = []
    for t in fresh[:n]:
        b.topics_seen.append(t["id"])
        out.append([dict(node) for node in t["nodes"]])
    return out


def goodnight(game: "Game", cid: str) -> list[dict]:
    band = "love" if people.bond(game.s, cid).stage in ROMANTIC else "friend"
    nodes = game.rng.choice(GOODNIGHT[band])
    out = []
    for node in nodes:
        node = dict(node)
        if node.get("say") == "{cid}":
            node["say"] = cid
        out.append(node)
    return out
