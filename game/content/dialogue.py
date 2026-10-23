"""Everyday conversation: greetings that notice your life, and topics that deepen.

build_talk() returns a scene: a heart event if one is due, otherwise a
context-aware greeting followed by one topic with a tone choice.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from ..core import clock, config, people
from ..core.scenes import C, N, O, S, scene
from . import characters as chars
from . import hearts

if TYPE_CHECKING:
    from ..core.game import Game

STAGE_ORDER = ["Stranger", "Acquaintance", "Friend", "Close", "Dating", "Partner", "Engaged", "Married"]


def stage_index(stage: str) -> int:
    return STAGE_ORDER.index(stage) if stage in STAGE_ORDER else 0


# ====================================================================== greetings
Greeting = tuple[Callable[["Game"], bool], str, str]


def _worked(g: "Game") -> float:
    return g.s.ledger.hours_worked


def _common_greetings(cid: str) -> list[tuple[int, Greeting]]:
    """(priority, (condition, expr, text)). Higher priority wins."""
    G: dict[str, list[tuple[int, Greeting]]] = {
        "clara": [
            (90, (lambda g: people.bond(g.s, "clara").hurt >= 40, "sad", "Oh. It's you. I'm... I'm fine. I'm painting. It's fine.")),
            (80, (lambda g: _missed(g, "clara"), "sad", "I sat on the bridge until the lamps went out. I kept thinking you'd come running. Isn't that silly.")),
            (70, (lambda g: g.s.player.energy < 25, "surprised", "You look like a dropped paintbrush. When did you last sit down? Sit. Sit, sit.")),
            (65, (lambda g: _worked(g) >= 11, "sad", "Eleven hours? Twelve? Your hands are shaking. The pot can wait, you know. It's infinite. You aren't.")),
            (60, (lambda g: _joyful(g, "clara"), "happy", "I can't stop thinking about last time. I keep smiling at strangers. They think I'm unwell.")),
            (55, (lambda g: "clara_mural" in g.s.flags and g.rng.random() < 0.3, "happy", "Someone stood in front of the mural for an hour today. Just stood there. I hid behind a pillar and cried a bit.")),
            (50, (lambda g: g.s.world.weather in ("Rain", "Storm"), "thoughtful", "Rain makes every colour deeper. Have you noticed? Everything looks like it's been varnished.")),
            (50, (lambda g: g.s.world.weather == "Snow", "happy", "Snow! The whole valley's a blank canvas. I want to paint it and I also want to lie down in it.")),
            (45, (lambda g: _new_tier(g), "happy", "I saw the new place! It's beautiful! It needs flowers. It needs SO many flowers.")),
            (40, (lambda g: g.s.player.hearth < 30, "thoughtful", "You've gone pale around the edges, like an old watercolour. Talk to me. What's wrong?")),
            (20, (lambda g: people.bond(g.s, "clara").stage in ("Partner", "Engaged", "Married"), "happy", "There you are. I saved you the best part of my day. It's this part.")),
            (10, (lambda g: True, "happy", "Hello, you. Come and stand in the flowers. It's good for you, I've decided.")),
            (10, (lambda g: True, "neutral", "Oh! Hi! Sorry, I'm — there's pollen everywhere. I'm mostly pollen today.")),
        ],
        "sarah": [
            (90, (lambda g: people.bond(g.s, "sarah").hurt >= 40, "neutral", "I'd prefer to keep this brief, if that's all right.")),
            (80, (lambda g: _missed(g, "sarah"), "sad", "You said you'd be there. I made a note of it. I'm looking at the note now. It's very neat.")),
            (75, (lambda g: "lied_to_sarah" in g.s.flags and g.rng.random() < 0.25, "thoughtful", "I keep thinking about what you said about the pot. 'A family recipe.' I'm still deciding what that means about us.")),
            (70, (lambda g: g.s.player.energy < 25, "thoughtful", "Your energy's measurably depleted. I can see it in your posture. Statistically, you need a chair.")),
            (65, (lambda g: _worked(g) >= 11, "neutral", "You worked eleven hours today. I know because I walked past four times. I'm not proud of that.")),
            (60, (lambda g: _joyful(g, "sarah"), "shy", "I wrote about our last evening in my notebook. Two pages. Then I wrote a footnote. The footnote is longer than the pages.")),
            (50, (lambda g: g.s.world.weather == "Clear" and g.hour >= 20, "happy", "Clear sky tonight. Visibility excellent. I'm only telling you because it's relevant. To stars. To us looking at them.")),
            (45, (lambda g: _new_tier(g), "happy", "I've updated your entry in the commercial register. Twice. I made the second one prettier.")),
            (40, (lambda g: g.s.player.hearth < 30, "thoughtful", "The soup's been different lately. Thinner. You don't have to explain. But you could, if you wanted.")),
            (20, (lambda g: people.bond(g.s, "sarah").stage in ("Partner", "Engaged", "Married"), "happy", "Hello. I've been saving up three interesting facts all day. You may have them in any order.")),
            (10, (lambda g: True, "neutral", "Oh. Good. You're here. I mean — good evening. Hello.")),
            (10, (lambda g: True, "thoughtful", "Do you know what year it was when Oakhaven got its first clock? Neither does anyone. It's driving me mad.")),
        ],
        "victoria": [
            (90, (lambda g: people.bond(g.s, "victoria").hurt >= 40, "neutral", "I have four minutes. Make them count.")),
            (80, (lambda g: _missed(g, "victoria"), "angry", "You stood me up. I don't get stood up. I don't even get delayed. I want an explanation, itemised.")),
            (72, (lambda g: g.s.rival.active and not g.s.rival.resolved and g.rng.random() < 0.4, "angry", "His posters are on MY warehouse wall. I've had them scraped off twice. Tell me you've got a plan.")),
            (70, (lambda g: g.s.player.energy < 25, "thoughtful", "You're running on fumes. I know the look. I've owned the look. Sit down before you fall down.")),
            (65, (lambda g: _worked(g) >= 11 and "victoria_h3" in g.s.flags, "sad", "Eleven hours. I used to be proud of that number. Now I just see what it costs. Come here.")),
            (64, (lambda g: _worked(g) >= 11 and "victoria_h3" not in g.s.flags, "happy", "Eleven hours! Now that's a work ethic. You and I are going to get along.")),
            (60, (lambda g: _joyful(g, "victoria"), "shy", "I cancelled a meeting this morning because I was thinking about last night. CANCELLED. Me.")),
            (50, (lambda g: _new_tier(g), "happy", "I saw the expansion. Good location, decent frontage, overpaid for the lease. I'm so proud of you I could scream.")),
            (45, (lambda g: g.s.loan.balance > 0 and g.rng.random() < 0.3, "thoughtful", "Quill's got you at three-tenths of a percent a day. That's over a hundred a year. Pay it down before it pays itself up.")),
            (40, (lambda g: g.s.player.hearth < 30, "thoughtful", "You look like I used to look. That isn't a compliment. What's going on?")),
            (20, (lambda g: people.bond(g.s, "victoria").stage in ("Partner", "Engaged", "Married"), "happy", "There you are. I left the docks at six. On purpose. For you. Be impressed.")),
            (10, (lambda g: True, "neutral", "You've got two minutes and then I have to — no. No, I don't, actually. Sit down.")),
            (10, (lambda g: True, "happy", "Ah. My favourite anomaly. What's the pot done today?")),
        ],
        "barnaby": [
            (70, (lambda g: g.s.player.energy < 25, "sad", "You look like the mill wheel after a flood, young cook. Sit down before you're swept off.")),
            (60, (lambda g: g.s.world.weather in ("Rain", "Storm"), "neutral", "Rain. River'll be up by morning. Rosie loved a rainy evening. Said it made the fire worth having.")),
            (50, (lambda g: _new_tier(g), "happy", "I told everyone at the Kettle! 'That's my cook,' I said. 'I was there for the first bowl.' Bored them senseless.")),
            (10, (lambda g: True, "happy", "Evening, young cook! Still slurping your soup, I'll have you know. Loudest in the valley.")),
            (10, (lambda g: True, "neutral", "Ah, there you are. Sit with an old man. My knees are telling the weather again.")),
        ],
        "garrick": [
            (70, (lambda g: _worked(g) >= 11, "thoughtful", "Eleven hours. I know that face. I wore it for four years. What'll it be — and don't say 'the usual.'")),
            (60, (lambda g: g.s.player.hearth < 30, "neutral", "You look like a man who's forgotten what he's for. Or a woman. Or whatever you are. A cook, anyhow.")),
            (10, (lambda g: True, "neutral", "Evening. Your stool's free. It's always free. Nobody else dares sit on it.")),
            (10, (lambda g: True, "happy", "There's my best customer who never drinks enough. Sit.")),
        ],
        "lily": [
            (60, (lambda g: "lily_apprentice" in g.s.flags, "happy", "I swept the WHOLE floor. And the corners. And under the pot. There's a lot of under-the-pot.")),
            (10, (lambda g: True, "happy", "I've got four coppers today! Four! One more and I'm rich.")),
            (10, (lambda g: True, "neutral", "Hi. Are you going to be busy forever? Because I've got questions.")),
        ],
        "martha": [
            (10, (lambda g: True, "neutral", "Good evening. Posture, dear. You're stooping like a question mark.")),
            (10, (lambda g: True, "happy", "Ah. The cook. My pupils speak of nothing else. I've had three essays about your soup.")),
        ],
        "toby": [
            (10, (lambda g: True, "happy", "Hey! Got anything for me? A quote? A scoop? A rumour? I'll take a rumour.")),
            (10, (lambda g: True, "neutral", "Post's late again. Don't tell anyone. They think I'm reliable.")),
        ],
        "sebastian": [
            (60, (lambda g: g.s.rival.cookoff_result == "won", "thoughtful", "The victor. Come to look at the ruins, have you?")),
            (60, (lambda g: g.s.rival.cookoff_result == "lost", "happy", "Ah. The magician whose magic ran out. How are we feeling?")),
            (10, (lambda g: True, "neutral", "You again. Every time I turn around, there you are, smelling of barley.")),
        ],
    }
    return G.get(cid, [(10, (lambda g: True, "neutral", "Hello."))])


def _missed(g: "Game", cid: str) -> bool:
    m = people.recent_memory(g.s, cid, within=2, feelings=("hurt",))
    return bool(m and ("Waited" in m.text or "didn't" in m.text))


def _joyful(g: "Game", cid: str) -> bool:
    m = people.recent_memory(g.s, cid, within=1, feelings=("joy", "tender"))
    return bool(m)


def _new_tier(g: "Game") -> bool:
    t = g.s.business.tier
    return t > 0 and f"tier_{t}" in g.s.flags and g.day - g.s.flags[f"tier_{t}"] <= 2


def greeting(game: "Game", cid: str) -> dict:
    options = [(p, gr) for p, gr in _common_greetings(cid) if gr[0](game)]
    top = max(p for p, _ in options)
    best = [gr for p, gr in options if p == top]
    b = people.bond(game.s, cid)
    last = next((k for k in reversed(b.topics_seen) if k.startswith("gr:")), "")
    if top <= 10:
        # No news to react to: open with something fresh rather than the same hello every night.
        from . import smalltalk
        if game.rng.random() < 0.5:
            expr, text = smalltalk.line(game, cid)
            return S(cid, expr, text)
        best = [gr for gr in best if f"gr:{smalltalk._key(gr[2])}" != last] or best
        _, expr, text = game.rng.choice(best)
        b.topics_seen = [k for k in b.topics_seen if not k.startswith("gr:")] + [f"gr:{smalltalk._key(text)}"]
        return S(cid, expr, text)
    _, expr, text = game.rng.choice(best)
    return S(cid, expr, text)


# ====================================================================== topics
def T(tid: str, stage: str, setup: list[dict], options: list[dict], cond: dict | None = None) -> dict:
    return {"id": tid, "stage": stage, "nodes": setup + [C(*options)], "cond": cond or {}}


def R(who: str, expr: str, text: str) -> list[dict]:
    return [S(who, expr, text)]


TOPICS: dict[str, list[dict]] = {}

TOPICS["clara"] = [
    T("c_colours", "Acquaintance", [S("clara", "thoughtful", "Quick question. What's your favourite colour? You have to answer fast. No thinking. Thinking ruins it.")], [
        O("\"The orange of the pot at dawn.\"", "warm", R("clara", "happy", "Oh, that's a good one. That's cadmium with a heart.")),
        O("\"Whatever colour your hands are today.\"", "flirty", R("clara", "shy", "That's — today it's mostly green. You like green? ...You like my hands.")),
        O("\"Black. It goes with everything.\"", "witty", R("clara", "laugh", "Black! You philistine! I'm painting you a rainbow and you're going to keep it on your wall.")),
    ]),
    T("c_bees", "Acquaintance", [S("clara", "angry", "That bee came back. The marigold bee. He brought FRIENDS.")], [
        O("\"Charge them rent.\"", "ambitious", R("clara", "laugh", "Rent! In what? Honey? Actually... actually that's not bad.")),
        O("\"They just think your flowers are the best in the valley.\"", "warm", R("clara", "shy", "Well. They're not wrong. Don't tell them I said so.")),
        O("\"I'll defend your honour. With a ladle.\"", "witty", R("clara", "laugh", "My hero. Armed with soup.")),
    ]),
    T("c_selling", "Acquaintance", [S("clara", "thoughtful", "Do you ever feel strange, charging for something you love? I wrap a bouquet and someone hands me a coin and I think: that's not what it's worth. Not more or less. Just... not that.")], [
        O("\"Every day. I try not to count the bowls.\"", "honest", R("clara", "happy", "'Don't count the bowls.' I like that. I'm going to stop counting the stems.")),
        O("\"The coin is how we keep doing what we love.\"", "ambitious", R("clara", "thoughtful", "Mm. I suppose. I just wish it didn't feel like a fence between us and the thing.")),
        O("\"Then charge in hugs.\"", "flirty", R("clara", "laugh", "Business would be terrible. Customers would be fantastic.")),
    ]),
    T("c_mother", "Friend", [S("clara", "sad", "Sometimes I write letters to my mother. I don't send them. I paint over them. There are seven letters under the sign I made you.")], [
        O("\"What do they say?\"", "warm", R("clara", "thoughtful", "Mostly 'look what I made.' Once, 'come home.' Once, 'don't.'")),
        O("\"Send the next one. What's the worst that happens?\"", "honest", R("clara", "sad", "She doesn't write back. Which she already doesn't. You're right. I hate that you're right.")),
        O("\"I love that my sign is a secret.\"", "flirty", R("clara", "shy", "It's not a secret anymore. Now it's ours.")),
    ]),
    T("c_hours", "Friend", [S("clara", "neutral", "How many hours did you work today? Don't round down. I can tell when people round down.")], [
        O("Tell her the exact number.", "honest", R("clara", "thoughtful", "Thank you for not lying. Now: how many hours did you spend being a person?")),
        O("\"Enough to deserve this conversation.\"", "witty", R("clara", "laugh", "Smooth. Too smooth. I'm suspicious and charmed.")),
        O("\"As many as it takes to grow.\"", "ambitious", R("clara", "sad", "Grow into what, though? You're already the right shape.")),
    ]),
    T("c_paint_me", "Friend", [S("clara", "happy", "I want to paint the town. Not a picture OF it. Paint it. Every door a different colour. Would you let me paint your shop door?")], [
        O("\"Any colour you like.\"", "warm", R("clara", "happy", "Oh, you'll regret that. It's going to be SO yellow."), ),
        O("\"Only if it's the colour of your eyes.\"", "flirty", R("clara", "shy", "That's — green. That's just green. ...Fine. Green.")),
        O("\"Will it bring in customers?\"", "ambitious", R("clara", "neutral", "It'll bring in joy. Customers follow joy. Usually. Mostly.")),
    ]),
    T("c_fear", "Close", [S("clara", "thoughtful", "What are you afraid of? Really afraid. Not spiders. The 3am one.")], [
        O("\"Waking up rich and alone.\"", "honest", R("clara", "sad", "Me too. Except the rich part. I'll be poor and alone. Equally scary, cheaper.")),
        O("\"Failing. Losing the shop. Losing the pot.\"", "ambitious", R("clara", "thoughtful", "The pot's not going anywhere. I think it likes you. I'd worry more about losing you.")),
        O("\"Right now? That you'll get bored of me.\"", "flirty", R("clara", "laugh", "Bored! Of you! You're the least boring thing in this valley and the valley has a bee with a vendetta.")),
    ]),
    T("c_future", "Dating", [S("clara", "shy", "Can I tell you a thing I've been imagining? A little house. A garden. Paint everywhere. You cooking. Me ruining the kitchen table. Is that too much?")], [
        O("\"That's exactly the right amount.\"", "warm", R("clara", "happy", "Oh good. Oh GOOD. I've already picked the curtains in my head. They're awful.")),
        O("\"A house costs thirty-six hundred dollars.\"", "ambitious", R("clara", "laugh", "Ha! Of course you know the number. You romantic.")),
        O("\"Can the garden have a bee hotel?\"", "witty", R("clara", "laugh", "For my nemesis? ...Yes. Keep your enemies close.")),
    ]),
    T("c_saturday", "Partner", [S("clara", "happy", "I loved Saturday. The customers kept asking if the flowers were for sale. I said no, they're for looking at. A man cried. A good cry.")], [
        O("\"You make the shop feel like a home.\"", "warm", R("clara", "shy", "It IS a home. Just a very busy one, with a till.")),
        O("\"Next Saturday, sell them. We'd make a fortune.\"", "ambitious", R("clara", "neutral", "No. Some things are just for looking at. You're one of them.")),
        O("\"Did you charge the man for the cry?\"", "witty", R("clara", "laugh", "I gave him a carnation. We're even.")),
    ]),
    T("c_married", "Married", [S("clara", "thoughtful", "I painted you this morning while you were asleep. You frown when you sleep. Like you're doing sums. Are you doing sums?")], [
        O("\"Probably. I'm working on stopping.\"", "honest", R("clara", "happy", "Then I'll paint you every morning until the frown's gone. It's a long project. I've got time.")),
        O("\"I'm dreaming about you. It's complicated.\"", "flirty", R("clara", "laugh", "Complicated how? No — don't answer. I'll paint it instead.")),
        O("\"Show me the painting.\"", "warm", R("clara", "shy", "Only if you promise not to fix your hair. You have perfect morning hair.")),
    ]),
]

TOPICS["sarah"] = [
    T("s_clock", "Acquaintance", [S("sarah", "thoughtful", "Oakhaven's clock tower runs four minutes fast. It has since year ninety. Everyone knows. Nobody fixes it. Why?")], [
        O("\"Because everyone likes having four extra minutes.\"", "witty", R("sarah", "laugh", "That's a better theory than any of mine. I'm furious.")),
        O("\"Somebody should fix it.\"", "honest", R("sarah", "happy", "THANK you. I've written to the council eleven times.")),
        O("\"Maybe it's not wrong. Maybe we're slow.\"", "warm", R("sarah", "thoughtful", "...I'm going to be thinking about that for a week.")),
    ]),
    T("s_job", "Acquaintance", [S("sarah", "neutral", "People ask what archivists do. I say we decide what gets remembered. Then they stop asking. It's very effective.")], [
        O("\"What would you remember about today?\"", "warm", R("sarah", "shy", "...This conversation. Possibly. Filed under 'pleasant surprises.'")),
        O("\"That's a lot of power.\"", "ambitious", R("sarah", "thoughtful", "Yes. That's why I'm careful. A cut page can rewrite a century.")),
        O("\"And who remembers the archivists?\"", "honest", R("sarah", "sad", "Nobody. That's sort of the point. We're the frame, not the painting.")),
    ]),
    T("s_lies", "Acquaintance", [S("sarah", "thoughtful", "A man told me today my hair looked nice. It didn't. I'd been rained on. Why do people do that?")], [
        O("\"Kindness, probably.\"", "warm", R("sarah", "thoughtful", "Kindness built on a false premise. Hm. I'll allow it. Provisionally.")),
        O("\"It looks nice now.\" (It does.)", "flirty", R("sarah", "shy", "...Is that true? It is, isn't it. You don't lie. Oh no.")),
        O("\"Some people can't handle the truth.\"", "honest", R("sarah", "happy", "Exactly. I can. I'd rather be told I look like a drowned owl.")),
    ]),
    T("s_research", "Friend", [S("sarah", "happy", "I found a letter from year nineteen. A woman writing to her sister: 'The Hearth gave us supper again. We ate together. Nobody counted.' Isn't that lovely?")], [
        O("\"Nobody counted. My grandmother said that.\"", "honest", R("sarah", "surprised", "Your grandmother said 'nobody counted'? ...That's not a common phrase. I need to look into her family.")),
        O("\"It is lovely. Read me more.\"", "warm", R("sarah", "shy", "You want — all right. I've got forty more. I'll read slowly.")),
        O("\"Sounds like a terrible business model.\"", "witty", R("sarah", "laugh", "The Hearth had no business model! That's the — oh, you're teasing me. Good.")),
    ]),
    T("s_father", "Friend", [S("sarah", "sad", "My father still won't shake hands with anyone. Sixty-eight years old. He bows, like a diplomat. Everyone thinks he's eccentric.")], [
        O("\"He's protecting himself. Like you do.\"", "honest", R("sarah", "thoughtful", "...Yes. I suppose I'm my father's daughter. I've never said that out loud.")),
        O("\"Introduce me. I'll bow back.\"", "warm", R("sarah", "happy", "He'd like that. He'd pretend not to. He'd like it.")),
        O("\"Handshakes are overrated anyway.\"", "witty", R("sarah", "laugh", "Contracts. Written, signed, witnessed. The Whitlock way.")),
    ]),
    T("s_promises", "Friend", [S("sarah", "neutral", "Philosophical question: is a promise you couldn't keep still a broken promise? Even if you tried?")], [
        O("\"Yes. That's why you only promise what you can keep.\"", "honest", R("sarah", "happy", "Correct. You'd make an excellent archivist. Terrifyingly principled.")),
        O("\"No. Trying is what matters.\"", "warm", R("sarah", "thoughtful", "My heart agrees with you. My notebook doesn't. They're arguing.")),
        O("\"Depends who you promised.\"", "witty", R("sarah", "neutral", "That's a lawyer's answer. I'm writing it down so I can be annoyed at it later.")),
    ]),
    T("s_alone", "Close", [S("sarah", "sad", "Six years in that archive. Some weeks I don't speak to a living soul. I talk to the dead ones. They're excellent listeners and terrible company.")], [
        O("\"Talk to me instead. I'll listen badly.\"", "warm", R("sarah", "shy", "Badly is perfect. Badly means you're alive.")),
        O("\"I know that feeling. The pot doesn't talk back either.\"", "honest", R("sarah", "thoughtful", "Two lonely people with very enduring objects. That's practically a support group.")),
        O("\"The dead are less likely to lie to you.\"", "witty", R("sarah", "laugh", "That's — horribly true. You're horrible. Stay.")),
    ]),
    T("s_lecture", "Dating", [S("sarah", "shy", "I gave the lecture. Twelve people came. Then twenty. Somebody stood at the back. Was that you? It was you.")], [
        O("\"Best two hours of my week.\"", "warm", R("sarah", "happy", "It was ninety minutes. But I'll accept the rounding, this once.")),
        O("\"I had to close early to make it.\"", "honest", R("sarah", "surprised", "You closed early? For me? ...I'm noting that. In ink.")),
        O("\"You were magnificent. Also very nervous.\"", "witty", R("sarah", "laugh", "I dropped my notes TWICE. You noticed. Of course you noticed.")),
    ]),
    T("s_books", "Partner", [S("sarah", "thoughtful", "I've been keeping your books. You undercharge on rainy days and overcharge on festival days. It averages out. I hate that it averages out.")], [
        O("\"Fix it. You're better at this than me.\"", "ambitious", R("sarah", "happy", "I'll fix everything. It's my love language. Footnotes and corrections.")),
        O("\"Rainy days, people need it more.\"", "warm", R("sarah", "shy", "...That's not in any ledger. That's — fine. That's a good reason. Keep undercharging.")),
        O("\"Thank you. Honestly. I'd be lost.\"", "honest", R("sarah", "happy", "You'd be eleven percent less profitable and slightly more cheerful. Lost is strong.")),
    ]),
    T("s_married", "Married", [S("sarah", "shy", "I catalogued our wedding gifts. Forty-one items. Barnaby gave us a jar of pickled onions with a bow on it. I've given it its own shelf.")], [
        O("\"It deserves its own shelf.\"", "warm", R("sarah", "laugh", "It's the most honest gift anyone's ever given anyone. Pickled onions don't pretend.")),
        O("\"What did you catalogue me as?\"", "flirty", R("sarah", "shy", "'Item one. Irreplaceable. Do not lend.'")),
        O("\"Forty-one? I counted forty.\"", "witty", R("sarah", "laugh", "The forty-first was the morning after. I counted it. Don't look at me like that.")),
    ]),
]

TOPICS["victoria"] = [
    T("v_contracts", "Acquaintance", [S("victoria", "neutral", "Everyone in this valley does business on handshakes and memory. It's adorable. It's also why half of them are owed money.")], [
        O("\"And you do business on paper.\"", "witty", R("victoria", "happy", "Triplicate. One for them, one for me, one for when they lie about the first two.")),
        O("\"Maybe trust is worth some losses.\"", "warm", R("victoria", "thoughtful", "Trust is a line item with no ceiling. ...But I take your point. Unwillingly.")),
        O("\"Teach me. Contracts, ledgers, all of it.\"", "ambitious", R("victoria", "happy", "Oh, I'd love that. You'll hate it. You'll be brilliant.")),
    ]),
    T("v_price", "Acquaintance", [S("victoria", "thoughtful", "What's your price this week? ... And what's your reputation? Because those two numbers should be talking to each other.")], [
        O("\"They're on speaking terms. Barely.\"", "witty", R("victoria", "laugh", "Get them to dinner. A price that matches your standing is money you're leaving on the table.")),
        O("\"I keep it low. People should be able to eat.\"", "warm", R("victoria", "thoughtful", "Generous. Strategically generous, even — cheap bowls make regulars. Regulars make you.")),
        O("\"I'll raise it. Tell me how much.\"", "ambitious", R("victoria", "happy", "Raise it until a few people complain. Then lower it by a quarter. That's the price.")),
    ]),
    T("v_capital", "Acquaintance", [S("victoria", "neutral", "The capital is loud, expensive and full of people who'd sell their mothers for a good lease. I miss it every single day.")], [
        O("\"Then why are you here?\"", "honest", R("victoria", "sad", "Because in the capital, I'd become someone I don't like. Here, I'm only someone I'm mildly irritated by.")),
        O("\"I'd love to see it someday.\"", "ambitious", R("victoria", "happy", "I'll show you. The good bits. And the bit where the fish market is. Avoid that.")),
        O("\"Oakhaven has better soup.\"", "witty", R("victoria", "laugh", "That's because Oakhaven has YOU. It's an unfair market.")),
    ]),
    T("v_father", "Friend", [S("victoria", "thoughtful", "My father ran a fishing fleet. Twelve boats. He'd wake at four and come home at ten, and on Sundays he'd do the books. I thought that was love.")], [
        O("\"Wasn't it?\"", "honest", R("victoria", "sad", "It was a kind of love. The kind that leaves you alone with it. I'd like a different kind.")),
        O("\"That's not love. That's work.\"", "warm", R("victoria", "thoughtful", "...I've built my whole life on not knowing the difference.")),
        O("\"Twelve boats is impressive.\"", "ambitious", R("victoria", "happy", "Isn't it? He'd have liked you. He'd have tried to hire you.")),
    ]),
    T("v_rest", "Friend", [S("victoria", "neutral", "Garrick says I should take a day off. I asked him what for. He gave me a look like I'd kicked a dog.")], [
        O("\"Take one with me.\"", "flirty", R("victoria", "shy", "...That's not fair. You can't make the day off sound appealing. That's cheating.")),
        O("\"Rest is how you last.\"", "honest", R("victoria", "thoughtful", "You sound like a doctor I once ignored. He was right too.")),
        O("\"Days off are for people without plans.\"", "ambitious", R("victoria", "happy", "Ha! Finally, someone who speaks my language. ...Is it a bad language? It might be a bad language.")),
    ]),
    T("v_sebastian_rumour", "Friend", [S("victoria", "angry", "There's a rumour Sebastian's looking at Oakhaven. HIS name. In MY valley.")], [
        O("\"Let him come. We'll be ready.\"", "ambitious", R("victoria", "happy", "We. You said 'we.' Good. I'll start a file.")),
        O("\"Are you all right?\"", "warm", R("victoria", "sad", "No. Yes. Ask me again when he's actually here.")),
        O("\"He can't hurt you here.\"", "honest", R("victoria", "thoughtful", "He can always hurt me. But I'm less alone here. That counts.")),
    ], cond={"flag": "knows_victoria_past"}),
    T("v_fear", "Close", [S("victoria", "thoughtful", "Do you know what scares me? Not losing money. I've lost money. It's being in a room with someone and not knowing what they're going to take.")], [
        O("\"I'm not going to take anything.\"", "honest", R("victoria", "shy", "I know. That's what scares me most. I have no idea what to do with someone who doesn't.")),
        O("\"Then I'll give you something instead. Supper. Tomorrow.\"", "warm", R("victoria", "happy", "Supper. A transaction where nobody profits. How radical.")),
        O("\"You could take something from me. My heart, maybe.\"", "flirty", R("victoria", "laugh", "That's the worst line I've ever heard. I'm keeping it.")),
    ]),
    T("v_plan", "Dating", [S("victoria", "shy", "I wrote you into my calendar. Not as a meeting. Just your name. Every evening. In pencil, because I'm not insane.")], [
        O("\"Use ink.\"", "flirty", R("victoria", "shy", "Ink. You're asking for ink. ...I bought a new pen this morning. I hadn't decided what for.")),
        O("\"Pencil is fine. Pencil is honest.\"", "honest", R("victoria", "thoughtful", "Pencil means I can still run. Ink means I've decided not to. I'll get there.")),
        O("\"Do I get a calendar too? I'll write you in.\"", "warm", R("victoria", "laugh", "You keep a calendar? You keep a TIN. With coins in it. You're a menace.")),
    ]),
    T("v_partner", "Partner", [S("victoria", "happy", "Friday's numbers: up eighteen percent with me on the floor. I have charts. Do you want the charts? I'm showing you the charts.")], [
        O("\"Show me every chart.\"", "ambitious", R("victoria", "happy", "This is the most romantic thing anyone has ever said to me.")),
        O("\"I'd rather show you dinner.\"", "warm", R("victoria", "laugh", "Fine. Dinner. Then charts.")),
        O("\"Eighteen? I thought you'd say twenty.\"", "witty", R("victoria", "angry", "It was a slow afternoon! The weather! I'll get you twenty!")),
    ]),
    T("v_married", "Married", [S("victoria", "thoughtful", "I stood on the porch this morning for ten minutes doing nothing. Then I realised I wasn't doing nothing. I was being happy. It's quite hard. I'm out of practice.")], [
        O("\"Practise with me.\"", "warm", R("victoria", "shy", "Every morning. I'll make it a standing appointment.")),
        O("\"Ten minutes? Aim for fifteen.\"", "witty", R("victoria", "laugh", "Fifteen! You slave-driver.")),
        O("\"I'm proud of you.\"", "honest", R("victoria", "shy", "Say it again. No, say it slower.")),
    ]),
]

TOPICS["barnaby"] = [
    T("b_mill", "Acquaintance", [S("barnaby", "happy", "Fifty years on that wheel. Know what I miss? The noise. Mill's never quiet. House is always quiet now.")], [
        O("\"Come to the shop. It's never quiet.\"", "warm", R("barnaby", "happy", "Don't think I won't. I'll be underfoot every day.")),
        O("\"Do you ever go back there?\"", "honest", R("barnaby", "sad", "Once a year. On her birthday. I sit on the step and listen to the river do the work.")),
        O("\"I'd never miss the noise.\"", "witty", R("barnaby", "laugh", "You say that now. Wait till you're old and the only noise is your knees.")),
    ]),
    T("b_advice", "Friend", [S("barnaby", "thoughtful", "Want some advice nobody asked for? Every penny you save is a penny you'll spend on a doctor later. Spend some on supper with someone.")], [
        O("\"I'll take that advice.\"", "warm", R("barnaby", "happy", "First time anyone's said that to me in forty years!")),
        O("\"Pennies are how I stay open.\"", "ambitious", R("barnaby", "neutral", "Aye. Just don't stay open so long you forget to close.")),
        O("\"Was that Rosie's advice?\"", "honest", R("barnaby", "sad", "It was. I didn't take it. Learn from my mistake.")),
    ]),
    T("b_fishing", "Friend", [S("barnaby", "happy", "Caught a trout this long on Sunday! Well. This long. Well. It was a trout.")], [
        O("\"Bring it to the pot. We'll eat it together.\"", "warm", R("barnaby", "laugh", "Your pot doesn't need my trout! But I'll bring it. For company.")),
        O("\"Was it this long?\" Hold your hands very wide.", "witty", R("barnaby", "laugh", "Exactly that long! You're the only honest one in this valley.")),
        O("\"Teach me to fish one Sunday.\"", "honest", R("barnaby", "happy", "Sunday at the bridge. Bring patience. Leave the pot.")),
    ]),
]

TOPICS["garrick"] = [
    T("g_beer", "Acquaintance", [S("garrick", "neutral", "Know the secret to a good tavern? It's not the beer. It's knowing when to stop talking.")], [
        O("\"So you're about to stop talking.\"", "witty", R("garrick", "laugh", "Cheek. I like it.")),
        O("\"What's the secret to a good restaurant?\"", "ambitious", R("garrick", "thoughtful", "Knowing when to stop growing. Took me four years and a divorce to learn that one.")),
        O("\"I'll listen as long as you talk.\"", "warm", R("garrick", "happy", "Dangerous offer, that. I've got thirty years of stories.")),
    ]),
    T("g_staff", "Friend", [S("garrick", "thoughtful", "Your people. The ones who work for you. You ever ask them how they are? Not 'are you coming in' — how they ARE?")], [
        O("\"Not enough. I'll start.\"", "honest", R("garrick", "happy", "Good. A happy kitchen cooks better. Even with a magic pot.")),
        O("\"They're paid to do a job.\"", "ambitious", R("garrick", "neutral", "And you're paid to cook. Is that all you are?")),
        O("\"I try. I thank them every chance I get.\"", "warm", R("garrick", "happy", "Then you're a better boss than I ever was.")),
    ], cond={"has_staff": True}),
    T("g_wife", "Close", [S("garrick", "sad", "Got a letter from my ex-wife yesterday. First in twenty years. She's remarried. Happy. Wanted me to know she forgave me.")], [
        O("\"How do you feel?\"", "warm", R("garrick", "thoughtful", "Lighter. Like I've put down a crate I forgot I was carrying.")),
        O("\"Did you write back?\"", "honest", R("garrick", "neutral", "Not yet. Don't know what to say. 'Thank you' seems small.")),
        O("\"Have a drink on me.\"", "witty", R("garrick", "laugh", "On you? In my own tavern? Go on, then.")),
    ]),
]

TOPICS["lily"] = [
    T("l_school", "Acquaintance", [S("lily", "neutral", "Miss Pell says I'm good at sums. Do you need sums? I'll do your sums for a bowl.")], [
        O("\"Deal. You're my accountant now.\"", "warm", R("lily", "happy", "Accountant! That's a real job! With a hat?")),
        O("\"What's 7 times 8?\"", "witty", R("lily", "laugh", "Fifty-six. Easy. Ask me a hard one. Ask me about soup.")),
        O("\"Stay in school, Lily.\"", "honest", R("lily", "neutral", "I AM in school. I'm in school AND I'm here. I'm double.")),
    ]),
    T("l_dream", "Friend", [S("lily", "thoughtful", "When I'm grown up I'm going to have a pot like yours. Or a cart. Or a whole restaurant. With a sign. With MY name.")], [
        O("\"You'll have one. I'll make sure of it.\"", "warm", R("lily", "happy", "Promise? Pinky promise? That's binding, you know.")),
        O("\"Start saving now.\"", "ambitious", R("lily", "neutral", "I've got eleven coppers. How many is a restaurant?")),
        O("\"What will the sign say?\"", "witty", R("lily", "happy", "'LILY'S.' Just that. In gold. Big.")),
    ]),
]

TOPICS["martha"] = [
    T("m_class", "Acquaintance", [S("martha", "neutral", "I asked my class to write about the most important person in Oakhaven. Four wrote about you. One wrote about the pot.")], [
        O("\"What did the pot essay say?\"", "witty", R("martha", "happy", "'The pot is kind because it never says no.' I gave it full marks.")),
        O("\"I'm honoured.\"", "warm", R("martha", "neutral", "You should be. One wrote about the mayor. He'll be terribly jealous.")),
        O("\"Who wrote about the others?\"", "honest", R("martha", "thoughtful", "Mothers, mostly. As it should be.")),
    ]),
    T("m_rest", "Friend", [S("martha", "thoughtful", "Forty years of teaching. Do you know what I wish someone had told me at your age? Nobody gives you a prize for being tired.")], [
        O("\"I'll remember that.\"", "warm", R("martha", "happy", "Good. There'll be a test.")),
        O("\"Some of us don't have a choice.\"", "honest", R("martha", "neutral", "Everyone has a choice, dear. Some choices are just expensive.")),
        O("\"Is there a prize for being well-rested?\"", "witty", R("martha", "laugh", "Yes. It's called being alive at seventy.")),
    ]),
]

TOPICS["toby"] = [
    T("t_news", "Acquaintance", [S("toby", "happy", "Big scoop: Mrs. Hendry's goat ate the mayor's hat. I'm calling it 'Goat of Office.' Too much?")], [
        O("\"Perfect. Front page.\"", "warm", R("toby", "happy", "You think so? I'm framing that if they print it.")),
        O("\"Try 'Hat Trick.'\"", "witty", R("toby", "laugh", "Oh, that's better. That's MUCH better. I'm stealing it.")),
        O("\"Write about something that matters.\"", "honest", R("toby", "thoughtful", "Like what? ...Like the kids at Saint Brigid's? Hm. Maybe.")),
    ]),
    T("t_gazette", "Friend", [S("toby", "neutral", "The Gazette editor says I'm 'enthusiastic but undisciplined.' Is that bad?")], [
        O("\"It's a start. Discipline can be learned.\"", "honest", R("toby", "happy", "Can it? I'll learn it. Tomorrow. Probably.")),
        O("\"Enthusiasm can't be taught. Keep it.\"", "warm", R("toby", "happy", "That's going on my wall.")),
        O("\"Bring me gossip and I'll train you.\"", "ambitious", R("toby", "laugh", "A mentor! With soup!")),
    ]),
]

TOPICS["sebastian"] = [
    T("se_craft", "Acquaintance", [S("sebastian", "neutral", "Do you know how long it takes to make a proper consommé? Two days. Clarified with egg white, strained through linen. You make soup by lifting a lid.")], [
        O("\"Two days of love. I respect that.\"", "warm", R("sebastian", "surprised", "...You respect it. Hm. That's not the fight I prepared for.")),
        O("\"And mine's still better.\"", "ambitious", R("sebastian", "angry", "We'll see what the town says at the Cook-Off, magician.")),
        O("\"Lifting a lid can be very hard on a bad day.\"", "honest", R("sebastian", "thoughtful", "...Yes. I suppose it can.")),
    ]),
    T("se_alone", "Friend", [S("sebastian", "thoughtful", "My father ran a kitchen with his fists. Everything I make, I make so nobody can ever tell me it's not good enough. Ridiculous, isn't it.")], [
        O("\"It's not ridiculous. It's sad.\"", "honest", R("sebastian", "sad", "...Don't be kind to me. I don't know where to put it.")),
        O("\"Your food is good enough. It's more than enough.\"", "warm", R("sebastian", "thoughtful", "Enough. Your favourite word. I'm beginning to understand it.")),
        O("\"You could let someone help you.\"", "warm", R("sebastian", "neutral", "Help. In my kitchen. Imagine.")),
    ]),
]

SMALLTALK: dict[str, list[tuple[str, str]]] = {
    "clara": [("happy", "I traded a bunch of tulips for a pear today. Best trade of my life. It was a very good pear."),
              ("thoughtful", "Do you think flowers know they're beautiful? I hope not. I hope they just get on with it."),
              ("laugh", "A child asked me if I was a witch because of the paint. I said yes. I'm a very colourful witch.")],
    "sarah": [("thoughtful", "Today's fact: the oldest recipe in the archive is for barley stew. Year two. It says 'ask who's hungry first.'"),
              ("neutral", "I reshelved two hundred books today. I spoke to nobody. It was blissful. Now I'm speaking to you. Also blissful."),
              ("happy", "I found a pressed flower in a tax ledger from year thirty. Someone was in love during an audit. Romance survives anything.")],
    "victoria": [("neutral", "Grain prices are up four percent. Nobody cares but me. Pretend to care. ... Thank you. That was very convincing."),
                 ("happy", "I beat a Dunmere factor at cards and won a barge. A whole barge. I don't need a barge."),
                 ("thoughtful", "I watched the sunset today. All of it. Start to finish. Don't tell anyone.")],
    "barnaby": [("happy", "River's high. Means a good harvest. Or a bad one. Depends who you ask. I ask the river."),
                ("neutral", "My knees say rain tomorrow. My knees have been wrong eleven times this year. But they're very confident.")],
    "garrick": [("neutral", "Busy night. Three proposals, two fights, one man who thought he was a goose. Usual Wednesday."),
                ("thoughtful", "Clock's four minutes fast. Don't fix it. Gives everyone four more minutes to change their mind.")],
    "lily": [("happy", "I found a button! It's brass! I'm going to be rich."), ("neutral", "Is it true the pot's older than the town? Toby said. Toby says lots of things.")],
    "martha": [("neutral", "Three of my pupils want to be cooks now. I blame you entirely. Thank you."), ("thoughtful", "Your grammar is improving, dear. I notice these things.")],
    "toby": [("happy", "Hot tip: the baker's daughter is courting the blacksmith's son. Or he's courting her. Somebody's courting somebody."),
             ("neutral", "Delivered forty-one letters today. Read none of them. Well. Read one. It was boring.")],
    "sebastian": [("neutral", "Your price is too low. It insults us both."), ("thoughtful", "I tasted your soup again. I'm still angry about it.")],
}

SMALL_REPLIES = [
    ("warm", "\"Tell me more.\""),
    ("witty", "Make a joke of it."),
    ("honest", "\"I've been thinking the same thing.\""),
]


def pick_topic(game: "Game", cid: str) -> list[dict]:
    s = game.s
    b = people.bond(s, cid)
    si = stage_index(b.stage)
    pool = []
    for t in TOPICS.get(cid, []):
        if t["id"] in b.topics_seen:
            continue
        if stage_index(t["stage"]) > si:
            continue
        if t["cond"] and not game.check(t["cond"]):
            continue
        pool.append(t)
    if pool:
        deepest = max(stage_index(t["stage"]) for t in pool)
        candidates = [t for t in pool if stage_index(t["stage"]) >= deepest - 1]
        t = game.rng.choice(candidates)
        b.topics_seen.append(t["id"])
        return list(t["nodes"])
    from . import smalltalk
    expr, text = smalltalk.line(game, cid)
    opts = [O(smalltalk.prompt(game, tone), tone, R(cid, "happy", smalltalk.reply(game, tone))) for tone in ("warm", "witty", "honest")]
    return [S(cid, expr, text), C(*opts)]


def _small_reply(game: "Game", cid: str, tone: str) -> str:
    pool = {
        "warm": ["You always ask. Most people don't.", "That's kind. Really.", "Stay a bit, then."],
        "witty": ["Ha! You're terrible.", "Oh, that's dreadful. Again.", "Don't make me laugh, I'll spill."],
        "honest": ["Really? Me too.", "I thought it was just me.", "Good. Then we agree."],
    }
    return game.rng.choice(pool[tone])


def build_talk(game: "Game", cid: str) -> dict:
    s = game.s
    b = people.bond(s, cid)
    if b.stage == "Ex":
        return scene(f"talk_{cid}", location=game.location, focus=cid, kind="talk", nodes=[
            S(cid, "sad", game.rng.choice(["Please don't.", "I can't do this right now.", "Not here. Not yet. Maybe not ever."])),
            N("They turn away."),
        ])
    heart = hearts.next_heart(game, cid)
    if heart:
        heart["nodes"] = [greeting(game, cid)] + heart["nodes"] if heart.get("kind") != "heart" else heart["nodes"]
        return heart
    nodes = [greeting(game, cid)] + pick_topic(game, cid)
    return scene(f"talk_{cid}", location=game.location, focus=cid, kind="talk", nodes=nodes)


# ====================================================================== drinks & gifts
def drink_scene(game: "Game", cid: str, summary: list[str]) -> dict:
    lines = {
        "clara": "Plum wine for Clara. She holds it up to the lamp to see the colour before she drinks.",
        "sarah": "A small dark stout for Sarah. She drinks exactly half, then nurses the rest for an hour.",
        "victoria": "Brandy for Victoria. She looks surprised you remembered, and annoyed that she's surprised.",
        "barnaby": "A cider for Barnaby. He toasts Rosie, then you, then the cider.",
        "garrick": "You buy Garrick a drink in his own tavern. He's so touched he gives it to you free.",
        "martha": "A small sherry for Miss Pell. She sips it like it might mark her homework.",
        "toby": "An ale for Toby. He drinks it in one go and immediately regrets it.",
        "sebastian": "You order Sebastian the best wine Garrick has. He grimaces at the label and drinks it anyway.",
    }
    return scene(f"drink_{cid}", location="tavern", focus=cid, kind="ambient", music="bar", nodes=[
        N(lines.get(cid, "You share a drink and an easy silence.")),
        S(cid, "happy", game.rng.choice(["To long evenings.", "To you, for once.", "Cheers. You didn't have to.", "Mm. Thank you."])),
    ])


GIFT_LINES = {
    "love": {
        "clara": "Oh — oh, look at this. You KNEW. How did you know? I'm going to cry on it. Is that allowed?",
        "sarah": "This is... exactly right. Exactly. I'm going to catalogue the day you gave me this.",
        "victoria": "You bought me something I actually want. Nobody does that. Everyone buys me pens.",
        "default": "This is perfect. You remembered. I can't believe you remembered.",
    },
    "like": {
        "clara": "For me? That's lovely. That's really lovely.",
        "sarah": "Thank you. That's thoughtful. Very thoughtful.",
        "victoria": "Good taste. I approve. Thank you.",
        "default": "Well now. Thank you kindly.",
    },
    "neutral": {"default": "Oh — thank you. That's... nice. Thank you."},
    "dislike": {
        "clara": "Ah. A... ledger. For me. I'll... draw in it? Upside down?",
        "sarah": "Oh. Thank you. I'll find... a use. For it.",
        "victoria": "Flowers. Lovely. They'll die by Thursday and I'll feel guilty. Thank you.",
        "default": "Ah. Well. It's the thought that counts, isn't it.",
    },
}


def gift_scene(game: "Game", cid: str, gid: str, verdict: str, summary: list[str]) -> dict:
    g = config.gift(gid)
    lines = GIFT_LINES[verdict]
    text = lines.get(cid, lines["default"])
    expr = {"love": "happy", "like": "happy", "neutral": "neutral", "dislike": "thoughtful"}[verdict]
    if verdict == "love" and cid in ("clara", "sarah", "victoria"):
        expr = "shy"
    return scene(f"gift_{cid}", location=game.location, focus=cid, kind="ambient", nodes=[
        N(f"You hand over the {g['name'].lower()}."),
        S(cid, expr, text),
    ])
