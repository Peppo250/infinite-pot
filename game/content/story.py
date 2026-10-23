"""Story beats: the prologue, arrivals, home life, milestones, the rival.

Every function returns a scene dict (see core/scenes.py) or None.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from ..core import clock, config, people
from ..core.scenes import C, FX, IF, N, O, PICK, S, scene
from . import characters as chars

if TYPE_CHECKING:
    from ..core.game import Game, NightReport


def biz_backdrop(game: "Game") -> str:
    return "business"


# ============================================================== prologue
def prologue() -> dict:
    return scene("prologue", title="Oakhaven", location="business", kind="story", music="home", nodes=[
        N("Oakhaven. The valley wakes slowly, the way bread rises: first the smell, then the warmth, then all at once."),
        N("You arrived last night with a borrowed handcart, a striped umbrella, sixty dollars in a biscuit tin... and the pot."),
        N("It is black iron, older than anything you own, and it is never empty. Lift the lid and there is soup. "
          "Lift it again and there is more. It has done this every day since your grandmother died and left it to you."),
        N("Her note is folded in your apron pocket. You know it by heart.", effects={"flag": "read_note"}),
        S("note", "neutral", "\"It was born here, in Oakhaven, before I was. Take it home. Feed people. Don't count the bowls.\""),
        N("The first customer of your life is already standing at the cart, leaning on a stick, peering into the steam."),
        S("barnaby", "neutral", "Smells like... hm. Now that's not possible. Smells like barley and thyme and somebody's kitchen in winter."),
        S("barnaby", "happy", "Barnaby Crane. Used to run the mill, before the mill decided it'd rather run without me. What're you charging, young cook?"),
        C(
            O("\"Three dollars. First bowl of the day is lucky.\"", "witty",
              then=[S("barnaby", "laugh", "Lucky! Ha. I'll take lucky. Haven't had lucky since the old king's coronation.")],
              effects={"bond": {"barnaby": 4}}),
            O("\"For you? Nothing. You're my first customer ever.\"", "warm",
              then=[S("barnaby", "happy", "Now don't you start that. A cook who gives it away is a cook who's closed by Thursday."),
                    S("barnaby", "neutral", "...But I'll accept, since you've gone and offered. First bowls are sacred.")],
              effects={"bond": {"barnaby": 7}, "hearth": 2}),
            O("\"Three dollars. It's an old family recipe.\" (It is not a recipe.)", "honest",
              then=[S("barnaby", "thoughtful", "Family recipe. Mm. Those are the only kind worth eating.")],
              effects={"bond": {"barnaby": 5}}),
            prompt="Barnaby is fishing for coins in a coat with too many pockets.",
        ),
        N("He eats standing up, slurping loudly, eyes closed. When the bowl is empty he stands there a moment longer than he needs to."),
        S("barnaby", "sad", "My Rosie used to make a barley stew like that. Two winters gone now, she is."),
        S("barnaby", "happy", "Well! Can't stand here weeping into a pushcart. You'll want the Copper Kettle for company, Market Row for anything you can't cook, "
                              "and the Hall of Records if you ever want to be bored to death by a very clever woman."),
        S("barnaby", "neutral", "And mind the hours, young cook. This town eats from seven till late, but it don't mean you have to."),
        N("He shuffles off toward the river. The street fills with people going somewhere.", effects={"met": "barnaby"}),
        N("Every hour you spend at the pot is an hour you don't spend anywhere else. Set your hours, set your price, and see what Oakhaven makes of you."),
    ])


# ============================================================== arrivals
def arrival_scene(game: "Game", loc: str) -> Optional[dict]:
    s = game.s
    first = f"visited_{loc}_ever"
    s.flags[f"visited_{loc}"] = game.day
    if first in s.flags:
        return None
    s.flags[first] = game.day
    if loc == "tavern":
        return scene("arrive_tavern", title="The Copper Kettle", location="tavern", focus="garrick", kind="story", music="bar", nodes=[
            N("The Copper Kettle squats under the old clock tower like a cat under a stove. Inside: lamplight, woodsmoke, "
              "the low gold murmur of people with nowhere better to be."),
            S("garrick", "neutral", "New face. You're the pushcart. The whole of Lamp Street smells like my mother's kitchen and I've had complaints."),
            S("garrick", "happy", "Complaints that nobody can concentrate on their beer. Garrick. I own the place. Sit."),
            C(
                O("\"Sorry about your customers.\"", "witty", then=[S("garrick", "laugh", "Don't be. They drink more when they're hungry.")]),
                O("\"I could feed them. Cheap.\"", "ambitious", then=[
                    S("garrick", "thoughtful", "Could you now. Careful. That's how it starts. One more table, one more hour, and then you look up and it's ten years later.")]),
                O("\"It's good to sit somewhere warm.\"", "warm", then=[
                    S("garrick", "happy", "That's what it's for. Take the stool by the fire. Nobody's earned it more than someone who stood all day.")]),
            ),
            S("garrick", "neutral", "There's a notice board by the door, for when you can afford help. And a room upstairs, for when you can afford a bed."),
            FX(met="garrick"),
        ])
    if loc == "market":
        return scene("meet_clara", title="Market Row", location="market", focus="clara", kind="story", music="home", nodes=[
            N("Market Row is a ribbon of awnings: cheese, copper pans, honey, gossip. At the far end, a stall drowning in flowers."),
            N("A woman with paint up to her elbows is arguing with a bumblebee."),
            S("clara", "angry", "Those are for SELLING. You are not a customer. You have never once paid."),
            S("clara", "surprised", "Oh! Hello. Sorry. This one thinks he owns the marigolds. Are you... you're the cart! The one that smells like a grandmother's kitchen!"),
            S("clara", "happy", "Clara. Vale Blooms. I've been trying to paint that smell for a week. Do you know how hard it is to paint a smell?"),
            C(
                O("\"What colour is it?\"", "witty", then=[
                    S("clara", "thoughtful", "Ochre. Burnt ochre with a little... cobalt, around the edges. Like a window at dusk."),
                    S("clara", "laugh", "You're the first person who's ever asked me that instead of looking at me like I'd lost a shoe.")]),
                O("\"Come by. I'll feed you; you can paint it from the source.\"", "warm", then=[
                    S("clara", "happy", "Careful. I'll take you up on that and then I'll be there every day and you'll have to pretend you don't mind.")]),
                O("\"You're very... vivid.\"", "flirty", then=[
                    S("clara", "shy", "Vivid! That's — hm. That's a painter's compliment. You can't take it back now.")]),
            ),
            N("She presses a marigold into your hand, stem first, like a coin.", effects={"met": "clara",
                                                                                       "memory": {"cid": "clara", "text": "The day the pushcart cook asked what colour a smell is.", "feeling": "amused", "key": "met"}}),
        ])
    if loc == "archive":
        return scene("meet_sarah", title="Hall of Records", location="archive", focus="sarah", kind="story", music="home", nodes=[
            N("The Hall of Records smells of dust, lamp oil and patience. Shelves climb into the dark. Somewhere above you, a ladder creaks."),
            N("A ledger the size of a paving stone falls past your nose and lands at your feet with a sound like a dropped door."),
            S("sarah", "surprised", "Don't move. Don't — is the spine intact? Oh, thank the Founders. Sorry. Are you intact?"),
            S("sarah", "neutral", "Sarah Whitlock. I keep the records. You're the cook with the pot that, according to six separate witnesses, never empties."),
            S("sarah", "thoughtful", "I'd like to say, with respect, that what you're describing is impossible."),
            C(
                O("\"It is impossible. And it's also lunch.\"", "witty", then=[
                    S("sarah", "happy", "...That's annoyingly good. All right. I'll allow 'impossible' on a provisional basis.")]),
                O("\"I don't understand it either. It was my grandmother's.\"", "honest", then=[
                    S("sarah", "thoughtful", "Your grandmother. From where?"),
                    S("you", "neutral", "From here. She was born in Oakhaven."),
                    S("sarah", "surprised", "...Interesting. That's — hm. That's interesting. I'll need to check something.")],
                  effects={"flag": "told_sarah_grandmother"}),
                O("Say nothing; help her pick up the loose pages.", "reserved", then=[
                    S("sarah", "shy", "Oh. Thank you. Most people just stand there and tell me I should get a smaller ledger.")]),
            ),
            FX(met="sarah", memory={"cid": "sarah", "text": "A ledger fell on the cook's head. They didn't complain.", "feeling": "amused", "key": "met"}),
        ])
    if loc == "docks":
        return scene("meet_victoria", title="Willowrun Docks", location="docks", focus="victoria", kind="story", music="home", nodes=[
            N("The docks are all rope and shouting. Barges sit low in the water, heavy with grain and cider for the capital."),
            N("A woman in a crimson waistcoat is counting crates with a pencil, and the crates seem afraid of her."),
            S("victoria", "neutral", "If you're delivering, you're late. If you're selling, I'm not buying. If you're lost, the town is that way."),
            S("victoria", "thoughtful", "...You're the cart. The one with no supplier. I've checked. Nobody sells you anything. Not flour, not salt, not barley."),
            S("victoria", "neutral", "Victoria Ashford. Do you understand what you are? A kitchen with no cost of goods. You could own this valley."),
            C(
                O("\"Then maybe I will.\"", "ambitious", then=[
                    S("victoria", "happy", "Good answer. Wrong price, though. You're charging three dollars for infinity. Come back when you've got ambitions with numbers on them.")]),
                O("\"I don't want to own it. I want to feed it.\"", "warm", then=[
                    S("victoria", "thoughtful", "...Huh. Nobody's said that to me in a very long time. I don't know what to do with it. I'll think about it.")]),
                O("\"You checked on me?\"", "witty", then=[
                    S("victoria", "laugh", "I check on everyone. You're just the first one who turned out to be interesting.")]),
            ),
            FX(met="victoria", memory={"cid": "victoria", "text": "The cook with no supplier.", "feeling": "amused", "key": "met"}),
        ])
    if loc == "riverside":
        return scene("arrive_river", title="Willow Bridge", location="riverside", kind="ambient", music="romance", nodes=[
            N("Willow Bridge arches over the Willowrun where it slows and widens. The willows trail their fingers in the water like they're looking for something they dropped."),
            N("There's an old bench on the far bank. Somebody has carved two initials into it, and somebody else has kept them clean."),
        ])
    if loc == "hilltop":
        return scene("arrive_hill", title="Lantern Hill", location="hilltop", kind="ambient", music="romance", nodes=[
            N("Lantern Hill rises behind the town like a held breath. From the top you can see the whole valley: "
              "the river, the mill, the square, the little lights coming on one by one."),
            N("The old townsfolk say the Great Hearth's glow could be seen from here, once. Now there are only lamps. Somehow, that's almost better."),
        ])
    if loc == "bistro":
        return scene("arrive_bistro", title="Bistro Gourmet", location="bistro", focus="sebastian", kind="story", music="hotel", nodes=[
            N("Bistro Gourmet is all white linen and gilt mirrors. Even the candles look expensive. The waiters move like they are afraid of the floor."),
            S("sebastian", "neutral", "Ah. The magician. Come to see what real cooking looks like?"),
        ])
    return None


# ============================================================== home & quiet moments
def home_moment(game: "Game") -> dict:
    s = game.s
    housing = s.player.housing
    lines = {
        "cot": [
            "You eat the last bowl of the day sitting on an upturned crate, watching the street lamps come on. It's not nothing.",
            "You wash your one good shirt in a bucket and hang it from the umbrella. The night smells of rain and thyme.",
            "You count the stars between the awning stripes. You lose count. That feels like a victory.",
        ],
        "room": [
            "The room above the Copper Kettle is small and slanted and yours. The laughter downstairs comes up through the floorboards like warmth.",
            "You read by candlelight until the words blur. Somebody downstairs is singing badly. You don't mind.",
            "You open the window. Lamp Street hums below, all the voices of a town that has started to know your name.",
        ],
        "cottage": [
            "The cottage settles around you with little sighs and creaks. A fire, a chair, a cup of something. This is what it was for.",
            "You cook for no one but yourself, slowly, without the pot. It's terrible. You eat every bite.",
            "Rain on the cottage roof. The kettle ticking as it cools. You fall asleep in the chair and don't mind at all.",
        ],
    }
    pool = lines.get(housing, lines["cot"])
    if "couch" in s.player.furniture:
        pool = pool + ["You sink into the velvet couch and the day leaks out of you, one muscle at a time."]
    if "gramophone" in s.player.furniture:
        pool = pool + ["The gramophone crackles out a waltz from before you were born. You sway in the kitchen like nobody's watching. Nobody is. Perfect."]
    return scene("home_moment", location="home", kind="ambient", nodes=[N(game.rng.choice(pool))])


def spouse_evening(game: "Game", cid: str) -> dict:
    lines = {
        "clara": [
            ("happy", "I painted the kettle today. Not ON the kettle. Of the kettle. It's very moving. You'll cry."),
            ("thoughtful", "Do you ever think the pot knows when you're home? It hums differently. Softer."),
            ("laugh", "You've got flour in your eyebrow. No, don't — leave it. It's a good look. Very rustic."),
        ],
        "sarah": [
            ("thoughtful", "I've reorganised the spice shelf by date of acquisition. Before you say anything, yes, I'm aware."),
            ("happy", "Read me something. Anything. The back of a seed packet. I just like your voice at the end of a day."),
            ("shy", "I catalogued our first month together. In a notebook. Don't laugh. It's my highest form of affection."),
        ],
        "victoria": [
            ("neutral", "I left the office at six. On purpose. I sat on the bridge for an hour doing nothing. It was terrifying."),
            ("happy", "Tell me one good thing about today that has nothing to do with money. Go."),
            ("laugh", "I did the books for the cottage. We're spending eleven dollars a week on candles. I'm not even mad. I like the candles."),
        ],
    }
    expr, text = game.rng.choice(lines.get(cid, [("happy", "Come here. Sit.")]))
    return scene("spouse_evening", location="home", focus=cid, kind="ambient", music="romance", nodes=[
        N("Supper, the fire, the same couch. The day folds itself up and puts itself away."),
        S(cid, expr, text),
    ])


def stargaze_scene(game: "Game", at_home: bool) -> dict:
    s = game.s
    nodes = [N("You lie back. The sky is enormous and patient. Every star is somebody's sun, somewhere, doing the same work as yours.")]
    if not at_home and people.where_is(s, "sarah") == "hilltop":
        nodes.append(S("sarah", "happy", "That one — low, and a little orange? The founding texts call it the Hearthstar. It rises in the same place the chimney smoke used to."))
        nodes.append(FX(rel={"sarah": {"comfort": 3, "spark": 2}}))
    else:
        nodes.append(N(game.rng.choice([
            "A shooting star. You don't make a wish. You notice you don't need to.",
            "Somewhere below, a door opens and a burst of laughter spills into the street. Then the door closes, and the stars are louder.",
            "You think about your grandmother on this same hill, maybe, seventy years ago. Looking up. Looking forward.",
        ])))
    return scene("stargaze", location="home" if at_home else "hilltop", kind="ambient", music="romance", nodes=nodes)


def journal_scene(game: "Game") -> dict:
    s = game.s
    led = s.ledger
    if led.hours_worked >= 10:
        line = "You write: 'Worked till my hands shook. Made money. Can't remember a single face.' You look at it a long time."
    elif led.social_contacts >= 3:
        line = "You write three names and what each of them said that made you smile. The page feels heavier than the cash tin."
    elif led.hours_worked == 0:
        line = "You write: 'Did nothing. Felt everything.' Then you cross out 'nothing.'"
    else:
        line = game.rng.choice([
            "You write down the price of everything, then the worth of everything, in two columns. They don't add up the same.",
            "You draw the pot. Badly. It looks like a frog. You keep it.",
            "'Don't count the bowls,' you write, under your grandmother's note. Then you count today's bowls anyway. Old habits.",
        ])
    return scene("journal", location="home", kind="ambient", nodes=[N(line)])


def pot_scene(game: "Game") -> dict:
    h = game.s.player.hearth
    if h >= 75:
        line = "The pot glows like a hearth on a winter night. It hums a tune you almost remember. When you put your hand near it, it feels like being held."
    elif h >= 50:
        line = "The pot simmers steadily, amber light dancing in the steam. It sounds content. Mostly."
    elif h >= 30:
        line = "The pot's glow has gone pale, more ember than flame. The soup is good. It used to be better. You both know it."
    else:
        line = "The pot is cold to the touch at the rim. The steam rises thin and grey. You realise you can't remember the last time you laughed."
    nodes = [N("You sit on the floor beside the pot, back against the counter, and listen."), N(line)]
    if h < 30 and "pot_warning" not in game.s.flags:
        nodes.append(N("Your grandmother's note crinkles in your pocket. Feed people. Don't count the bowls.", effects={"flag": "pot_warning"}))
    return scene("pot", location="business", kind="ambient", nodes=nodes)


def buy_round_scene(game: "Game") -> dict:
    return scene("round", location="tavern", focus="garrick", kind="ambient", music="bar", nodes=[
        N("You knock twice on the bar. \"A round for the house.\" The cheer goes up like sparks from a log."),
        PICK(
            [S("garrick", "happy", "Generous. Dangerous, but generous. They'll remember your name now. Good or bad, that's how it starts.")],
            [N("Somebody starts a song about a miller's daughter. Barnaby knows all the words, including several that aren't in it.")],
            [N("A farmer you've never met raises his mug to you from across the room. \"To the pot!\" Twenty mugs answer.")],
        ),
    ])


def gossip_scene(game: "Game") -> dict:
    s = game.s
    pool: list[str] = []
    if s.rival.active and not s.rival.resolved:
        mv = s.rival.move or "plotting"
        pool.append(f"\"Sebastian's {mv.lower()} has the square talking. Some say it's working. Some say he cries in the cellar.\"")
        if s.rival.next_move_day - game.day <= 2:
            pool.append("\"Bistro's been ordering in bulk. Big week coming over there, mark me.\"")
    if s.rival.active is False and s.business.tier >= 2:
        pool.append("\"There's a chef in the capital asking questions about Oakhaven. Fancy coat. Fancier opinions.\"")
    for cid in ("clara", "sarah", "victoria"):
        b = people.bond(s, cid)
        if not b.met:
            continue
        mood = b.mood
        name = chars.get(cid).name
        if mood in ("Hurt", "Cold"):
            pool.append(f"\"{name}'s been quiet lately. Ask me, someone's let her down.\"")
        elif mood == "Glowing":
            pool.append(f"\"{name} was humming all afternoon. Humming! In public!\"")
    fest = clock.upcoming_festival(game.day, 6)
    if fest:
        pool.append(f"\"{fest['name']} in {fest['start'] - game.day} days. Whole valley comes in for it. Cooks make a year's money in a week — if they last.\"")
    if s.business.reputation >= 70:
        pool.append("\"They're saying your pot made a farmer weep at lunch. Weep! Over soup!\"")
    elif s.business.reputation < 30:
        pool.append("\"Folk say your place is all right. Just all right. Nobody walks across town for 'all right.'\"")
    if s.player.hearth < 30:
        pool.append("\"You look tired, cook. Not the good kind. The other kind.\"")
    if not s.business.staff and s.business.tier >= 2:
        pool.append("\"Notice board's got good people on it this week. You can't carry it all yourself forever.\"")
    pool.append(game.rng.choice([
        "\"Toby's trying to get into the Gazette again. Wrote a piece on the mill. It was mostly about ducks.\"",
        "\"Miss Pell failed the mayor's son in arithmetic. Twice. Bravest woman in the valley.\"",
        "\"River's high this year. Barnaby says that means a hard winter. Barnaby says everything means a hard winter.\"",
    ]))
    picks = game.rng.sample(pool, min(2, len(pool)))
    nodes = [N("You lean on the bar and let the room wash over you.")] + [S("garrick", "neutral", p) for p in picks]
    return scene("gossip", location="tavern", focus="garrick", kind="ambient", music="bar", nodes=nodes)


def records_scene(game: "Game") -> dict:
    s = game.s
    n = sum(1 for k in s.flags if k.startswith("lore_"))
    lore = [
        ("lore_1", "The Founding Roll, year one: 'Came a Traveller over the Dunmere Pass with a hearth of grey stone upon her back. Where she set it down, it burned, though nothing fed it.'"),
        ("lore_2", "A recipe, scratched in the margin of a tax ledger: 'Barley, thyme, onion, a bone if you have one. The Hearth does the rest. Ask who's hungry first.'"),
        ("lore_3", "Year forty: 'The Council resolves that the warmth of the Hearth be tallied, and each household pay its share by the bowl.' Below it, in a different hand: 'Shame on us.'"),
        ("lore_4", "Year forty-one, one line: 'The Hearth is cold.' Then thirty pages, carefully cut away with a very sharp knife."),
        ("lore_5", "A list of families who took shards of the cracked Hearth home 'for remembrance.' Halfway down: a name you know. Your grandmother's family name."),
    ]
    if n < len(lore):
        key, text = lore[n]
        nodes = [N("You turn the brittle pages slowly. The lamp hisses. Outside, the town goes about its evening."),
                 N(text, effects={"flag": key})]
        if key == "lore_5":
            nodes.append(N("Your grandmother's people carried a piece of the Great Hearth out of Oakhaven. And you have carried it home.",
                           effects={"hearth": 3, "flag": "knows_shard"}))
        if people.where_is(s, "sarah") == "archive":
            nodes.append(S("sarah", "thoughtful", "You're reading the Founding Roll. Willingly. I may need to sit down."))
            nodes.append(FX(rel={"sarah": {"respect": 3, "comfort": 2}}))
    else:
        nodes = [N("You've read everything they'll let you see. The cut pages nag at you like a missing tooth.")]
    return scene("records", location="archive", kind="ambient", nodes=nodes)


def ambient_scene(game: "Game", loc: str) -> dict:
    pools = {
        "docks": [
            "Barge lanterns drift downriver, yellow on black water, carrying cider and grain to people who will never know your name.",
            "A dockhand is singing a work song about a girl in Dunmere. Three others join in on the chorus without looking up.",
        ],
        "riverside": [
            "The willows whisper. A heron stands in the shallows, perfectly still, perfectly unbothered by any of it.",
            "You skim a stone. Four skips. Your grandmother could do seven. You resolve to practise.",
            "The water is loud with snowmelt and full of the sky.",
        ],
        "hilltop": [
            "From up here, your shop is a single warm window among hundreds. It's smaller than it feels. That's a comfort.",
            "The wind smells of cut hay and chimney smoke. The whole valley is cooking supper.",
        ],
    }
    return scene(f"ambient_{loc}", location=loc, kind="ambient", nodes=[N(game.rng.choice(pools[loc]))])


def bistro_dinner(game: "Game") -> dict:
    s = game.s
    rv = s.rival
    upcoming = "nothing you can read"
    if rv.active and not rv.resolved:
        days = rv.next_move_day - game.day
        upcoming = f"his next campaign in about {max(1, days)} days"
    return scene("bistro_dinner", location="bistro", focus="sebastian", kind="story", music="hotel", nodes=[
        N("Seven courses. A foam that tastes of a forest after rain. A sauce reduced so long it tastes like time itself."),
        N("It's extraordinary. You hate that it's extraordinary."),
        S("sebastian", "neutral", "Well? Go on. Tell me it's 'good.' Everyone tells me it's 'good.'"),
        C(
            O("\"It's brilliant. And it's lonely. Every plate is a performance for one.\"", "honest", then=[
                S("sebastian", "surprised", "..."), S("sebastian", "angry", "Get out of my restaurant.")],
              effects={"rival_respect": 8}),
            O("\"It's good.\"", "witty", then=[S("sebastian", "angry", "Peasant.")], effects={"rival_respect": 2}),
            O("\"How long did the sauce take?\"", "warm", then=[
                S("sebastian", "thoughtful", "Three days. Three days, and you pour yours from a pot that cost you nothing."),
                S("sebastian", "neutral", "...It cost you something. Everyone pays somewhere.")], effects={"rival_respect": 5}),
        ),
        N(f"From the kitchen chatter, you piece together {upcoming}."),
    ])


# ============================================================== dates & plans
DATE_PREFS = {
    "clara": {"riverside": 3, "hilltop": 2, "market": 2, "home": 2, "tavern": 1, "docks": 0, "archive": 0, "bistro": 0, "shop": 1},
    "sarah": {"hilltop": 3, "archive": 2, "home": 3, "riverside": 1, "tavern": 1, "market": 1, "docks": 0, "bistro": 1, "shop": 1},
    "victoria": {"tavern": 2, "riverside": 2, "hilltop": 2, "home": 2, "docks": 1, "market": 1, "archive": 0, "bistro": 0, "shop": 1},
}
DATE_COST = {"tavern": 18, "market": 12, "bistro": 40, "home": 8, "riverside": 0, "hilltop": 0, "docks": 6, "archive": 0, "shop": 0}


def plan_offers(game: "Game", cid: str) -> list[dict]:
    prefs = sorted(DATE_PREFS[cid].items(), key=lambda kv: -kv[1])
    places = [p for p, _ in prefs if p not in ("home", "shop", "bistro") or (p == "home" and game.s.player.housing == "cottage")][:3]
    offers = []
    days = [("Tomorrow", {"in_days": 1})]
    wd = clock.weekday(game.day)
    if wd != "Saturday":
        days.append(("Saturday", {"weekday": "Saturday"}))
    if wd != "Sunday":
        days.append(("Sunday", {"weekday": "Sunday"}))
    from ..core.game import LOCATIONS
    for i, place in enumerate(places):
        dlabel, dspec = days[i % len(days)]
        hour = 21.0 if place == "hilltop" else 19.0
        o = {"label": f"{dlabel}, {clock.fmt_hour(hour)} · {LOCATIONS[place]['name']}", "hour": hour, "location": place, "kind": "date"}
        o.update(dspec)
        offers.append(o)
    return offers


def date_scene(game: "Game", cid: str, loc: str, planned: bool) -> dict:
    from . import dates
    s = game.s
    b = people.bond(s, cid)
    pref = DATE_PREFS.get(cid, {}).get(loc, 1)
    if cid == "victoria" and loc == "riverside" and "victoria_h3" in s.flags:
        pref = 3
    mult = 0.6 + 0.3 * pref
    if planned:
        mult += 0.25
    furn_bonus = sum(config.furniture(f)["date"] for f in s.player.furniture) if loc == "home" else 0.0
    mult += furn_bonus
    base = {"comfort": round(2.5 * mult, 1), "spark": round(2.5 * mult, 1), "trust": round(1.5 * mult, 1)}
    if b.stage not in people.ROMANTIC_STAGES:
        base = {"comfort": round(2 * mult, 1), "trust": round(1.5 * mult, 1), "spark": round(1 * mult, 1)}
    cost = DATE_COST.get(loc, 0)
    fx = {"time": 200 if planned else 170, "energy": -10, "rel": {cid: base}, "hearth": 6,
          "memory": {"cid": cid, "text": f"An evening at {_place_name(loc)}.", "feeling": "tender" if pref >= 2 else "warm",
                     "weight": 1.0 + pref * 0.5, "key": f"date_{loc}"}}
    if cost:
        fx["cash"] = -cost
        fx["cash_note"] = "Date"
    s.stats.dates += 1
    from . import date_talk
    body = dates.body(game, cid, loc, pref, planned)
    intro = N("You're here. So are they. That's the whole trick, it turns out.") if planned else N("You find a corner of the evening to share.")
    # A real evening: the place, then two conversations that go somewhere, then a goodnight.
    middle = []
    bridges = ["Later, the talk wanders, the way it does when nobody's in a hurry.",
               "The light changes. Neither of you moves.",
               "Somewhere a bell rings the hour. You both ignore it.",
               "You order something else, mostly as an excuse to stay."]
    for i, conv in enumerate(date_talk.pick(game, cid, 2)):
        middle += [N(game.rng.choice(bridges))] + conv
    nodes = [intro] + body + middle + date_talk.goodnight(game, cid) + [FX(**fx)]
    return scene(f"date_{cid}_{loc}", title=f"An evening with {chars.get(cid).name}", location=loc, focus=cid, kind="date",
                 music="romance", nodes=nodes)


def _place_name(loc: str) -> str:
    from ..core.game import LOCATIONS
    return LOCATIONS.get(loc, {}).get("name", loc)


def proposal_scene(game: "Game", cid: str) -> dict:
    from . import hearts
    return hearts.proposal(game, cid)


def wedding_scene(game: "Game", cid: str) -> dict:
    from . import hearts
    return hearts.wedding(game, cid)


# ============================================================== scandal
def scandal_scene(game: "Game", cids: list[str], loc: str) -> dict:
    s = game.s
    cids = [c for c in dict.fromkeys(cids) if c in chars.CHARACTERS][:3]
    a = cids[0]
    other = cids[1] if len(cids) > 1 else a
    married = any(people.bond(s, c).stage == "Married" for c in cids)
    na, nb = chars.get(a).name, chars.get(other).name
    nodes = [
        N("It happens the way these things always happen: slowly, and then all at once."),
        S(a, "surprised", f"{nb}? What are you — why are you looking at {{them}} like that?"),
        S(other, "angry", f"I could ask you the same thing, {na}."),
        N("The room has gone very quiet. Somebody sets down a glass with enormous care."),
        S(a, "sad", "How long?"),
    ]
    if married:
        nodes += [
            S(other, "angry", "We're married. We are MARRIED. Do you understand what you've done? I'm calling Magistrate Hale in the morning."),
            N("The Oakhaven Family Court is not known for mercy. You'll lose the cottage. You'll pay. And the magistrate will bar you from courting anyone, maybe for good."),
        ]
    else:
        nodes += [S(other, "sad", "Don't. Don't say anything. There's nothing you can say that makes it smaller.")]
    nodes += [
        C(
            O("\"I'm sorry. I was a coward. I wanted everything.\"", "honest",
              then=[S(a, "sad", "Wanting everything is how you lose everything. I hope it was worth it.")]),
            O("\"It isn't what it looks like.\"", "reserved",
              then=[S(other, "angry", "It's exactly what it looks like. That's the worst part.")]),
            O("Say nothing. There's nothing to say.", "reserved",
              then=[N("They leave separately. Neither of them looks back.")]),
        ),
        FX(call=["scandal"] + cids),
        N("By morning, the whole of Oakhaven knows. Toby doesn't even have to print it."),
    ]
    return scene("scandal", title="Found Out", location=loc if loc != "home" else "tavern", kind="story", music="", nodes=nodes)


# ============================================================== milestones
def tier_up_scene(game: "Game", tier: int) -> dict:
    t = config.tier(tier)
    texts = {
        1: [N("The food cart is second-hand, slightly crooked and painted the green of a beetle's back. It has an awning. It has four stools. It has WHEELS."),
            S("barnaby", "happy", "Look at that! Proper wheels! Rosie'd have christened it with a bottle of cider. I've only got this cold tea, so: to wheels!")],
        2: [N("A covered stall on Market Row, under oilcloth and string lights. Your first lease. Your first landlord. Your first rent, due every single night."),
            S("you", "neutral", "Twenty dollars a night just for the privilege of standing here."),
            N("And yet: tables. Real ones. People sit down. People stay.")],
        3: [N("The Edge-of-Town Shop has a door that locks, a window that fogs, a sign with your name on it that you keep walking outside to look at."),
            N("It also has rent, utilities, permits, and a floor that needs sweeping every single night until the day you die. You stand in the middle of it and laugh out loud.")],
        4: [N("The Hearth & Cauldron. On the square, under the clock tower, across from the fountain. Forty-four seats. Your name in gold leaf."),
            N("It is the most beautiful thing you have ever owned. It costs a hundred and forty dollars a night just to keep the lights on."),
            S("garrick", "thoughtful", "Congratulations. Now comes the hard part: remembering why you wanted it.")],
    }
    nodes = texts.get(tier, [N(f"{t['name']}.")])
    nodes.append(N(t["blurb"]))
    return scene(f"tier_{tier}", title=t["name"], location="business", kind="story", music="hotel", nodes=nodes)


def cottage_scene(game: "Game") -> dict:
    s = game.s
    partner = people.main_partner(s)
    nodes = [
        N("Willow Cottage sits at the end of a lane where the town gives up and the meadows begin. Stone walls, a crooked chimney, "
          "a porch with a swing that complains when you sit in it."),
        N("You turn the key. The door sticks, then gives. Inside: dust, light, the smell of old wood and possibility."),
        N("It's empty. It's yours. You sit on the floor in the middle of it and the quiet sits down next to you."),
    ]
    if partner:
        nodes.append(S(partner, "happy", "So. This is where we live now? ...I'm asking because I'd like the answer to be yes."))
    return scene("cottage", title="Willow Cottage", location="home", kind="story", music="home", nodes=nodes)


def collapse_scene(game: "Game") -> dict:
    s = game.s
    recent = [d for d in s.player.collapses if game.day - d < 14]
    nodes = [
        N("The floor arrives faster than you expected."),
        N("When you open your eyes, it's dark, and someone has put a blanket over you, and the pot is ticking as it cools."),
    ]
    sp = people.main_partner(s)
    if sp:
        nodes.append(S(sp, "sad", "You scared me. Do you understand? You scared me. You don't get to do that."))
    else:
        nodes.append(S("barnaby", "sad", "Found you on the floor, young cook. Sent for the healer. She says you're running on nothing. Says it like it's a diagnosis."))
    if len(recent) >= 2:
        nodes.append(N("This is the second time in two weeks. A third, the healer says, and your body will make the decision for you."))
    nodes.append(N("You've lost the rest of the day. The ledger doesn't care. The people who found you do."))
    return scene("collapse", title="Running on Nothing", location="home", kind="story", nodes=nodes)


def reflection(game: "Game", rep: "NightReport") -> str:
    s = game.s
    led = rep.ledger
    worked = led.hours_worked
    social = led.social_contacts
    net = led.net
    rng = game.rng
    if "collapsed_today" in s.flags and s.flags["collapsed_today"] == game.day:
        return "Your body sent a message today. It used the floor to deliver it."
    if worked >= 12:
        return rng.choice(["Twelve hours. The coins are heavier than they used to be. So are your feet.",
                           "You can't remember the last face you looked at that wasn't asking for something."])
    if worked == 0 and social >= 2:
        return rng.choice(["You did nothing that a ledger could measure. It was the best day in weeks.",
                           "No coins today. Your pockets are empty and your chest is full."])
    if worked == 0:
        return "A day off, alone. Quiet in the good way, mostly."
    if social == 0 and worked >= 8:
        return rng.choice(["You talked all day and said nothing. Every word was a price.",
                           "Busy, profitable, and somehow nobody saw you."])
    if net > 0 and social >= 2:
        return rng.choice(["A good day: full bowls, full tables, and someone who asked how you were and waited for the answer.",
                           "Profit in the tin. Laughter in your ears. You fall asleep before you finish being grateful."])
    if net < 0:
        return rng.choice(["The tin is lighter than this morning. You tell yourself it's an investment. You almost believe it.",
                           "Red ink tonight. Tomorrow's another bowl."])
    return rng.choice(["The street lamps blur as your eyes close. Another day fed.",
                       "You fall asleep to the sound of the pot simmering. It's the sound of tomorrow."])


# ============================================================== gazette
def gazette(game: "Game") -> dict:
    from . import gazette as gz
    return gz.issue(game)


# ============================================================== dawn milestones
def dawn_beats(game: "Game") -> list[dict]:
    s = game.s
    out = []
    if game.day == 2 and "tut_day2" not in s.flags:
        s.flags["tut_day2"] = game.day
        out.append(scene("tut_day2", location="business", kind="story", nodes=[
            N("Morning. Your back has opinions about the cot. Your tin has fifty-odd dollars more in it than yesterday."),
            N("A food cart costs two hundred and twenty. It'd mean more stools, a higher price, more people. "
              "You could also just... walk into town tonight. Meet somebody. Both of these are investments."),
        ]))
    if s.player.hearth < 25 and "dawn_cold" not in s.flags:
        s.flags["dawn_cold"] = game.day
        out.append(scene("dawn_cold", location="business", kind="story", nodes=[
            N("You lift the pot's lid at dawn and the steam comes up thin and grey, like breath on a cold window."),
            N("The soup is fine. It's fine. Customers won't notice. Probably. You notice."),
            N("Somewhere in you, a small voice that sounds like your grandmother says: you're feeding everyone but yourself."),
        ]))
    if s.player.hearth >= 80 and "dawn_bright" not in s.flags:
        s.flags["dawn_bright"] = game.day
        out.append(scene("dawn_bright", location="business", kind="story", nodes=[
            N("The pot is glowing when you wake. Not reflecting the dawn — glowing, gold and soft, like a window with a fire behind it."),
            N("The soup tastes of every good evening you've had this month. People are going to cry into it today. Good."),
        ]))
    if s.player.cash < 0 and "quill_warn" not in s.flags:
        s.flags["quill_warn"] = game.day
        out.append(scene("quill_warn", location="business", focus="quill", kind="story", nodes=[
            N("A letter on Savings & Loan stationery, folded with mathematical precision."),
            S("quill", "neutral", "\"Your account stands below zero. The Savings & Loan extends credit to the sum of five hundred dollars below. "
                                  "Beyond that, I regret we will be obliged to take the pot.\" — A. Quill"),
            N("Take the pot. You read it three times."),
        ]))
    return out


def rival_arrival(game: "Game") -> dict:
    s = game.s
    nodes = [
        N("A carriage stops on the square at dawn. Then six wagons. Then a crew of carpenters who work like they're being paid by the hammer-strike."),
        N("By evening, the empty corner lot has a name in gilt letters: BISTRO GOURMET. Underneath, smaller: Chef Sebastian Moreau, Three Silver Spoons."),
        N("He comes to your counter just before close. Tall, immaculate, a coat that costs more than your first cart. He orders one bowl. He eats it slowly, not looking at you."),
        S("sebastian", "neutral", "It's good."),
        S("sebastian", "angry", "That's what's obscene about it. It's good and it cost you nothing. No knife-work. No burns. No three a.m. stocks. No failure."),
        S("sebastian", "neutral", "Cooking should cost you something. Otherwise what is it worth? I'm going to show this town the difference."),
        C(
            O("\"It costs me something. You just can't see it.\"", "honest", then=[
                S("sebastian", "thoughtful", "...Hm. We'll see what it costs you."), FX(rival_respect=5)]),
            O("\"Then show them. I'll be here.\"", "ambitious", then=[
                S("sebastian", "happy", "Oh, good. You're not a coward. This will be fun."), FX(rival_respect=3)]),
            O("\"Would you like another bowl?\"", "warm", then=[
                S("sebastian", "surprised", "..."), S("sebastian", "neutral", "No. Yes. No."), FX(rival_respect=4)]),
        ),
    ]
    if people.bond(s, "victoria").met:
        nodes.append(N("Across the square, Victoria Ashford has stopped dead in the street. She is staring at the gilt sign the way you'd stare at a ghost."))
        nodes.append(FX(flag="victoria_saw_sebastian"))
    nodes.append(N(f"The Founder's Cook-Off will settle it, the square is already saying. Twenty-four days. Every cook in Oakhaven, one dish each."))
    return scene("rival_arrival", title="Bistro Gourmet", location="business", focus="sebastian", kind="story", music="hotel", nodes=nodes)


def cookoff_scene(game: "Game") -> dict:
    from . import rival
    return rival.cookoff(game)


