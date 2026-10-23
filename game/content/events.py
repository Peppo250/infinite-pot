"""Random and conditional events.

Each event: id, when ('service' | 'morning' | 'dawn'), weight, cond,
once, cooldown (days), build(game) -> scene. Morning events fire after
you choose how to spend the day; dawn events fire before you plan.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable, Optional

from ..core import business as biz
from ..core import clock, config, people
from ..core.scenes import C, FX, IF, N, O, S, scene

if TYPE_CHECKING:
    from ..core.game import Game


def _ev(sid: str, title: str, nodes: list, focus: str = "", loc: str = "business", music: str = "") -> dict:
    return scene(sid, title=title, location=loc, focus=focus, kind="event", music=music, nodes=nodes)


# ====================================================================== service moments
def hungry_kids(g: "Game") -> dict:
    return _ev("hungry_kids", "Hungry Kids", [
        N("Four children from Saint Brigid's are standing at the edge of the queue. Not in it. Just near it. Watching the steam."),
        N("The smallest one is holding a single copper so tightly her knuckles are white. Behind them, Lily, pretending she's not with them."),
        C(O("Feed them all. On the house.", "warm",
            effects={"energy": -6, "rep": 3, "hearth": 4, "kids_fed": 1, "bond": {"lily": 6}, "flag": "fed_kids_once"},
            then=[N("They eat sitting on the kerb in a row, like birds on a wire. The smallest one gives you her copper anyway. You keep it.")]),
          O("Give them the burnt end of the pot. It's still good.", "honest",
            effects={"energy": -3, "rep": 1, "hearth": 2, "kids_fed": 1, "bond": {"lily": 3}},
            then=[N("They don't seem to mind. Lily looks at you a long moment, then nods.")]),
          O("You can't afford the time. Not today.", "reserved",
            effects={"hearth": -2, "bond": {"lily": -3}},
            then=[N("They drift away. Lily doesn't look back. The pot hisses, as if it disapproves.")])),
    ], focus="lily")


def barnaby_lunch(g: "Game") -> dict:
    return _ev("barnaby_lunch", "Barnaby", [
        S("barnaby", "happy", "Busy! Look at all these people. Some of 'em were mine, you know. Customers at the mill. Traitors, the lot."),
        S("barnaby", "neutral", "Got a minute for an old man, or should I eat and get out of your hair?"),
        C(O("Sit with him for ten minutes. The queue can wait.", "warm", effects={"bond": {"barnaby": 4}, "hearth": 2, "rep": -0.5},
            then=[S("barnaby", "happy", "There. Ten minutes. The world didn't end. Rosie always said it wouldn't.")]),
          O("\"I'll come find you after close.\"", "honest", effects={"bond": {"barnaby": 1}},
            then=[S("barnaby", "neutral", "After close. Mm. Everyone's always going to do things after close.")]),
          O("Wave from the pot and keep serving.", "reserved", effects={"rep": 0.5},
            then=[N("He eats alone at the end of the counter, slurping, and leaves a copper more than he owes.")])),
    ], focus="barnaby")


def partner_visit(g: "Game", cid: str) -> dict:
    lines = {
        "clara": ("Clara slips in through the side with a jar of sweet peas and plonks them on your counter.",
                  "Lunch break! Mine, not yours. You don't get breaks. I'm just here to look at you while you work. Is that strange?"),
        "sarah": ("Sarah appears at the end of the counter with a book and a very small packed lunch.",
                  "I've allotted forty minutes for lunch. I'm spending them here. You needn't talk. I'll just be... adjacent."),
        "victoria": ("Victoria arrives mid-rush, takes one look at the queue and rolls up her sleeves.",
                     "Your queue system is a crime. Move. I'm taking orders. Don't argue, I ran a restaurant once."),
    }
    intro, line = lines[cid]
    return _ev(f"visit_{cid}", "A Visitor", [
        N(intro), S(cid, "happy", line),
        C(O("Take a proper break. Sit with them.", "warm", effects={"rel": {cid: {"comfort": 4, "spark": 2}}, "energy": 4, "call": [["lose_day_hours", 0.25]]},
            then=[N("Fifteen minutes. A bowl each. The queue grumbles. You find you don't care very much.")]),
          O("Work side by side through the rush.", "ambitious", effects={"rel": {cid: {"respect": 3, "spark": 1}}, "energy": 2, "rep": 1},
            then=[N("It's the best rush you've ever had. Neither of you stops smiling.")]),
          O("\"I can't right now. Later?\"", "reserved", effects={"rel": {cid: {"comfort": -2}}},
            then=[S(cid, "sad", "Later. Right. Of course.")])),
    ], focus=cid)


def critic(g: "Game") -> dict:
    staff = biz.present_staff(g.s)
    best = max((m.skill for m in staff), default=0.0)
    return _ev("critic", "The Critic", [
        N("A man in a velvet waistcoat sits at the corner table, unfolds a napkin with surgical precision, and produces a fountain pen."),
        N("The room goes quiet. Somebody whispers it: Arthur Pendleton. The County Herald. The man who closed the Golden Goose with one adjective."),
        S("pendleton", "neutral", "I'll have whatever it is that everyone keeps writing to me about. And I warn you: I have a very delicate palate and a very sharp pen."),
        C(O("Serve him yourself. Put everything you have into one bowl.", "warm", req={"min_energy": 12},
            effects={"energy": -12},
            then=[IF({"min_hearth": 60}, [
                N("The pot glows as you ladle. Pendleton tastes it, closes his eyes, and puts the pen down."),
                S("pendleton", "surprised", "...This tastes like my mother's kitchen. My mother could not cook. Explain that."),
                FX(rep=12, cash=60, cash_note="Critic's tip", flag="critic_rave"),
                N("The Herald's review runs on Sunday: 'An inexplicable kindness in a bowl.'"),
            ], [
                N("Pendleton tastes. Considers. Writes three words. You can't read them from here."),
                S("pendleton", "neutral", "Competent. Warm. Somewhat... tired. Like the cook."),
                FX(rep=3),
                N("The review is fair. Faint praise, the town calls it. You read it four times."),
            ])]),
          O("Let your best cook handle it.", "ambitious", req={"staff_present": True},
            then=[IF({"best_staff_skill": 0.7}, [
                N("Your cook is flawless. Pendleton writes for a long time."),
                S("pendleton", "happy", "A well-run room. Rare, these days. Rare."),
                FX(rep=8, staff_morale=10),
            ], [
                N("Your cook spills the bread. Then the water. Pendleton's eyebrow climbs toward his hairline and stays there."),
                FX(rep=-8, staff_morale=-8),
            ])]),
          O("Treat him like any other customer.", "honest",
            then=[N("He gets the same bowl as everyone. He eats it like everyone. He leaves without a word."),
                  FX(rep=2)])),
    ], focus="pendleton")


def inspector(g: "Game") -> dict:
    return _ev("inspector", "Health Inspection", [
        N("A woman with a clipboard and the expression of someone who has seen every kind of kitchen sin."),
        S("note", "neutral", "\"Municipal sanitation. Show me your stores. Your meat safe. Your flour bins. Your ingredient ledger.\""),
        N("You have no stores. No meat safe. No flour. You have a pot."),
        C(O("Show her the pot. Let her taste.", "honest", req={"min_rep": 40},
            then=[N("She tastes. She looks in the pot. She looks under the pot. She writes 'zero spoilage risk' and underlines it twice."),
                  FX(rep=6)]),
          O("Pay the 'expedited filing fee.'", "reserved", req={"min_cash": 50},
            effects={"cash": -50, "cash_note": "Inspection fee"},
            then=[N("Stamp. Signature. Gone. You feel slightly grubby, and not from the kitchen.")]),
          O("Argue. You've done nothing wrong.", "ambitious",
            effects={"cash": -40, "cash_note": "Inspection fine", "rep": -6},
            then=[N("She fines you for 'inadequate storage records.' You don't HAVE storage. That, apparently, is the problem.")])),
    ])


def rush(g: "Game") -> dict:
    return _ev("rush", "Coach Party", [
        N("A coach pulls up outside: twenty travellers off the Dunmere road, starving, loud, waving money."),
        C(O("Push through. Serve every one of them.", "ambitious", req={"min_energy": 15},
            effects={"energy": -15, "cash": round(20 * g.s.business.price * 0.9, 2), "cash_note": "Coach party", "rep": 2},
            then=[N("Your arms ache, your feet ache, your face aches from smiling. The tin is heavy.")]),
          O("Serve who you can. Let the rest find somewhere else.", "honest",
            effects={"energy": -5, "cash": round(8 * g.s.business.price, 2), "cash_note": "Coach party"},
            then=[N("Half of them stay. The other half grumble off toward the Bistro. Fine.")]),
          O("Hang the 'full' sign.", "reserved", effects={"rep": -1},
            then=[N("The coach rattles on. The regulars look relieved.")])),
    ])


def rain_shelter(g: "Game") -> dict:
    return _ev("rain_shelter", "Shelter", [
        N("The rain comes down in sheets. Half a dozen people are pressed against your awning, soaked, not buying anything."),
        C(O("Wave them in. Hot bowls for anyone who's wet.", "warm", effects={"rep": 3, "hearth": 2, "energy": -4},
            then=[N("They steam gently by the pot like a row of kettles. Three of them come back the next day and pay double.")]),
          O("Let them shelter, but customers first.", "honest", effects={"rep": 1}),
          O("Ask them to move along. They're blocking trade.", "ambitious", effects={"rep": -2, "hearth": -1})),
    ])


def pot_sputter(g: "Game") -> dict:
    return _ev("pot_sputter", "The Pot Sputters", [
        N("Mid-service, the pot coughs. Actually coughs, a wet iron hiccup, and the soup in the ladle comes out thin and grey."),
        N("A customer frowns at their bowl. Then another. The steam smells of nothing at all."),
        N("You know what it is. You've known for days. You've been running on empty, and it's been running on you."),
        C(O("Close an hour early. Go and find someone to talk to.", "warm", effects={"call": [["set_close", g.hour + 1.0]], "hearth": 2},
            then=[N("You flip the sign an hour early. The pot sighs, as if relieved.")]),
          O("Push through. They'll eat it anyway.", "ambitious", effects={"rep": -4},
            then=[N("They do eat it. They don't come back.")])),
    ])


def golden_hour(g: "Game") -> dict:
    return _ev("golden_hour", "The Pot Sings", [
        N("The pot starts to hum. Low, then louder, a sound like a choir in another room. The light coming off it turns the whole place gold."),
        N("The room goes quiet. A farmer puts down his spoon and puts his face in his hands. A girl laughs out loud for no reason."),
        N("Afterwards, nobody can quite say what happened. They just know they're coming back."),
        FX(rep=4, hearth=2, flag="pot_sang"),
    ])


def thief(g: "Game") -> dict:
    return _ev("thief", "Quick Fingers", [
        N("A boy in a too-big coat grabs a fistful of coins from your tin and bolts."),
        C(O("Let him go. He needs it more.", "warm", effects={"cash": -12, "cash_note": "Stolen", "hearth": 1},
            then=[N("A week later there's a single copper on your counter every morning. Nobody sees who leaves it.")]),
          O("Chase him down.", "ambitious", req={"min_energy": 10}, effects={"energy": -10},
            then=[N("You catch him by the bridge. He's eleven and terrified. You give him a bowl and keep the coins. "
                    "He eats like he hasn't in days."), FX(hearth=1)]),
          O("Shout for the constable.", "reserved", effects={"cash": -12, "cash_note": "Stolen"},
            then=[N("The constable arrives twenty minutes later and takes a bowl for his trouble.")])),
    ])


def busker(g: "Game") -> dict:
    return _ev("busker", "The Fiddler", [
        N("A fiddler with a hat full of holes asks if she can play by your door. 'For a bowl, and whatever falls in the hat.'"),
        C(O("\"Play all afternoon. Bowls are on me.\"", "warm", effects={"rep": 2, "hearth": 2},
            then=[N("She plays reels and waltzes and one song so sad the whole queue goes quiet. Business has never been better.")]),
          O("\"One hour. Then move along.\"", "honest", effects={"rep": 1}),
          O("\"No music. It slows the queue.\"", "ambitious", effects={"hearth": -1})),
    ])


def staff_squabble(g: "Game") -> dict:
    a, b = g.s.business.staff[0].name, g.s.business.staff[1].name
    return _ev("staff_squabble", "Kitchen Squabble", [
        N(f"{a} and {b} are arguing over who gets the good ladle. It's getting loud. Customers are looking."),
        C(O("Pull them aside. Hear both out.", "warm", effects={"staff_morale": 6, "energy": -4},
            then=[N("It turns out it's not about the ladle. It's never about the ladle. Ten minutes later they're laughing.")]),
          O("Buy a second ladle. Problem solved.", "witty", effects={"cash": -6, "cash_note": "Second ladle", "staff_morale": 3}),
          O("\"Back to work, both of you.\"", "ambitious", effects={"staff_morale": -6, "rep": 0.5})),
    ])


def engagement_table(g: "Game") -> dict:
    return _ev("engagement_table", "Table Four", [
        N("At table four, a young man drops to one knee and nearly takes the tablecloth with him. She says yes. The whole room applauds."),
        C(O("Send over two desserts, on the house.", "warm", effects={"rep": 2, "hearth": 3},
            then=[N("They name their first daughter after the shop. Well — they say they will. People say things.")]),
          O("Applaud with everyone else.", "honest", effects={"hearth": 1})),
    ])


def martha_kids(g: "Game") -> dict:
    return _ev("school_lunch", "School Lunch", [
        N("Miss Pell's class arrives in a crocodile line, two by two, holding hands. Twenty-two children. Twenty-two bowls."),
        S("martha", "happy", "Say thank you, children."),
        N("Twenty-two thank-yous, at twenty-two different volumes."),
        FX(rep=1, hearth=1, energy=-3),
    ], focus="martha")


# ====================================================================== morning events
def scholars(g: "Game") -> dict:
    return _ev("scholars", "The Academy's Letter", [
        N("A letter on heavy cream paper from the Capital Academy of Natural Philosophy."),
        S("note", "neutral", "\"We have heard remarkable reports of an inexhaustible vessel. We propose a week of study, with instruments. "
                             "A grant of $400 is offered for your co-operation.\""),
        C(O("Accept. Science should know.", "ambitious", effects={"cash": 400, "cash_note": "Academy grant", "energy": -15, "rep": -4, "flag": "academy_studied"},
            then=[N("They arrive with brass instruments and leave with nothing they understand. The pot sulks for days. Customers find the men with the dials unnerving.")]),
          O("Decline politely. Some things aren't for measuring.", "warm", effects={"hearth": 2, "rel": {"sarah": {"respect": 2}}},
            then=[N("You write back: 'Thank you, but the pot is shy.' You mean it.")])),
    ])


def anniversary(g: "Game") -> dict:
    cid = people.main_partner(g.s)
    return _ev(f"anniversary_{cid}", "A Month Together", [
        N(f"It's been a month. You know because {people.chars.get(cid).name} has drawn a very small heart on today's date in your almanac."),
        C(O("Close early tonight. Dinner, just the two of you.", "warm",
            effects={"call": [["promise_relax", cid]], "rel": {cid: {"comfort": 5, "spark": 4}}, "hearth": 3},
            then=[N("You promise to close by five. You write it on your hand so you can't forget.")]),
          O("A gift and a long letter. You'll still work late.", "honest",
            effects={"cash": -30, "cash_note": "Anniversary gift", "rel": {cid: {"trust": 3, "comfort": 2}}}),
          O("Forget. It's a busy week.", "reserved",
            effects={"rel": {cid: {"comfort": -6, "trust": -3}}, "hurt": {cid: 15}},
            then=[N("You don't notice the heart in the almanac until three days later. By then it's been scribbled out.")])),
    ], focus=cid)


def partner_crisis(g: "Game") -> dict:
    cid = people.main_partner(g.s)
    crises = {
        "clara": "The roof of Clara's flower shed has fallen in overnight. Her whole stock is under the rain. She's trying to lift a beam on her own.",
        "sarah": "A pipe has burst in the Hall of Records basement. Water is creeping toward the year-one boxes. Sarah is carrying them upstairs one by one.",
        "victoria": "A barge has run aground at the docks and Victoria's whole quarter is riding on it. She hasn't slept. She's trying not to look like she needs help.",
    }
    return _ev(f"crisis_{cid}", "A Call for Help", [
        N(crises[cid]),
        C(O("Open late. Go and help with your own hands.", "warm",
            effects={"energy": -20, "rel": {cid: {"trust": 8, "comfort": 6}}, "hearth": 3, "call": [["lose_day_hours", 3.0]]},
            then=[N("Three hours of lifting and hauling and swearing. When it's done, they hold onto you like you're the only dry thing in the valley.")]),
          O("Pay for workmen to help. $80.", "honest", req={"min_cash": 80},
            effects={"cash": -80, "cash_note": "Workmen", "rel": {cid: {"trust": 3}}},
            then=[N("The workmen are efficient. It's fixed by noon. They thank you. It's not quite the same.")]),
          O("\"I can't today. The shop.\"", "ambitious",
            effects={"rel": {cid: {"trust": -6, "comfort": -5}}, "hurt": {cid: 20}},
            then=[N("They manage. They always manage. They just manage alone.")])),
    ], focus=cid)


def festival_stall(g: "Game") -> dict:
    f = clock.festival(g.day)
    return _ev("festival", f["name"] if f else "Festival", [
        N(f"{f['name'] if f else 'The festival'}! Bunting across every street, music from the square, people everywhere with empty stomachs and full purses."),
        N("Every cook in the valley is working dawn till midnight. You could too. Or you could, for once, be one of the people with a bowl in their hand."),
        C(O("Work the festival. This is where the money is.", "ambitious", effects={"rep": 2},
            then=[N("You set your hours long. The crowd will be enormous.")]),
          O("Work, but close at six and go dancing.", "warm", effects={"call": [["set_close", 18.0]], "hearth": 3},
            then=[N("You'll close at six. The festival will still be there.")])),
    ])


def smear(g: "Game") -> dict:
    return _ev("smear", "The Editorial", [
        N("The Herald runs a letter: 'MAGIC SOUP — IS IT SAFE?' Signed 'A Concerned Chef.' Everyone knows who."),
        C(O("Hire a pamphleteer to answer it. $90.", "ambitious", req={"min_cash": 90},
            effects={"cash": -90, "cash_note": "PR pamphlets", "rep": 3}),
          O("Free tastings in the square. Let them decide.", "warm", req={"min_energy": 20},
            effects={"energy": -20, "rep": 5, "hearth": 1},
            then=[N("You stand in the square for two hours with a ladle and a grin. The line goes round the fountain twice.")]),
          O("Ignore it. The food speaks for itself.", "reserved", effects={"rep": -6})),
    ], focus="sebastian")


def sabotage(g: "Game") -> dict:
    return _ev("sabotage", "The Auditors", [
        N("Two men from the Licensing Office arrive with a writ to close you 'pending review of your trading permit.' One of them has Bistro Gourmet mustard on his cuff."),
        C(O("Pay the 'review fee.' $150.", "reserved", req={"min_cash": 150}, effects={"cash": -150, "cash_note": "'Review fee'"}),
          O("Demand a public hearing. Let the town judge.", "honest", req={"min_rep": 62},
            effects={"rep": 6, "rival_respect": 4},
            then=[N("The hearing lasts nine minutes. Half the town comes to watch. The writ is torn up to applause.")]),
          O("Refuse and stay open.", "ambitious", effects={"cash": -100, "cash_note": "Fine", "rep": -6})),
    ], focus="sebastian")


def rival_poach(g: "Game") -> dict:
    if not g.s.business.staff:
        return _ev("rival_poach", "A Letter", [N("Sebastian sent a letter offering to hire you. As a dishwasher. You frame it.")])
    best = max(g.s.business.staff, key=lambda m: m.skill)
    return _ev("rival_poach", "Poached", [
        N(f"{best.name} won't meet your eye this morning. Sebastian has offered them a quarter more than you pay. They want to know what you'll do."),
        C(O("Match it. They're worth it.", "ambitious", effects={"call": [["rival_poach", "match"]]}),
          O("Appeal to what you've built together.", "warm", req={"min_energy": 15}, effects={"energy": -15, "call": [["rival_poach", "loyalty"]]}),
          O("Wish them well. Let them go.", "honest", effects={"call": [["rival_poach", "release"]], "hearth": -1})),
    ])


def tired_dawn(g: "Game") -> dict:
    return _ev("tired_dawn", "Heavy Morning", [
        N("You wake up already tired. Your hands ache before you've lifted anything. The cot, or the bed, or the floor, feels like it's holding onto you."),
        N("Maybe a short day. Maybe a day off. The pot will still be here. The question is whether you will."),
    ], loc="home")


def lily_delivery(g: "Game") -> dict:
    return _ev("lily_note", "A Note in the Door", [
        N("Someone has wedged a note in your shutter. Large, careful letters: 'THANK YOU FOR THE SOUP. FROM ALL OF US. (MOSTLY LILY.)'"),
        N("There are eleven names. Three are spelled wrong. You pin it above the pot."),
        FX(hearth=3, bond={"lily": 3}),
    ], focus="lily")


def toby_post(g: "Game") -> dict:
    return _ev("toby_post", "The Post", [
        S("toby", "happy", "Post! Two letters, a bill, and a rumour. The rumour's free."),
        S("toby", "neutral", g.rng.choice([
            "Word is the Copper Kettle's ale is watered. Word is wrong. I checked. Thoroughly.",
            "Someone's been leaving flowers on Rosie Crane's grave every week. Nobody knows who. I know who. It's Barnaby. Obviously.",
            "Mayor's hiring a new cook for the Midsummer banquet. Just saying. Just saying!",
        ])),
        FX(bond={"toby": 2}),
    ], focus="toby")


# ====================================================================== registry
EventDef = dict

EVENTS: list[EventDef] = [
    {"id": "hungry_kids", "when": "service", "weight": 10, "cond": {"tier_max": 2}, "cooldown": 6, "build": hungry_kids},
    {"id": "barnaby_lunch", "when": "service", "weight": 8, "cond": {"min_hour": 11.5, "max_hour": 14.5}, "cooldown": 4, "build": barnaby_lunch},
    {"id": "critic", "when": "service", "weight": 5, "cond": {"tier_min": 3, "min_day": 20}, "once": True, "build": critic},
    {"id": "inspector", "when": "service", "weight": 4, "cond": {"tier_min": 2}, "cooldown": 30, "build": inspector},
    {"id": "rush", "when": "service", "weight": 5, "cond": {"tier_min": 1, "min_hour": 11}, "cooldown": 6, "build": rush},
    {"id": "rain_shelter", "when": "service", "weight": 8, "cond": {"weather": ["Rain", "Storm"]}, "cooldown": 5, "build": rain_shelter},
    {"id": "pot_sputter", "when": "service", "weight": 14, "cond": {"max_hearth": 28}, "cooldown": 6, "build": pot_sputter},
    {"id": "golden_hour", "when": "service", "weight": 8, "cond": {"min_hearth": 78}, "cooldown": 8, "build": golden_hour},
    {"id": "thief", "when": "service", "weight": 3, "cond": {"tier_min": 1}, "cooldown": 20, "build": thief},
    {"id": "busker", "when": "service", "weight": 4, "cond": {"not_weather": ["Rain", "Storm", "Snow"]}, "cooldown": 10, "build": busker},
    {"id": "staff_squabble", "when": "service", "weight": 4, "cond": {"min_staff": 2}, "cooldown": 12, "build": staff_squabble},
    {"id": "engagement_table", "when": "service", "weight": 3, "cond": {"tier_min": 3, "min_hour": 18}, "cooldown": 20, "build": engagement_table},
    {"id": "school_lunch", "when": "service", "weight": 6, "cond": {"any_flag": ["school_free", "school_contract"], "min_hour": 11.5, "max_hour": 13.5,
                                                                     "weekday": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]},
     "cooldown": 5, "build": martha_kids},
    {"id": "visit_clara", "when": "service", "weight": 9, "cond": {"affection": ["clara", 30], "min_hour": 11.5, "max_hour": 15, "not_stage": ["clara", "Ex"]},
     "cooldown": 5, "build": lambda g: partner_visit(g, "clara")},
    {"id": "visit_sarah", "when": "service", "weight": 9, "cond": {"affection": ["sarah", 30], "min_hour": 12, "max_hour": 14, "not_stage": ["sarah", "Ex"]},
     "cooldown": 5, "build": lambda g: partner_visit(g, "sarah")},
    {"id": "visit_victoria", "when": "service", "weight": 9, "cond": {"affection": ["victoria", 30], "min_hour": 11.5, "max_hour": 19, "not_stage": ["victoria", "Ex"]},
     "cooldown": 5, "build": lambda g: partner_visit(g, "victoria")},
    {"id": "smear", "when": "service", "weight": 7, "cond": {"rival_active": True}, "cooldown": 9, "build": smear},
    {"id": "sabotage", "when": "morning", "weight": 6, "cond": {"rival_active": True}, "cooldown": 12, "build": sabotage},

    {"id": "scholars", "when": "morning", "weight": 4, "cond": {"tier_min": 2, "min_day": 12}, "once": True, "build": scholars},
    {"id": "anniversary", "when": "morning", "weight": 30, "cond": {"committed": True}, "cooldown": 30, "min_partner_days": 28, "build": anniversary},
    {"id": "partner_crisis", "when": "morning", "weight": 5, "cond": {"committed": True}, "cooldown": 18, "build": partner_crisis},
    {"id": "festival", "when": "morning", "weight": 100, "festival": True, "cooldown": 6, "build": festival_stall},
    {"id": "toby_post", "when": "morning", "weight": 5, "cond": {"min_day": 4}, "cooldown": 6, "build": toby_post},
    {"id": "lily_note", "when": "morning", "weight": 6, "cond": {"kids_fed_min": 2}, "once": True, "build": lily_delivery},
    {"id": "rival_poach", "when": "never", "weight": 0, "build": rival_poach},
    {"id": "tired_dawn", "when": "dawn", "weight": 30, "cond_fn": lambda g: g.s.player.energy < 45, "cooldown": 5, "build": tired_dawn},
]

_BY_ID = {e["id"]: e for e in EVENTS}


def roll(game: "Game", when: str) -> Optional[dict]:
    s = game.s
    chance = {"morning": config.section("events")["morning_event_chance"], "service": 1.0, "dawn": 0.5}.get(when, 0.0)
    if game.rng.random() >= chance:
        return None
    pool = []
    for e in EVENTS:
        if e["when"] != when:
            continue
        key = f"ev_{e['id']}"
        if e.get("once") and key in s.flags:
            continue
        if e.get("cooldown") and key in s.flags and game.day - s.flags[key] < e["cooldown"]:
            continue
        if e.get("festival") and not clock.festival(game.day):
            continue
        if e.get("cond") and not game.check(e["cond"]):
            continue
        if e.get("cond_fn") and not e["cond_fn"](game):
            continue
        if e.get("min_partner_days"):
            cid = people.main_partner(s)
            if not cid or people.bond(s, cid).partner_since < 0 or game.day - people.bond(s, cid).partner_since < e["min_partner_days"]:
                continue
        pool.append(e)
    if not pool:
        return None
    e = game.rng.choices(pool, weights=[x["weight"] for x in pool])[0]
    s.flags[f"ev_{e['id']}"] = game.day
    s.stats.events_seen.append(e["id"])
    return e["build"](game)


def build_by_id(game: "Game", sid: str) -> Optional[dict]:
    e = _BY_ID.get(sid)
    return e["build"](game) if e else None


def mishap(game: "Game") -> Optional[tuple[str, float]]:
    climate = config.section("climates")[game.s.world.climate]
    t = game.s.business.tier
    options = [
        ("A pipe burst under the counter overnight", (18, 40)),
        ("The awning tore in the wind", (12, 30)),
        ("A table leg gave out under a very large farmer", (10, 22)),
        ("You slipped on the wet floor; the healer's fee", (15, 30)),
        ("Mice in the bread bin. The ratcatcher's fee", (10, 20)),
    ]
    if t >= 3:
        options.append(("The stove flue cracked and needed a smith", (40, 80)))
    text, (lo, hi) = game.rng.choice(options)
    cost = round(game.rng.uniform(lo, hi) * climate["costs"] * (1 + 0.25 * t), 0)
    return text, cost
