"""The people of Oakhaven: who they are, where they are, what they love.

`LOOK` dictionaries drive the procedural sprite and portrait generator in
tools/assetgen, so appearance is defined exactly once.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

ALL_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
WEEKDAYS = ALL_DAYS[:5]
MON_SAT = ALL_DAYS[:6]


@dataclass
class Rule:
    days: tuple[str, ...]
    start: float
    end: float
    location: str
    weather_not: tuple[str, ...] = ()
    needs_flag: str = ""
    without_flag: str = ""


@dataclass
class Character:
    cid: str
    name: str
    full_name: str
    role: str
    age: int
    romanceable: bool
    accent: str
    voice: str
    tagline: str
    bio: list[str]
    loves: tuple[str, ...]
    likes: tuple[str, ...]
    dislikes: tuple[str, ...]
    tones: dict[str, dict[str, float]]
    perk: str = ""
    perk_desc: str = ""
    needs: str = ""
    housing_patience: float = 0.0
    schedule: list[Rule] = field(default_factory=list)
    look: dict[str, Any] = field(default_factory=dict)
    expressions: tuple[str, ...] = ("neutral", "happy", "sad", "surprised")
    arrives_flag: str = ""


# Tone vocabulary used by every dialogue choice in the game.
TONES = {
    "warm": "Warm",
    "witty": "Witty",
    "honest": "Honest",
    "ambitious": "Ambitious",
    "flirty": "Flirty",
    "reserved": "Reserved",
}

FULL_EXPRESSIONS = ("neutral", "happy", "laugh", "sad", "angry", "surprised", "shy", "thoughtful")

CHARACTERS: dict[str, Character] = {}


def _add(c: Character) -> None:
    CHARACTERS[c.cid] = c


_add(Character(
    cid="clara", name="Clara", full_name="Clara Vale", role="Florist & Painter", age=27,
    romanceable=True, accent="#e58fa6", voice="agathe",
    tagline="Paints the valley in colours it doesn't quite have.",
    bio=[
        "Runs Vale Blooms, the flower stall at the end of Market Row. Her hands are always stained with something: pollen, cobalt, rust-red ochre.",
        "Her mother, Isolde Vale, was a celebrated painter who left Oakhaven for the capital when Clara was nine and never came back. Clara kept the brushes.",
        "She is afraid that nothing she makes will outlast her. Flowers wilt. Paint fades. She wants to make one thing that stays.",
        "With you, she has started a mural she has not let anyone see. She says it is about the valley. It is about the two of you.",
    ],
    loves=("paints", "wildflowers"),
    likes=("poetry", "honey_cakes", "plum_wine", "hairpin"),
    dislikes=("ledger", "compass"),
    tones={
        "warm":      {"comfort": 5, "trust": 1},
        "witty":     {"spark": 4, "comfort": 2},
        "honest":    {"trust": 3, "comfort": 1},
        "ambitious": {"comfort": -2, "respect": 1},
        "flirty":    {"spark": 5},
        "reserved":  {"comfort": -1},
    },
    perk="florals",
    perk_desc="When Clara helps at the shop, fresh flowers lift ambience and the decor stops wearing down.",
    needs="Presence. She notices when you're there and when you're only half there.",
    housing_patience=1.0,
    schedule=[
        Rule(("Sunday",), 14, 20, "riverside", weather_not=("Rain", "Storm", "Snow")),
        Rule(("Tuesday", "Thursday", "Saturday"), 18, 23.5, "tavern"),
        Rule(MON_SAT, 8, 17.5, "market"),
        Rule(("Monday", "Wednesday", "Friday"), 17.5, 20, "market"),
    ],
    look={
        "skin": "#f2c9a8", "hair": "#c4563a", "hair_style": "long_wavy", "eyes": "#3f7a5a",
        "top": "#e8d6b0", "top2": "#9cbf7a", "bottom": "#6f8f4e", "accent": "#e58fa6",
        "outfit": "smock", "extra": ["flower_pin", "paint_smudge"], "height": 0, "build": "slim",
    },
    expressions=FULL_EXPRESSIONS,
))

_add(Character(
    cid="sarah", name="Sarah", full_name="Sarah Whitlock", role="Archivist, Hall of Records", age=31,
    romanceable=True, accent="#7fa7d9", voice="frank",
    tagline="Can date a manuscript by the smell of its ink.",
    bio=[
        "Keeper of the Hall of Records, where two hundred years of Oakhaven sit in boxes that only she can find.",
        "She has spent six years reconstructing the story of the Traveller who lit the Great Hearth. Most of the town thinks it's a fairy tale. She thinks it's a ledger with pages missing.",
        "Her father lost the family mill on a handshake that turned out to be a lie. She has not forgiven lies since, including the small, kind ones.",
        "She has found the missing pages. She hasn't told anyone what they say. She is waiting to see what you do with yours.",
    ],
    loves=("star_chart", "poetry"),
    likes=("chamomile", "ledger", "honey_cakes", "compass"),
    dislikes=("plum_wine", "hairpin"),
    tones={
        "warm":      {"comfort": 3, "trust": 1},
        "witty":     {"spark": 3, "respect": 2},
        "honest":    {"trust": 6, "respect": 1},
        "ambitious": {"respect": 2},
        "flirty":    {"spark": 2, "comfort": -1},
        "reserved":  {"comfort": 2},
    },
    perk="ledgers",
    perk_desc="When Sarah keeps your books, daily overhead drops 10% and loan interest is halved.",
    needs="Honesty and reliability. A promise to her is a contract, and she reads the fine print.",
    housing_patience=0.5,
    schedule=[
        Rule(("Tuesday", "Thursday", "Saturday"), 21, 24.5, "hilltop", weather_not=("Rain", "Storm", "Snow", "Cloudy", "Fog")),
        Rule(("Monday", "Wednesday", "Friday"), 19, 23.5, "tavern"),
        Rule(("Sunday",), 13, 18, "market"),
        Rule(MON_SAT, 9, 19.5, "archive"),
    ],
    look={
        "skin": "#e9c3a0", "hair": "#2d2430", "hair_style": "bun", "eyes": "#5a4a7a",
        "top": "#3e4f73", "top2": "#d9d2c0", "bottom": "#2f3a52", "accent": "#7fa7d9",
        "outfit": "coat", "extra": ["glasses", "quill"], "height": 1, "build": "slim",
    },
    expressions=FULL_EXPRESSIONS,
))

_add(Character(
    cid="victoria", name="Victoria", full_name="Victoria Ashford", role="Trade Factor, Ashford & Co.", age=29,
    romanceable=True, accent="#d9a64a", voice="agathe",
    tagline="Has never once arrived anywhere late, or without a plan.",
    bio=[
        "Runs the Oakhaven office of Ashford & Co., moving grain, cider and timber down the Willowrun to the capital.",
        "She came to the valley three years ago after a partnership in the capital ended badly. She does not say with whom. Garrick says to ask about the ring she doesn't wear.",
        "She was engaged, once, to Sebastian Moreau. He took her recipes, her investors and her name off the deed of the restaurant they built together.",
        "She has never taken a day off in her life. With you, she is learning what a Sunday is for.",
    ],
    loves=("compass", "plum_wine"),
    likes=("ledger", "hairpin", "honey_cakes"),
    dislikes=("wildflowers", "chamomile"),
    tones={
        "warm":      {"comfort": 2, "trust": 1},
        "witty":     {"spark": 4, "respect": 1},
        "honest":    {"trust": 4, "respect": 1},
        "ambitious": {"respect": 6, "spark": 1},
        "flirty":    {"spark": 4},
        "reserved":  {"respect": -2},
    },
    perk="contracts",
    perk_desc="When Victoria helps, her supplier contracts add 15% to every sale.",
    needs="Respect, and a future she can see. She expects a home if you mean it.",
    housing_patience=1.5,
    schedule=[
        Rule(("Wednesday", "Friday", "Sunday"), 19, 23.5, "tavern"),
        Rule(("Saturday",), 15, 21, "market"),
        Rule(("Tuesday", "Thursday"), 17, 21, "docks"),
        Rule(WEEKDAYS, 8, 18, "docks"),
    ],
    look={
        "skin": "#c98d64", "hair": "#e3c27a", "hair_style": "sleek_bob", "eyes": "#3a5f8a",
        "top": "#7a1f2b", "top2": "#e9e2d0", "bottom": "#2a2228", "accent": "#d9a64a",
        "outfit": "waistcoat", "extra": ["earrings", "pocketwatch"], "height": 1, "build": "slim",
    },
    expressions=FULL_EXPRESSIONS,
))

_add(Character(
    cid="barnaby", name="Barnaby", full_name="Old Barnaby Crane", role="Retired Miller", age=74,
    romanceable=False, accent="#b89a6a", voice="jacob",
    tagline="Your first customer. Slurps.",
    bio=[
        "Ran the Crane mill on the Willowrun for fifty years. Now he walks the town at the same pace the river does.",
        "His wife Rosie died two winters ago. He hasn't eaten a proper supper since. Until your cart, he hadn't wanted to.",
        "He swears your soup tastes like Rosie's barley stew. He swears it like a man who needs it to be true.",
    ],
    loves=("honey_cakes",), likes=("chamomile", "poetry"), dislikes=("plum_wine",),
    tones={"warm": {"friendship": 5}, "witty": {"friendship": 3}, "honest": {"friendship": 3},
           "ambitious": {"friendship": 1}, "flirty": {"friendship": 1}, "reserved": {"friendship": 1}},
    schedule=[
        Rule(("Sunday",), 8, 15, "riverside", weather_not=("Rain", "Storm", "Snow")),
        Rule(MON_SAT, 17, 21, "tavern"),
    ],
    look={"skin": "#e3b896", "hair": "#d8d4cc", "hair_style": "bald_sides", "eyes": "#5b6f80",
          "top": "#8a6a4a", "top2": "#c9b48a", "bottom": "#4c4438", "accent": "#b89a6a",
          "outfit": "cardigan", "extra": ["beard_white", "cap"], "height": -2, "build": "round"},
))

_add(Character(
    cid="garrick", name="Garrick", full_name="Garrick Thorne", role="Keeper of the Copper Kettle", age=52,
    romanceable=False, accent="#c27a3a", voice="frank",
    tagline="Has heard every story in Oakhaven twice. Believes about half.",
    bio=[
        "Owns the Copper Kettle, the tavern under the old clock tower. Rents out the room upstairs to whoever needs it most.",
        "Opened a restaurant in the capital at thirty. Closed it at thirty-four, along with his marriage. Pours drinks now, and listens.",
        "If you ask him for advice, he will give you the advice he wishes someone had given him.",
    ],
    loves=("plum_wine",), likes=("honey_cakes", "ledger"), dislikes=("wildflowers",),
    tones={"warm": {"friendship": 3}, "witty": {"friendship": 4}, "honest": {"friendship": 5},
           "ambitious": {"friendship": 1}, "flirty": {"friendship": 1}, "reserved": {"friendship": 2}},
    schedule=[Rule(ALL_DAYS, 11, 25, "tavern")],
    look={"skin": "#d9a27c", "hair": "#4a3426", "hair_style": "short_messy", "eyes": "#3d2b1f",
          "top": "#e8dcc4", "top2": "#5a3a24", "bottom": "#3a2e26", "accent": "#c27a3a",
          "outfit": "apron", "extra": ["beard_full"], "height": 2, "build": "broad"},
))

_add(Character(
    cid="lily", name="Lily", full_name="Lily Marsh", role="Errand-Runner", age=11,
    romanceable=False, accent="#9fd38a", voice="agathe",
    tagline="Counts her coppers twice and her friends once.",
    bio=[
        "Lives at the Saint Brigid's home for children by the mill. Runs errands on Market Row for a copper a trip.",
        "She watches you cook the way other children watch magicians. She is trying to work out the trick.",
        "If anyone ever offered her an apprenticeship, she would pretend to think about it for exactly one second.",
    ],
    loves=("honey_cakes",), likes=("star_chart", "wildflowers"), dislikes=("ledger",),
    tones={"warm": {"friendship": 5}, "witty": {"friendship": 5}, "honest": {"friendship": 3},
           "ambitious": {"friendship": 2}, "flirty": {"friendship": 0}, "reserved": {"friendship": 0}},
    schedule=[
        Rule(ALL_DAYS, 15, 19, "shop", needs_flag="lily_apprentice"),
        Rule(ALL_DAYS, 9, 18.5, "market", without_flag="lily_apprentice"),
    ],
    look={"skin": "#f0caa6", "hair": "#8a5a2b", "hair_style": "pigtails", "eyes": "#6a8a3a",
          "top": "#c9a24a", "top2": "#7a9a5a", "bottom": "#5a4a3a", "accent": "#9fd38a",
          "outfit": "pinafore", "extra": ["freckles"], "height": -9, "build": "child"},
))

_add(Character(
    cid="martha", name="Martha", full_name="Martha Pell", role="Schoolmistress", age=58,
    romanceable=False, accent="#a48ac8", voice="agathe",
    tagline="Grades essays with a red pen and a soft heart.",
    bio=[
        "Has taught two generations of Oakhaven to read. Half the town still calls her Miss Pell and sits up straighter when she passes.",
        "She brings a stack of essays everywhere and finishes none of them. She would rather listen.",
    ],
    loves=("poetry",), likes=("chamomile", "honey_cakes"), dislikes=("plum_wine",),
    tones={"warm": {"friendship": 4}, "witty": {"friendship": 3}, "honest": {"friendship": 4},
           "ambitious": {"friendship": 1}, "flirty": {"friendship": -1}, "reserved": {"friendship": 1}},
    schedule=[
        Rule(("Friday",), 18, 21.5, "tavern"),
        Rule(("Tuesday", "Thursday"), 16, 19, "market"),
    ],
    look={"skin": "#ecc6a6", "hair": "#9a9aa8", "hair_style": "bun_low", "eyes": "#4a4a6a",
          "top": "#6a4a7a", "top2": "#e0d6c6", "bottom": "#3a3046", "accent": "#a48ac8",
          "outfit": "shawl", "extra": ["glasses_round"], "height": -1, "build": "average"},
))

_add(Character(
    cid="toby", name="Toby", full_name="Toby Finch", role="Mail Carrier", age=22,
    romanceable=False, accent="#6cc0c8", voice="jacob",
    tagline="Delivers the post, the Gazette and every rumour in between.",
    bio=[
        "Knows every door in Oakhaven and what's said behind most of them.",
        "Wants to write for the Gazette. Currently writes the Gazette's weather column, which he considers a start.",
    ],
    loves=("honey_cakes",), likes=("ledger", "compass"), dislikes=("chamomile",),
    tones={"warm": {"friendship": 3}, "witty": {"friendship": 5}, "honest": {"friendship": 2},
           "ambitious": {"friendship": 3}, "flirty": {"friendship": 1}, "reserved": {"friendship": 0}},
    schedule=[Rule(("Thursday", "Saturday"), 18, 22.5, "tavern")],
    look={"skin": "#b9805a", "hair": "#1f1a18", "hair_style": "curly", "eyes": "#3a2a1a",
          "top": "#3f6f8a", "top2": "#c9b07a", "bottom": "#4a4a4a", "accent": "#6cc0c8",
          "outfit": "postbag", "extra": ["cap_post"], "height": 0, "build": "slim"},
))

_add(Character(
    cid="sebastian", name="Sebastian", full_name="Chef Sebastian Moreau", role="Owner, Bistro Gourmet", age=38,
    romanceable=False, accent="#c9c9e0", voice="frank",
    tagline="Believes cooking should cost you something.",
    bio=[
        "Trained under the great kitchens of the capital. Three silver spoons from the Guild. A restaurant in every city that matters, except this one.",
        "He calls your pot 'culinary heresy'. Food should be earned: chopped, reduced, burned, started again. If yours costs nothing, what is it worth?",
        "He eats dinner alone, every night, at the best table in his own restaurant.",
    ],
    loves=("plum_wine",), likes=("ledger",), dislikes=("wildflowers", "honey_cakes"),
    tones={"warm": {"friendship": 2}, "witty": {"friendship": 3}, "honest": {"friendship": 4},
           "ambitious": {"friendship": 2}, "flirty": {"friendship": -2}, "reserved": {"friendship": 1}},
    schedule=[
        Rule(("Sunday",), 20, 23, "tavern", needs_flag="rival_arrived"),
        Rule(ALL_DAYS, 10, 23.5, "bistro", needs_flag="rival_arrived"),
    ],
    look={"skin": "#e6c2a0", "hair": "#1c1c24", "hair_style": "slick", "eyes": "#2a2a3a",
          "top": "#f2f0ea", "top2": "#1c1c24", "bottom": "#1c1c24", "accent": "#c9c9e0",
          "outfit": "chef_coat", "extra": ["moustache", "toque"], "height": 2, "build": "slim"},
    expressions=("neutral", "happy", "angry", "surprised", "thoughtful", "sad"),
    arrives_flag="rival_arrived",
))

_add(Character(
    cid="quill", name="Mr. Quill", full_name="Ambrose Quill", role="Clerk, Oakhaven Savings & Loan", age=61,
    romanceable=False, accent="#8aa58a", voice="jacob",
    tagline="Lends money the way other men lend umbrellas: reluctantly, and expecting it back dry.",
    bio=["Has run the Savings & Loan's single counter for thirty years. Has never once smiled during business hours."],
    loves=("ledger",), likes=("compass",), dislikes=("wildflowers",),
    tones={"warm": {"friendship": 1}, "witty": {"friendship": 0}, "honest": {"friendship": 3},
           "ambitious": {"friendship": 2}, "flirty": {"friendship": -1}, "reserved": {"friendship": 2}},
    schedule=[],
    look={"skin": "#e0bc9c", "hair": "#7a7a7a", "hair_style": "side_part", "eyes": "#3a3a3a",
          "top": "#2e3b2e", "top2": "#d9d6c6", "bottom": "#2a2a2a", "accent": "#8aa58a",
          "outfit": "suit", "extra": ["spectacles_half", "sideburns"], "height": 0, "build": "slim"},
    expressions=("neutral", "happy", "thoughtful"),
))

_add(Character(
    cid="pendleton", name="Pendleton", full_name="Arthur Pendleton", role="Food Critic, County Herald", age=55,
    romanceable=False, accent="#b0a080", voice="frank",
    tagline="Has closed more restaurants than fire.",
    bio=["The most feared palate in the county. Writes with a fountain pen he calls 'the guillotine'."],
    loves=(), likes=("plum_wine",), dislikes=("honey_cakes",),
    tones={"warm": {"friendship": 1}, "witty": {"friendship": 3}, "honest": {"friendship": 2},
           "ambitious": {"friendship": 1}, "flirty": {"friendship": -2}, "reserved": {"friendship": 1}},
    schedule=[],
    look={"skin": "#e8c8aa", "hair": "#bfb8a8", "hair_style": "slick", "eyes": "#4a4a4a",
          "top": "#5a4a36", "top2": "#d8ccb0", "bottom": "#3a3026", "accent": "#b0a080",
          "outfit": "suit", "extra": ["monocle", "moustache"], "height": 1, "build": "round"},
    expressions=("neutral", "happy", "angry", "surprised"),
))

# The player character presets (selected on the title screen).
PLAYER_LOOKS: list[dict[str, Any]] = [
    {"skin": "#e8bf98", "hair": "#3b2a22", "hair_style": "short_messy", "eyes": "#4a3a2a",
     "top": "#d8cfb8", "top2": "#b4563a", "bottom": "#3d4a5a", "accent": "#f0a040",
     "outfit": "apron", "extra": ["bandana"], "height": 0, "build": "average"},
    {"skin": "#c78f68", "hair": "#1d1a1a", "hair_style": "ponytail", "eyes": "#3a2a1a",
     "top": "#e8dcc6", "top2": "#4a7a6a", "bottom": "#4a3a2e", "accent": "#f0a040",
     "outfit": "apron", "extra": ["bandana"], "height": 0, "build": "average"},
    {"skin": "#8a5a3c", "hair": "#141012", "hair_style": "curly", "eyes": "#2a1a10",
     "top": "#e2d4b8", "top2": "#7a4a8a", "bottom": "#2e3a46", "accent": "#f0a040",
     "outfit": "apron", "extra": ["bandana"], "height": 0, "build": "average"},
    {"skin": "#f1d0b4", "hair": "#c9a45a", "hair_style": "long_straight", "eyes": "#3a6a8a",
     "top": "#ece2cc", "top2": "#6a8a4a", "bottom": "#4a3e36", "accent": "#f0a040",
     "outfit": "apron", "extra": ["bandana"], "height": 0, "build": "average"},
]

PRONOUNS = {
    "they": {"subj": "they", "obj": "them", "pos": "their", "refl": "themself", "noun": "cook"},
    "she": {"subj": "she", "obj": "her", "pos": "her", "refl": "herself", "noun": "cook"},
    "he": {"subj": "he", "obj": "him", "pos": "his", "refl": "himself", "noun": "cook"},
}

# Anonymous townsfolk used as customers and crowd. Generated sprite variants.
TOWNSFOLK_COUNT = 16

ROMANCEABLE = tuple(c.cid for c in CHARACTERS.values() if c.romanceable)
FRIENDS = ("barnaby", "garrick", "lily", "martha", "toby", "sebastian")


def get(cid: str) -> Character:
    return CHARACTERS[cid]
