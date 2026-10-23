"""Heart events: the turning points of every relationship.

Each entry fires the next time you talk to someone once their affection
and conditions are met. Romance arcs run H1..H5, then proposal & wedding.
Friend arcs give the supporting cast their own beginnings and endings.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable, Optional

from ..core import people
from ..core.scenes import C, FX, IF, N, O, S, scene

if TYPE_CHECKING:
    from ..core.game import Game


def _h(sid: str, cid: str, title: str, nodes: list, loc: str = "", music: str = "romance") -> dict:
    return scene(sid, title=title, location=loc, focus=cid, kind="heart", music=music, nodes=nodes)


# ====================================================================== CLARA
def clara_1(g: "Game") -> dict:
    return _h("clara_h1", "clara", "The Marigold Trade", [
        S("clara", "happy", "I've decided something and you're not allowed to argue. I'm painting you a sign."),
        S("clara", "neutral", "Your cart's got nothing on it. People walk past it like it's a wheelbarrow that happens to smell incredible."),
        S("clara", "thoughtful", "In exchange, you let me sit by the pot one morning and watch. I want to see it. Not the trick. The steam. The light in it."),
        C(O("\"Deal. Mornings are best. The steam goes gold at seven.\"", "warm", then=[
              S("clara", "happy", "Gold at seven. You've noticed. You NOTICE things. Oh, this is going to be wonderful.")],
              effects={"rel": {"@": {"comfort": 4, "trust": 3}}, "flag": "clara_sign"}),
          O("\"Only if I get to watch you paint in return.\"", "flirty", then=[
              S("clara", "shy", "That's — fine. That's fair. You'll be bored. I hum. Badly.")],
              effects={"rel": {"@": {"spark": 5}}, "flag": "clara_sign"}),
          O("\"What would you charge, normally?\"", "ambitious", then=[
              S("clara", "neutral", "Oh. Um. Normally? Eight dollars. Or a bowl a day for a week. I'm a terrible businesswoman."),
              S("clara", "happy", "Let's say bowls. Bowls are better than dollars. You can't eat a dollar.")],
              effects={"rel": {"@": {"respect": 2}}, "flag": "clara_sign"})),
        N("Three days later, your cart has a sign: a steaming pot with a marigold tucked behind its handle, and your name in letters that look like they're dancing."),
        FX(rep=2, memory={"text": "Painted the sign for the pushcart. They watched me the whole time.", "feeling": "joy", "weight": 2.0, "key": "sign"}),
    ], loc="market")


def clara_2(g: "Game") -> dict:
    return _h("clara_h2", "clara", "Isolde's Brushes", [
        N("Clara is sitting on an upturned crate behind her stall with a long wooden box on her knees. She doesn't open it when you sit down."),
        S("clara", "sad", "These were my mother's. Isolde Vale. You might have heard of her — they hang her in the Capital Gallery now."),
        S("clara", "neutral", "She left when I was nine. Said the valley was too small to paint in. She took everything except these. I think she forgot them."),
        S("clara", "thoughtful", "Everything I make dies by Thursday. The flowers wilt. Paint on market signs fades in a summer. "
                                 "Sometimes I think she was right. Maybe you have to leave to make something that lasts."),
        C(O("\"You make Thursdays beautiful. That lasts in people.\"", "warm", then=[
              S("clara", "sad", "...Nobody's ever said it like that."),
              S("clara", "happy", "In people. Hm. I might paint that. I might paint you saying it.")],
              effects={"rel": {"@": {"comfort": 6, "trust": 4}}}),
          O("\"She was wrong. And she didn't forget the brushes.\"", "honest", then=[
              S("clara", "surprised", "...What?"),
              S("you", "neutral", "Nobody forgets the most important thing they own. She left them for you."),
              N("Clara opens the box. The brushes are worn soft at the tips. She cries without making a sound.")],
              effects={"rel": {"@": {"trust": 7, "comfort": 3}}}),
          O("\"Maybe she was right. Some things need a bigger canvas.\"", "ambitious", then=[
              S("clara", "sad", "Yes. Maybe."), N("She closes the box very gently.")],
              effects={"rel": {"@": {"comfort": -4, "respect": 2}}})),
        S("clara", "neutral", "Come to Willow Bridge on Sunday. I paint there in the afternoons. I want to show you something that isn't dying by Thursday."),
        C(O("\"I'll be there. Sunday.\"", "warm", effects={"appointment": {"weekday": "Sunday", "hour": 16.0, "location": "riverside", "kind": "date",
                                                                              "note": "Clara at Willow Bridge"}}),
          O("\"I can't promise. Sundays are busy.\"", "honest", then=[S("clara", "sad", "Right. Of course. The shop.")],
            effects={"rel": {"@": {"comfort": -2}}})),
        FX(memory={"text": "Showed them my mother's brushes.", "feeling": "tender", "weight": 2.5, "key": "brushes"}),
    ], loc="market")


def clara_3(g: "Game") -> dict:
    return _h("clara_h3", "clara", "Cobalt", [
        N("You find Clara alone at the back of the Copper Kettle, a letter crumpled in one fist, a glass of something blue in the other."),
        S("clara", "sad", "My mother sold a painting. The Willowrun at Dusk. Twelve thousand dollars. It's this river. It's OUR river."),
        S("clara", "angry", "She painted it from memory in a city two hundred miles away, and it's worth more than everything I've ever made put together."),
        S("clara", "thoughtful", "Would you leave? If it meant the thing you made would last? Would you leave all this?"),
        C(O("\"No. What lasts is who you fed and who you sat with. Not what you sold.\"", "warm", then=[
              S("clara", "sad", "...You really believe that."),
              S("you", "neutral", "I'm trying to. Most days."),
              S("clara", "shy", "Then try with me. I'll try too.")],
              effects={"rel": {"@": {"comfort": 7, "trust": 5}}, "flag": "clara_stay_answer"}),
          O("\"I don't know. Some days I'm scared I'd say yes.\"", "honest", then=[
              S("clara", "thoughtful", "Thank you for not lying. Everyone lies about that one."),
              S("clara", "shy", "I think I'd say yes too. Then I think about the river. And the cart. And... you.")],
              effects={"rel": {"@": {"trust": 8, "comfort": 3}}}),
          O("\"Maybe. Some things are worth leaving for.\"", "ambitious", then=[
              S("clara", "sad", "Yes. That's what she said too."),
              N("She finishes her drink and doesn't say much else.")],
              effects={"rel": {"@": {"comfort": -6, "trust": -2}}, "flag": "clara_cold_answer"})),
        IF({"not_flag": "clara_cold_answer"}, [
            N("She looks at you for a long moment, as if she's mixing a colour she's never mixed before."),
            S("clara", "shy", "Can I paint you? Properly. Not in the sketchbook. On canvas. With the good brushes."),
            S("clara", "thoughtful", "I'm asking something else too. I think you know what."),
            C(O("\"Yes. To both.\"", "flirty", then=[
                  N("She kisses you. It tastes of blue wine and turpentine and every Thursday that ever mattered."),
                  S("clara", "laugh", "Oh! Oh, I've got paint on your face. Good. Stay like that.")],
                  effects={"stage": {"@": "Dating"}, "rel": {"@": {"spark": 8}},
                           "memory": {"text": "The night of the blue wine. The first kiss.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
              O("\"I'd rather we stayed friends.\"", "reserved", then=[
                  S("clara", "sad", "...Oh. Of course. Of course. Friends. Friends is lovely. Friends is a beautiful colour."),
                  N("It isn't, and you both know it.")],
                  effects={"rel": {"@": {"spark": -6}}, "flag": "clara_friendzone"})),
        ], [S("clara", "neutral", "I should go. Thanks for the company.")]),
    ], loc="tavern")


def clara_4(g: "Game") -> dict:
    return _h("clara_h4", "clara", "The Empty Chair", [
        N("Clara's waiting for you on the steps of your shop when you finally lock up. The lamps are out. She's been there a while."),
        S("clara", "sad", "I'm not angry. I want to say that first. I'm not angry."),
        S("clara", "neutral", "I set two places at my table last night. And the night before. I keep painting a chair with nobody in it. "
                              "I think I'm painting it because I'm afraid that's what we'll be."),
        S("clara", "thoughtful", "I need to know there's room for me in your day. Not your evenings, after everything else is done. Your day."),
        C(O("\"Saturdays are yours. Help me at the shop, and then we close early, together.\"", "warm", then=[
              S("clara", "happy", "Saturdays! At the shop! I'll bring flowers for every table. I'll charm everyone. You'll be overrun."),
              S("clara", "shy", "So we're... this is a real thing. You and me. Partners."),
              N("She says the word like she's tasting it. Like it might have a colour.")],
              effects={"stage": {"@": "Partner"}, "rel": {"@": {"trust": 8, "comfort": 6}}, "hearth": 4,
                       "memory": {"text": "We became partners on the shop steps, in the dark.", "feeling": "joy", "weight": 4.0, "key": "partners"}}),
          O("\"I'll close by five tomorrow. I promise.\"", "honest", then=[
              S("clara", "thoughtful", "A promise. All right. I'll hold you to it. Gently. But I'll hold you."),
              S("clara", "shy", "And if you keep it... ask me again. The real question.")],
              effects={"call": ["promise_relax", "clara"], "rel": {"@": {"trust": 3}}}),
          O("\"The shop is what pays for everything, Clara.\"", "ambitious", then=[
              S("clara", "sad", "I know what it pays for. I'm asking what it costs."),
              N("She goes home. The empty chair stays with you all night.")],
              effects={"rel": {"@": {"comfort": -8, "trust": -4}}, "hurt": {"@": 20}})),
    ], loc="business")


def clara_5(g: "Game") -> dict:
    where = "your shop" if g.s.player.housing != "cottage" else "the cottage"
    return _h("clara_h5", "clara", "The Mural", [
        N(f"Clara has been secretive for a week. Paint on her collar. Paint in her hair. Today she leads you to {where} with her hands over your eyes."),
        S("clara", "shy", "Don't laugh. If you laugh I'll paint over it and move to the capital and become my mother."),
        N("The whole back wall is the valley. The river, the mill, Lantern Hill, the square. In the middle, small, at a table under a striped umbrella: "
          "two figures sharing one bowl."),
        S("clara", "thoughtful", "It's the first thing I've ever made that I didn't make to sell. It's not for anyone. It's for staying."),
        S("clara", "happy", "It'll fade, probably. In fifty years. I've decided that's fine. Fifty years is long enough to be happy in."),
        C(O("\"It's perfect. You're perfect. Fifty years is a promise.\"", "warm", effects={"rel": {"@": {"comfort": 6, "trust": 5, "spark": 3}}}),
          O("Say nothing. Hold her.", "reserved", effects={"rel": {"@": {"comfort": 7, "trust": 4}}}),
          O("\"People will pay to see this.\"", "ambitious", then=[S("clara", "laugh", "Don't you dare sell my wall.")],
            effects={"rel": {"@": {"spark": 2, "comfort": -1}}})),
        FX(flag="clara_mural", hearth=8, rep=3,
           memory={"text": "Showed them the mural. Two people, one bowl.", "feeling": "tender", "weight": 5.0, "key": "mural"}),
    ], loc="business")


# ====================================================================== SARAH
def sarah_1(g: "Game") -> dict:
    return _h("sarah_h1", "sarah", "The Ledger with Pages Missing", [
        S("sarah", "neutral", "I want to show you something. It's either the most important document in Oakhaven or a very old prank."),
        N("She lays the Founding Roll on the reading table. The ink is brown with age. She turns to year forty-one."),
        S("sarah", "thoughtful", "'The Hearth is cold.' And then thirty pages, removed. Not torn. Cut. With a blade, very carefully, by someone who knew exactly what they were cutting."),
        S("sarah", "neutral", "I've been looking for them for six years. And then you arrive with a pot that does what the Great Hearth did. It's... statistically suspicious."),
        C(O("\"Then let's find them together.\"", "warm", then=[
              S("sarah", "surprised", "Together. I don't — usually. Together. All right. Yes. Thursdays. I'll make a schedule.")],
              effects={"rel": {"@": {"comfort": 4, "trust": 3}}, "flag": "sarah_search"}),
          O("\"You're welcome to study the pot. Any time.\"", "honest", then=[
              S("sarah", "happy", "Really? You'd let me? Most people get very defensive about their miracles.")],
              effects={"rel": {"@": {"trust": 6}}, "flag": "sarah_search"}),
          O("\"Maybe some pages are cut for a reason.\"", "reserved", then=[
              S("sarah", "thoughtful", "...That's the most interesting thing anyone's said about it in six years. And the most annoying.")],
              effects={"rel": {"@": {"respect": 4}}})),
    ], loc="archive")


def sarah_2(g: "Game") -> dict:
    return _h("sarah_h2", "sarah", "Whitlock Mill", [
        N("Sarah is unusually quiet tonight. She keeps turning a brass button over in her fingers."),
        S("sarah", "sad", "This was my father's. From his good coat. He wore it to sign the papers for the mill. Whitlock Mill, upstream from Barnaby's."),
        S("sarah", "neutral", "A man from the capital shook his hand and promised to keep the mill running and the workers paid. He sold the stones for scrap within the month."),
        S("sarah", "thoughtful", "Dad never believed anyone again. I made a different decision: I would only believe what's written down. And I'd never lie. Not even small, kind ones."),
        S("sarah", "neutral", "So I'm going to ask you something, and I need you to answer it plainly. Is your pot magic?"),
        C(O("\"Yes. I don't know how. But yes.\"", "honest", then=[
              S("sarah", "happy", "...Thank you."),
              S("sarah", "shy", "Do you know how many people have looked me in the eye and said 'it's just a family recipe'? Eleven. I counted. You're the first who didn't.")],
              effects={"rel": {"@": {"trust": 10, "comfort": 3}}, "flag": "told_sarah_truth"}),
          O("\"It's a family recipe.\"", "witty", then=[
              S("sarah", "sad", "...Twelve."), N("She puts the button away.")],
              effects={"rel": {"@": {"trust": -8}}, "flag": "lied_to_sarah"}),
          O("\"Does it matter, if the soup is good?\"", "reserved", then=[
              S("sarah", "thoughtful", "It matters to me. But I'll accept that you're not ready to say. That's not a lie. It's a door you haven't opened.")],
              effects={"rel": {"@": {"trust": 2, "respect": 2}}})),
    ], loc="tavern")


def sarah_3(g: "Game") -> dict:
    return _h("sarah_h3", "sarah", "Starlight Index", [
        N("Lantern Hill, late. Sarah has brought two blankets, a lamp, and a notebook labelled INDEX: MISC."),
        S("sarah", "thoughtful", "I've been cataloguing things. About us. It's a professional habit. Please don't be alarmed."),
        S("sarah", "shy", "Item: you remember how I take my tea. Item: you laugh at my footnotes. Item: I've started walking past your shop on the way to places it is not on the way to."),
        S("sarah", "neutral", "I also drafted a list of reasons this is a bad idea. It's short. It's mostly about your hours."),
        S("sarah", "thoughtful", "I'm proposing — tentatively, provisionally, subject to review — that we see each other. Properly. Do you want that?"),
        C(O("\"Yes. Unconditionally. No review necessary.\"", "flirty", then=[
              S("sarah", "shy", "Unconditionally. That's not how — oh, never mind."),
              N("She kisses you like she's been rehearsing it, which she has, and then forgets all the rehearsal halfway through.")],
              effects={"stage": {"@": "Dating"}, "rel": {"@": {"spark": 8, "comfort": 3}},
                       "memory": {"text": "Proposed, provisionally. They said yes, unconditionally.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
          O("\"Add an item: I'll fix my hours.\"", "honest", then=[
              S("sarah", "happy", "Amended. Noted. Witnessed."),
              N("She writes it down. She actually writes it down. Then she kisses you, which she did not write down.")],
              effects={"stage": {"@": "Dating"}, "rel": {"@": {"trust": 6, "spark": 4}},
                       "memory": {"text": "They promised to fix their hours. I wrote it down.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
          O("\"I think we're better as friends.\"", "reserved", then=[
              S("sarah", "neutral", "Understood. Filed. Thank you for being clear."),
              N("She closes the notebook very carefully, the way you'd close a door on a room you're never going back into.")],
              effects={"rel": {"@": {"spark": -6}}, "flag": "sarah_friendzone"})),
    ], loc="hilltop")


def sarah_4(g: "Game") -> dict:
    return _h("sarah_h4", "sarah", "Terms and Conditions", [
        N("Sarah slides a folded paper across the table. At the top, in her neat hand: PROVISIONAL AGREEMENT."),
        S("sarah", "neutral", "Clause one: honesty, always, including about small things. Especially about small things."),
        S("sarah", "thoughtful", "Clause two: Wednesdays I help at the shop. I'll keep your books. You'll pay less. Don't argue, I've seen your books."),
        S("sarah", "shy", "Clause three is blank. I didn't know what to put. I think it's the part where we decide if this is permanent."),
        C(O("Write in clause three: \"Partners. All terms accepted.\"", "warm", then=[
              S("sarah", "happy", "Countersigned. Oh — I'm going to frame this. I'm going to frame it and hang it in the archive under 'Treaties.'")],
              effects={"stage": {"@": "Partner"}, "rel": {"@": {"trust": 8, "comfort": 6}}, "hearth": 4,
                       "memory": {"text": "Signed the agreement. Clause three: partners.", "feeling": "joy", "weight": 4.0, "key": "partners"}}),
          O("Write: \"Sundays are ours. I'll close early.\" and keep it.", "honest", then=[
              S("sarah", "thoughtful", "A Sunday clause. Witnessed. Enforceable. ...I'll be watching the clock."),
              S("sarah", "shy", "Partners, then. Provisionally permanent.")],
              effects={"stage": {"@": "Partner"}, "rel": {"@": {"trust": 10, "comfort": 4}}, "hearth": 4,
                       "promise": {"key": "short_day", "text": "Close by five tomorrow, for Sarah", "due_in": 1},
                       "memory": {"text": "Sunday clause. Partners.", "feeling": "joy", "weight": 4.0, "key": "partners"}}),
          O("\"I'm not ready to sign anything.\"", "reserved", then=[
              S("sarah", "sad", "No. Of course. That's — that's fair. It's a draft. Drafts can wait.")],
              effects={"rel": {"@": {"trust": -3, "comfort": -2}}, "hurt": {"@": 10}})),
    ], loc="archive")


def sarah_5(g: "Game") -> dict:
    return _h("sarah_h5", "sarah", "The Missing Pages", [
        N("Sarah turns up at your door at dawn, breathless, with a tin box under her arm and dust in her hair."),
        S("sarah", "surprised", "I found them. In the false bottom of a tax chest. Year forty-one. The thirty pages. I haven't slept."),
        S("sarah", "thoughtful", "The Great Hearth didn't burn on nothing. It burned on what was brought to the table. Shared suppers. Company. Kindness, if you want to be soppy about it."),
        S("sarah", "neutral", "In year forty the Council decided to tally it. Charge each household by the bowl. Within a year, people stopped eating together. They counted. And the Hearth went cold."),
        S("sarah", "sad", "The Traveller wrote one last line before she left. 'Enough is a place you can live. They kept looking for more and walked right past it.'"),
        S("sarah", "thoughtful", "Your pot isn't infinite, {name}. It's reciprocal. It burns on your life. When you're lonely and exhausted, it gets thinner. You've noticed. I know you have."),
        S("sarah", "neutral", "I could publish this. It would make my career. It would also make your pot the most famous object in the county. Scholars. Crowds. Questions."),
        C(O("\"Publish it. The town deserves its history.\"", "honest", then=[
              S("sarah", "happy", "...Thank you. I'll be careful with it. With you."),
              N("The paper runs in the Herald a week later. The Hall of Records has a queue outside for the first time in its history.")],
              effects={"rel": {"@": {"respect": 8, "trust": 4}}, "rep": 8, "flag": ["sarah_pages", "sarah_published"]}),
          O("\"Keep it. Some things should stay ours.\"", "warm", then=[
              S("sarah", "shy", "Ours. Yes. I'll put it somewhere only we know."),
              N("She files the thirty pages in a box labelled MISC: DOMESTIC, on the shelf above your bed.")],
              effects={"rel": {"@": {"trust": 8, "comfort": 6}}, "hearth": 6, "flag": ["sarah_pages", "sarah_kept"]})),
        FX(memory={"text": "Found the missing pages. Enough is a place you can live.", "feeling": "proud", "weight": 5.0, "key": "pages"}),
    ], loc="home")


# ====================================================================== VICTORIA
def victoria_1(g: "Game") -> dict:
    return _h("victoria_h1", "victoria", "Margins", [
        N("Victoria has your weekly numbers on a single sheet of paper. You did not give them to her."),
        S("victoria", "neutral", "Don't look at me like that. Toby sells everything for a honey cake. Your margins are obscene. Ninety-something percent. "
                                 "Your only real costs are rent and your own body."),
        S("victoria", "thoughtful", "You know what I'd do, with a pot like yours? Three locations by midsummer. A cart on every corner by winter. The capital by spring."),
        S("victoria", "neutral", "What would YOU do?"),
        C(O("\"Exactly that. Three locations, then the capital.\"", "ambitious", then=[
              S("victoria", "happy", "Finally. Someone who thinks in the right shape."), N("She makes a note. She underlines it twice.")],
              effects={"rel": {"@": {"respect": 6, "spark": 2}}, "hearth": -1}),
          O("\"Feed people until I know what enough looks like.\"", "warm", then=[
              S("victoria", "thoughtful", "'Enough.' Huh. I've never once used that word in a sentence about money."),
              S("victoria", "neutral", "...Tell me when you find it. I want to see what it looks like.")],
              effects={"rel": {"@": {"trust": 4, "comfort": 3}}, "flag": "victoria_enough"}),
          O("\"Probably a nap.\"", "witty", then=[S("victoria", "laugh", "A nap. A NAP. With a goldmine in a pot. You're unbelievable.")],
            effects={"rel": {"@": {"spark": 5}}})),
    ], loc="docks")


def victoria_2(g: "Game") -> dict:
    return _h("victoria_h2", "victoria", "The Ring She Doesn't Wear", [
        N("Victoria is on her third brandy, which is two more than you've ever seen her have."),
        S("victoria", "neutral", "Garrick says you've been asking about the ring. The one I don't wear."),
        S("victoria", "thoughtful", "His name is Sebastian Moreau. We built a restaurant together in the capital. My recipes, my investors, his face on the door."),
        S("victoria", "angry", "The week before the wedding, he moved the deed into his name alone. Signed it while I was arranging the flowers. "
                              "Kept the restaurant, the backers, my mother's recipe for duck. Gave me back the ring by courier."),
        S("victoria", "sad", "So I don't do partnerships anymore. I do contracts. Contracts have penalty clauses."),
        C(O("\"Not everyone is him.\"", "warm", then=[
              S("victoria", "thoughtful", "No. Statistically, almost nobody is him. That's what makes it so stupid that I keep checking.")],
              effects={"rel": {"@": {"trust": 6, "comfort": 3}}}),
          O("\"If he ever comes to Oakhaven, I'll be ready.\"", "ambitious", then=[
              S("victoria", "happy", "Oh, I'd pay to watch that. I'd sell tickets.")],
              effects={"rel": {"@": {"respect": 5, "spark": 2}}}),
          O("\"I'm sorry. That's a cruelty with a long tail.\"", "honest", then=[
              S("victoria", "sad", "A long tail. Yes. It keeps wagging when you least expect it.")],
              effects={"rel": {"@": {"trust": 7}}})),
        FX(memory={"text": "Told them about Sebastian. Didn't cry. Nearly.", "feeling": "tender", "weight": 3.0, "key": "ring"}, flag="knows_victoria_past"),
    ], loc="tavern")


def victoria_3(g: "Game") -> dict:
    return _h("victoria_h3", "victoria", "Sunday", [
        N("It's evening and the docks are empty except for Victoria, still at her desk under a single lamp, still writing."),
        S("victoria", "neutral", "Oh. It's you. Give me five minutes, I'm nearly — I'm just —"),
        N("Her hand is shaking. She puts the pen down and looks at it like it belongs to someone else."),
        S("victoria", "sad", "I don't know how to stop. Isn't that funny? I've never taken a day off. If I stop, I'll have to feel all of it. Every single thing I've been outrunning."),
        S("victoria", "thoughtful", "Teach me. What's a Sunday for? I genuinely don't know."),
        C(O("Take her hand and walk her to Willow Bridge. Right now.", "warm", then=[
              N("She protests the whole way. Then she sits on the bench by the water and doesn't say anything for an hour."),
              S("victoria", "shy", "...Oh. That's what it's for.")],
              effects={"rel": {"@": {"comfort": 7, "trust": 5}}, "time": 60}),
          O("\"Sundays are for whatever you'd do if nobody was keeping score.\"", "honest", then=[
              S("victoria", "thoughtful", "If nobody was keeping score. I've been keeping score since I was eight."),
              S("victoria", "shy", "I think I'd... spend it with you. Is that allowed? Is that a thing people do?")],
              effects={"rel": {"@": {"trust": 6, "comfort": 5}}}),
          O("\"Finish the ledger. I'll wait.\"", "ambitious", then=[
              S("victoria", "neutral", "...Thank you. Yes. Practical. Good."), N("She finishes it. It takes two hours. Something closes in her face.")],
              effects={"rel": {"@": {"respect": 3, "comfort": -3}}, "flag": "victoria_kept_working"})),
        IF({"not_flag": "victoria_kept_working"}, [
            S("victoria", "shy", "I don't do partnerships. I said that. I meant it. ...I'd like to try something that isn't a partnership. Something without a contract."),
            C(O("\"Then let's try it. No contract.\"", "flirty", then=[
                  N("She kisses you the way she does everything: decisively, and then, surprisingly, slowly.")],
                  effects={"stage": {"@": "Dating"}, "rel": {"@": {"spark": 8}}, "flag": "victoria_h3",
                           "memory": {"text": "Learned what a Sunday is for.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
              O("\"Let's stay friends. You need one.\"", "reserved", then=[
                  S("victoria", "neutral", "A friend. Yes. I could use one of those. I've no idea how they work."),
              ], effects={"rel": {"@": {"comfort": 3, "spark": -5}}, "flag": ["victoria_h3", "victoria_friendzone"]})),
        ], [FX(flag="victoria_h3")]),
    ], loc="docks")


def victoria_4(g: "Game") -> dict:
    return _h("victoria_h4", "victoria", "Due Diligence", [
        N("Victoria spreads a five-year plan across your table. It has colour-coding. It has appendices."),
        S("victoria", "happy", "Year one: the Hearth & Cauldron. Year two: a second site in Dunmere. Year three: the capital. Year five: we never have to worry about anything ever again."),
        S("victoria", "thoughtful", "I've made one for us, too. Look — page nine. 'Joint holdings.' I've never written that phrase about anyone."),
        N("She's watching your face very carefully. She's done due diligence on a thousand deals. She's doing it now."),
        S("victoria", "neutral", "Is this what you want? Or what you think I want? Be honest. I'll know."),
        C(O("\"I don't want five years of more. I want enough. With you.\"", "honest", then=[
              S("victoria", "surprised", "..."),
              S("victoria", "sad", "I've been building plans for other people's ambitions my whole life. Nobody's ever told me they didn't need one."),
              S("victoria", "shy", "Enough. With me. That's — page one. That's the only page.")],
              effects={"stage": {"@": "Partner"}, "rel": {"@": {"trust": 9, "comfort": 7}}, "hearth": 5, "flag": "victoria_enough_chosen",
                       "memory": {"text": "Tore up the five-year plan. Kept page nine.", "feeling": "joy", "weight": 5.0, "key": "partners"}}),
          O("\"All of it. Let's build an empire together.\"", "ambitious", then=[
              S("victoria", "happy", "Partners. Real ones. With a deed in both names this time."),
              N("She squeezes your hand. It's only later you notice she didn't smile with her eyes.")],
              effects={"stage": {"@": "Partner"}, "rel": {"@": {"respect": 8, "trust": 4}}, "hearth": -2, "flag": "victoria_empire",
                       "memory": {"text": "Signed the five-year plan. Both names on it.", "feeling": "proud", "weight": 4.0, "key": "partners"}}),
          O("\"I need to think about it.\"", "reserved", then=[S("victoria", "neutral", "Of course. Take your time. I'll... be at the docks.")],
            effects={"rel": {"@": {"trust": -2}}, "hurt": {"@": 10}})),
    ], loc="home" if g.s.player.housing == "cottage" else "tavern")


def victoria_5(g: "Game") -> dict:
    return _h("victoria_h5", "victoria", "Ashford & Moreau", [
        N("Victoria sets an envelope on your table. Old paper, a broken wax seal, a signature you recognise from a gilt sign on the square."),
        S("victoria", "neutral", "The original deed. Ashford and Moreau, both names. Witnessed. He thought I'd lost it. I've kept it in a drawer for three years."),
        S("victoria", "angry", "If I take this to the Guild, he loses his spoons. His backers. The Bistro. Everything he stole from me, and everything he's built on top of it."),
        S("victoria", "thoughtful", "I could end him tomorrow. I've dreamed about it. Tell me what you think. Honestly."),
        C(O("\"Burn it. You don't need to win anymore.\"", "warm", then=[
              S("victoria", "sad", "..."),
              N("She holds the corner over the candle. It catches. She watches it until it's ash."),
              S("victoria", "shy", "Three years I've carried that. I feel like I've put down a sack of grain. I'm so light. I'm so — oh, I'm crying, don't look.")],
              effects={"rel": {"@": {"comfort": 8, "trust": 6}}, "hearth": 6, "rival_respect": 10, "flag": "victoria_burned_deed",
                       "memory": {"text": "Burned the deed. Put down the sack of grain.", "feeling": "tender", "weight": 5.0, "key": "deed"}}),
          O("\"Take it to the Guild. He deserves it.\"", "ambitious", then=[
              S("victoria", "happy", "He does, doesn't he."),
              N("The Guild strips Sebastian of two of his three spoons within the week. The Bistro stays open, wounded and furious."),
              S("victoria", "thoughtful", "I thought I'd feel better. I feel... exactly the same. Isn't that strange?")],
              effects={"rel": {"@": {"respect": 6, "trust": 2}}, "rep": 4, "flag": "victoria_used_deed",
                       "memory": {"text": "Used the deed. Felt the same.", "feeling": "proud", "weight": 3.0, "key": "deed"}}),
          O("\"It's your call. I'll stand with you either way.\"", "honest", then=[
              S("victoria", "thoughtful", "Either way. That's the first time anyone's said that to me and meant it."),
              S("victoria", "neutral", "Then I'll keep it in the drawer. Some weapons you keep so you never have to use them.")],
              effects={"rel": {"@": {"trust": 8, "respect": 3}}, "flag": "victoria_kept_deed"})),
    ], loc="business", music="")


# ====================================================================== FRIENDS
def barnaby_1(g: "Game") -> dict:
    return _h("barnaby_f1", "barnaby", "Rosie's Bench", [
        S("barnaby", "neutral", "Sit with an old man a minute. Not here. By the river. There's a bench."),
        N("The bench by Willow Bridge. Two initials carved in the seat, kept clean by somebody's thumb: B and R."),
        S("barnaby", "happy", "Carved that the day I asked her. She said it was vandalism. Then she married me anyway. Fifty-one years."),
        S("barnaby", "sad", "Last ten I worked the mill till dark every day. Saving up for when we'd slow down, see the coast. She waited. Then she couldn't wait anymore."),
        S("barnaby", "thoughtful", "Don't you save it all for later, young cook. Later's a liar."),
        C(O("\"I won't. I promise.\"", "warm", effects={"bond": {"barnaby": 8}, "hearth": 2}),
          O("\"Tell me about her. What was she like?\"", "warm", then=[
              S("barnaby", "laugh", "Like a kettle! Always on the boil, always singing, burned you if you weren't careful. Best woman in the valley.")],
              effects={"bond": {"barnaby": 10}, "hearth": 2}),
          O("\"Someone has to work, Barnaby.\"", "ambitious", then=[S("barnaby", "sad", "Aye. That's what I said too.")],
            effects={"bond": {"barnaby": 3}})),
    ], loc="riverside", music="home")


def barnaby_2(g: "Game") -> dict:
    return _h("barnaby_f2", "barnaby", "Barley Stew", [
        S("barnaby", "thoughtful", "Can I ask you something foolish? That pot of yours. Could it make her stew? Rosie's barley stew? Exactly?"),
        S("barnaby", "sad", "I've tried. Thirty times. Something's always missing. I think the missing thing is her."),
        N("You lift the lid. You think of Rosie, of a kettle always singing, of fifty-one years on a bench. The steam rises."),
        IF({"min_hearth": 55}, [
            N("The pot glows, and the smell that comes out of it is barley and thyme and a kitchen on a winter night forty years ago."),
            S("barnaby", "sad", "..."),
            N("He eats it slowly, both hands around the bowl. He doesn't cry until he's finished. Then he does, and so do you."),
            S("barnaby", "happy", "That's her. That's her exactly. Oh, Rosie. Oh, you clever pot."),
            FX(flag="rosie_stew", bond={"barnaby": 15}, hearth=6,
               memory={"cid": "barnaby", "text": "Rosie's stew, exactly.", "feeling": "tender", "weight": 5.0, "key": "stew"}),
        ], [
            N("The pot sputters. The stew is good. It's close. It isn't her."),
            S("barnaby", "sad", "Nearly. Nearly. Don't fret, young cook. Maybe it needs a happier cook than you've been lately."),
            N("He means it kindly. It lands like a stone."),
            FX(bond={"barnaby": 4}, flag="stew_failed"),
        ]),
    ], loc="business", music="home")


def barnaby_2b(g: "Game") -> dict:
    return _h("barnaby_f2b", "barnaby", "Barley Stew, Again", [
        S("barnaby", "neutral", "Would you try again? Rosie's stew? You've been... lighter, lately. The pot's been lighter too."),
        IF({"min_hearth": 55}, [
            N("This time the steam is gold. This time it's exactly right."),
            S("barnaby", "sad", "There she is. There she is."),
            FX(flag="rosie_stew", bond={"barnaby": 15}, hearth=6, unflag="stew_failed",
               memory={"cid": "barnaby", "text": "Rosie's stew, exactly.", "feeling": "tender", "weight": 5.0, "key": "stew"}),
        ], [
            N("Still not quite. Barnaby pats your hand. \"Another time.\""),
        ]),
    ], loc="business", music="home")


def barnaby_3(g: "Game") -> dict:
    return _h("barnaby_f3", "barnaby", "The Mill Wheel", [
        N("Barnaby hands you a ladle wrapped in a dishcloth. Old copper, the handle worn smooth by a thumb that wasn't his."),
        S("barnaby", "happy", "Rosie's. Want you to have it. She'd have liked you. She'd have told you off, mind, but she'd have liked you."),
        S("barnaby", "thoughtful", "The mill ate thirty years I could've had with her. Don't let your pot eat yours. Promise an old man."),
        C(O("\"I promise. Enough is a place you can live.\"", "warm",
            cond={"flag": "sarah_pages"}, effects={"bond": {"barnaby": 12}, "hearth": 6}),
          O("\"I promise.\"", "warm", effects={"bond": {"barnaby": 10}, "hearth": 5}),
          O("\"I'll try. That's the honest answer.\"", "honest", effects={"bond": {"barnaby": 10}, "hearth": 4})),
        FX(flag="barnaby_blessing", memory={"cid": "barnaby", "text": "Gave the cook Rosie's ladle.", "feeling": "tender", "weight": 5.0, "key": "ladle"}),
    ], loc="business", music="home")


def lily_1(g: "Game") -> dict:
    return _h("lily_f1", "lily", "The Trick", [
        S("lily", "neutral", "Okay. I've watched you ninety-one times. I counted. There's no sack. No cellar. No secret door. Where does the soup COME from?"),
        C(O("Lift the lid and let her look.", "warm", then=[
              N("Lily peers into the pot for a very long time."),
              S("lily", "surprised", "It's just... soup. All the way down. Forever."),
              S("lily", "thoughtful", "Is it sad? Being forever? I'd be sad. Everyone else stops."),
              S("you", "neutral", "I think it's happy when people are eating."),
              S("lily", "happy", "Then it's happy loads. Good.")], effects={"bond": {"lily": 10}}),
          O("\"Magicians never tell.\"", "witty", then=[S("lily", "angry", "That's what the magician at the fair said and then I found his rabbit in his hat!")],
            effects={"bond": {"lily": 6}}),
          O("\"Hard work.\"", "ambitious", then=[S("lily", "neutral", "Liar. You can't work soup out of nothing. I'm eleven, not stupid.")],
            effects={"bond": {"lily": 3}})),
    ], loc="business", music="home")


def lily_2(g: "Game") -> dict:
    return _h("lily_f2", "lily", "Bowls for Brooms", [
        N("You've noticed the floor of your shop is cleaner than you leave it. Tonight you catch the reason: Lily, with a broom twice her height."),
        S("lily", "shy", "I wasn't stealing! I was sweeping. You do it badly. Corners are part of floors, you know."),
        S("lily", "neutral", "I'll do it every day. For bowls. And you teach me. Not the trick, I know you can't teach the trick. The rest. The cooking. The counting."),
        C(O("\"You're hired. Apprentice Lily. Starting tomorrow.\"", "warm", then=[
              S("lily", "surprised", "Really? REALLY? I'm going to be the best apprentice in the history of the valley! I'm going to be BETTER than you!"),
              S("you", "neutral", "That's the idea.")],
              effects={"call": ["hire_lily"], "hearth": 5, "memory": {"cid": "lily", "text": "Became an apprentice.", "feeling": "joy", "weight": 5.0, "key": "apprentice"}}),
          O("\"You should be in school, Lily.\"", "honest", then=[
              S("lily", "angry", "I AM in school. Miss Pell says I'm the best at sums. Afternoons I'm free and hungry and bored."),
              S("lily", "thoughtful", "...Ask me again when you've thought about it.")], effects={"bond": {"lily": 2}}),
          O("Give her a bowl and send her home.", "reserved", then=[S("lily", "sad", "Okay. Thanks for the soup.")], effects={"bond": {"lily": 1}})),
    ], loc="business", music="home")


def garrick_1(g: "Game") -> dict:
    return _h("garrick_f1", "garrick", "The Best Table in the Capital", [
        S("garrick", "neutral", "I'll tell you a story, since you look like you need one more than you need a drink."),
        S("garrick", "thoughtful", "Thirty years old, I had a restaurant in the capital. Corner of Silk and Lantern. Best table in the city, by the window. Booked a month ahead."),
        S("garrick", "sad", "I never once sat at it. Worked every night. My wife sat at it alone on our anniversary. Twice. Third year she didn't come."),
        S("garrick", "neutral", "Closed the place at thirty-four. Came home. Pour drinks now. Sit at every table I like."),
        C(O("\"Do you miss it?\"", "honest", then=[S("garrick", "thoughtful", "The work? Every day. The man I was? Not for a second.")],
            effects={"bond": {"garrick": 8}}),
          O("\"I'll sit at my own table. I promise.\"", "warm", then=[S("garrick", "happy", "Good. I'll check.")],
            effects={"bond": {"garrick": 9}, "hearth": 2}),
          O("\"Maybe you just weren't organised enough.\"", "ambitious", then=[S("garrick", "laugh", "Ha! Maybe. That's what I told myself for four years.")],
            effects={"bond": {"garrick": 5}})),
    ], loc="tavern", music="bar")


def garrick_2(g: "Game") -> dict:
    return _h("garrick_f2", "garrick", "The Question", [
        S("garrick", "neutral", "I've a question I ask every cook who drinks here long enough. Nobody ever has an answer. Here it is."),
        S("garrick", "thoughtful", "When will you know you've got enough?"),
        C(O("\"When I have a number in the bank that means I never have to worry.\"", "ambitious", then=[
              S("garrick", "neutral", "Everyone has a number. Then they reach it and the number moves.")],
              effects={"flag": "enough_number", "bond": {"garrick": 5}}),
          O("\"When the people I love are fed and I'm at the table with them.\"", "warm", then=[
              S("garrick", "happy", "...Well. That's the first answer in twenty years I'd write on the wall.")],
              effects={"flag": "enough_people", "bond": {"garrick": 10}, "hearth": 3}),
          O("\"I don't think I ever will.\"", "honest", then=[
              S("garrick", "sad", "Honest. That's the most dangerous answer there is. Watch yourself.")],
              effects={"flag": "enough_never", "bond": {"garrick": 7}})),
    ], loc="tavern", music="bar")


def martha_1(g: "Game") -> dict:
    return _h("martha_f1", "martha", "School Dinners", [
        S("martha", "neutral", "I'll come straight to the point, as I tell my pupils to. Half my class comes to school without breakfast. Some without supper."),
        S("martha", "thoughtful", "The school has eleven dollars a week for meals. I know what your pot does. I'm asking what it costs."),
        C(O("\"Nothing. Send them over every morning.\"", "warm", then=[
              S("martha", "happy", "...I shall need to sit down. Thank you. Thank you. I'll make them say please.")],
              effects={"bond": {"martha": 14}, "rep": 5, "hearth": 5, "flag": "school_free", "kids_fed": 1}),
          O("\"Eleven dollars a week is fine. Fair's fair.\"", "honest", then=[
              S("martha", "neutral", "Fair's fair. Done. They'll come at seven.")],
              effects={"bond": {"martha": 8}, "rep": 2, "flag": "school_contract"}),
          O("\"I can't afford to feed the whole school.\"", "reserved", then=[
              S("martha", "sad", "No. Of course. I understand."), N("She doesn't look like she understands.")],
              effects={"bond": {"martha": 1}})),
    ], loc="market", music="home")


def toby_1(g: "Game") -> dict:
    return _h("toby_f1", "toby", "The Interview", [
        S("toby", "happy", "Big news. BIG. The Gazette says if I bring them a real story — not weather, a story — they'll let me write for the front page."),
        S("toby", "neutral", "So: you. The pot. Rags to bowls. Give me a quote. Something good. Something they'll put in a box."),
        C(O("\"Feed people. Don't count the bowls.\"", "warm", then=[S("toby", "surprised", "Oh, that's GOOD. That's a box. That's a whole box.")],
            effects={"bond": {"toby": 10}, "rep": 4, "flag": "toby_quote_warm"}),
          O("\"Bistro Gourmet who? We're the future of Oakhaven.\"", "ambitious", then=[S("toby", "laugh", "Ooh, spicy. They'll print that in bold.")],
            effects={"bond": {"toby": 7}, "rep": 5, "rival_respect": -5}),
          O("\"I'm just a cook with a good pot.\"", "reserved", then=[S("toby", "neutral", "Humble. Hm. Hard to fit in a box. I'll make it work.")],
            effects={"bond": {"toby": 6}, "rep": 2})),
        FX(flag="toby_story"),
    ], loc="tavern", music="bar")


def sebastian_1(g: "Game") -> dict:
    return _h("sebastian_f1", "sebastian", "The Best Table", [
        N("Sebastian is alone at the window table of his own restaurant, a single plate in front of him, untouched."),
        S("sebastian", "neutral", "You again. Come to gloat? Sit, then. Nobody else does."),
        S("sebastian", "thoughtful", "Do you know what I dream about? A kitchen at three in the morning. One cook. One pot. Somebody hungry on the other side of the door."),
        S("sebastian", "sad", "That's how I started. Somewhere along the way I built a restaurant so beautiful nobody could afford to be hungry in it."),
        C(O("\"Come eat at mine. Tonight. Just a bowl.\"", "warm", then=[
              S("sebastian", "surprised", "...A bowl."), N("He comes. He eats in silence. When he leaves, he leaves too much money and doesn't meet your eye.")],
              effects={"bond": {"sebastian": 14}, "rival_respect": 15, "hearth": 3}),
          O("\"You can still cook for hungry people. You choose not to.\"", "honest", then=[
              S("sebastian", "angry", "How dare — "), S("sebastian", "thoughtful", "...Yes. I suppose I do.")],
              effects={"bond": {"sebastian": 10}, "rival_respect": 10}),
          O("\"Your problem, not mine.\"", "ambitious", then=[S("sebastian", "neutral", "Quite.")], effects={"bond": {"sebastian": 2}})),
    ], loc="bistro", music="")


def sebastian_2(g: "Game") -> dict:
    return _h("sebastian_f2", "sebastian", "Truce", [
        S("sebastian", "neutral", "I've been thinking. A dangerous habit, I'm told."),
        S("sebastian", "thoughtful", "You won't beat me by being a better chef. You'll beat me by being a happier one. I've watched you. It's insufferable. It's also correct."),
        S("sebastian", "happy", "So. Truce. The Bistro will be the place you go when you want to be impressed. Yours will be the place you go when you want to be home. Oakhaven can afford both."),
        C(O("\"Truce. And come to supper on Sundays.\"", "warm", effects={"bond": {"sebastian": 12}, "call": ["rival_resolve"], "hearth": 5, "flag": "sebastian_friend"}),
          O("\"Truce.\" Shake his hand.", "honest", effects={"bond": {"sebastian": 8}, "call": ["rival_resolve"], "flag": "sebastian_truce"}),
          O("\"I don't need a truce. I already won.\"", "ambitious",
            cond={"cookoff": "won"}, then=[S("sebastian", "angry", "...Insufferable AND correct. Fine. Fine!")],
            effects={"call": ["rival_resolve"], "flag": "sebastian_humbled"})),
    ], loc="bistro", music="")


# ====================================================================== second chances
def clara_3b(g: "Game") -> dict:
    return _h("clara_h3b", "clara", "Second Coat", [
        N("Clara is repainting her stall sign. It was fine before. She's doing it anyway."),
        S("clara", "thoughtful", "You can paint over anything, you know. That's the secret of oils. Nothing's ever finished. You just decide to stop."),
        S("clara", "shy", "I keep wondering if we stopped too early. You and me. I keep wanting to add another coat."),
        C(O("\"I was wrong before. I'd like to try. Properly.\"", "warm", then=[
              S("clara", "happy", "Oh, thank goodness. I'd already bought the paint."),
              N("She kisses you with cobalt on her fingers. You'll find it on your collar for days.")],
              effects={"stage": {"@": "Dating"}, "unflag": ["clara_friendzone", "clara_cold_answer"], "rel": {"@": {"spark": 6, "trust": 3}},
                       "memory": {"text": "A second coat. Better than the first.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
          O("\"Some paintings are finished, Clara.\"", "reserved", then=[
              S("clara", "sad", "Yes. Some are. I'll hang it somewhere I can see it, then.")],
              effects={"rel": {"@": {"spark": -4}}})),
    ], loc="market")


def sarah_3b(g: "Game") -> dict:
    return _h("sarah_h3b", "sarah", "Errata", [
        S("sarah", "neutral", "I'm issuing an erratum. It's a formal correction to a published record. I've never issued one about myself."),
        S("sarah", "shy", "When you said friends, I filed it and closed the box. I've reopened the box eleven times since. That's not how boxes are supposed to work."),
        C(O("\"Reopen it. I was wrong. I'd like to try.\"", "honest", then=[
              S("sarah", "happy", "Erratum accepted. The record is amended. Permanently, I hope."),
              N("She kisses you between two shelves of tax ledgers, which she will later insist was entirely appropriate.")],
              effects={"stage": {"@": "Dating"}, "unflag": "sarah_friendzone", "rel": {"@": {"spark": 6, "trust": 4}},
                       "memory": {"text": "Issued an erratum. They accepted.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
          O("\"The box was right the first time.\"", "reserved", then=[S("sarah", "neutral", "Understood. I'll stop opening it.")],
            effects={"rel": {"@": {"spark": -4}}})),
    ], loc="archive")


def victoria_3b(g: "Game") -> dict:
    return _h("victoria_h3b", "victoria", "Another Sunday", [
        N("It's evening. Victoria is at Willow Bridge. Not working. Just standing there, looking at the water like it's a ledger she can't balance."),
        S("victoria", "thoughtful", "I came here on my own. To practise. Doing nothing. I'm bad at it."),
        S("victoria", "shy", "That night at the docks, you let me finish the ledger. You were being kind. I wish you hadn't been. I wish you'd taken my hand."),
        C(O("Take her hand.", "warm", then=[
              S("victoria", "shy", "...There. Was that so hard? It was terribly hard. Don't let go."),
              N("You stand on the bridge until the lamps come on. Neither of you checks the time.")],
              effects={"stage": {"@": "Dating"}, "unflag": ["victoria_kept_working", "victoria_friendzone"], "rel": {"@": {"spark": 6, "comfort": 4}},
                       "memory": {"text": "Another evening. This time they took my hand.", "feeling": "joy", "weight": 4.0, "key": "first_kiss"}}),
          O("\"You're my friend, Victoria. That's what I want.\"", "honest", then=[S("victoria", "neutral", "Then I'll be a very good friend. I'll draft terms.")],
            effects={"rel": {"@": {"comfort": 3, "spark": -4}}})),
    ], loc="riverside")


# ====================================================================== registry
HeartDef = dict

HEARTS: dict[str, list[HeartDef]] = {
    "clara": [
        {"id": "clara_h1", "min": 12, "build": clara_1},
        {"id": "clara_h2", "min": 26, "build": clara_2},
        {"id": "clara_h3", "min": 42, "build": clara_3, "cond": {"location": ["tavern", "riverside", "market", "hilltop"]}},
        {"id": "clara_h3b", "min": 50, "build": clara_3b, "branch_after": "clara_h3", "cond": {"any_flag": ["clara_friendzone", "clara_cold_answer"]}},
        {"id": "clara_h4", "min": 58, "build": clara_4, "cond": {"stage": ["clara", "Dating"]}},
        {"id": "clara_h5", "min": 70, "build": clara_5, "cond": {"stage": ["clara", ["Partner", "Engaged", "Married"]]}},
    ],
    "sarah": [
        {"id": "sarah_h1", "min": 12, "build": sarah_1},
        {"id": "sarah_h2", "min": 26, "build": sarah_2},
        {"id": "sarah_h3", "min": 42, "build": sarah_3},
        {"id": "sarah_h3b", "min": 50, "build": sarah_3b, "branch_after": "sarah_h3", "cond": {"flag": "sarah_friendzone"}},
        {"id": "sarah_h4", "min": 58, "build": sarah_4, "cond": {"stage": ["sarah", "Dating"]}},
        {"id": "sarah_h5", "min": 70, "build": sarah_5, "cond": {"stage": ["sarah", ["Partner", "Engaged", "Married"]]}},
    ],
    "victoria": [
        {"id": "victoria_h1", "min": 12, "build": victoria_1},
        {"id": "victoria_h2", "min": 26, "build": victoria_2},
        {"id": "victoria_h3", "min": 42, "build": victoria_3},
        {"id": "victoria_h3b", "min": 50, "build": victoria_3b, "branch_after": "victoria_h3",
         "cond": {"any_flag": ["victoria_kept_working", "victoria_friendzone"]}},
        {"id": "victoria_h4", "min": 58, "build": victoria_4, "cond": {"stage": ["victoria", "Dating"]}},
        {"id": "victoria_h5", "min": 70, "build": victoria_5,
         "cond": {"stage": ["victoria", ["Partner", "Engaged", "Married"]], "flag": "rival_arrived"}},
    ],
    "barnaby": [
        {"id": "barnaby_f1", "min": 15, "build": barnaby_1},
        {"id": "barnaby_f2", "min": 32, "build": barnaby_2},
        {"id": "barnaby_f2b", "min": 32, "build": barnaby_2b, "cond": {"flag": "stew_failed", "min_hearth": 55}, "branch_after": "barnaby_f2"},
        {"id": "barnaby_f3", "min": 55, "build": barnaby_3, "cond": {"flag": "rosie_stew"}},
    ],
    "lily": [
        {"id": "lily_f1", "min": 16, "build": lily_1, "cond": {"kids_fed_min": 1}},
        {"id": "lily_f2", "min": 34, "build": lily_2, "cond": {"tier_min": 2}},
    ],
    "garrick": [
        {"id": "garrick_f1", "min": 18, "build": garrick_1},
        {"id": "garrick_f2", "min": 40, "build": garrick_2},
    ],
    "martha": [{"id": "martha_f1", "min": 20, "build": martha_1}],
    "toby": [{"id": "toby_f1", "min": 18, "build": toby_1}],
    "sebastian": [
        {"id": "sebastian_f1", "min": 10, "build": sebastian_1, "cond": {"flag": "rival_arrived"}},
        {"id": "sebastian_f2", "min": 30, "build": sebastian_2,
         "cond": {"flag": "rival_arrived", "any_flag": ["cookoff_done", "victoria_burned_deed"]}},
    ],
}


def next_heart(game: "Game", cid: str) -> Optional[dict]:
    """The next turning point due with this person, or None.

    Main beats are sequential: the first unmet threshold stops the arc.
    Branch beats ('branch_after') are optional detours that fire when
    their parent is done and their own conditions hold.
    """
    s = game.s
    b = people.bond(s, cid)
    if b.stage == "Ex":
        return None
    level = people.level(s, cid)
    romance = cid in ("clara", "sarah", "victoria")
    for h in HEARTS.get(cid, []):
        if h["id"] in b.events_done:
            continue
        if "branch_after" in h:
            if h["branch_after"] in b.events_done and level >= h["min"] and game.check(h.get("cond")):
                if romance and s.dating_banned:
                    continue
                b.events_done.append(h["id"])
                return h["build"](game)
            continue
        if level < h["min"]:
            return None
        if h.get("cond") and not game.check(h["cond"]):
            return None
        if romance and h["id"] >= f"{cid}_h3" and s.dating_banned:
            return None
        b.events_done.append(h["id"])
        return h["build"](game)
    return None


# ====================================================================== proposal & wedding
def proposal(game: "Game", cid: str) -> dict:
    lines = {
        "clara": [S("clara", "surprised", "Is that — oh. Oh, you absolute — yes. YES. Get up, your knee's in the paint. Yes."),
                  S("clara", "laugh", "We'll get married by the river. Under the willows. Everyone will get wet. It'll be perfect.")],
        "sarah": [S("sarah", "surprised", "I had a list of conditions under which I'd say yes. I've just realised you've met all of them. Some of them twice."),
                  S("sarah", "shy", "Yes. Unconditionally. I'm using your word. I've been saving it.")],
        "victoria": [S("victoria", "surprised", "There's no contract. There's no — you're just asking. With a ring. On a Tuesday."),
                     S("victoria", "shy", "Yes. No penalty clauses. No exit terms. Yes.")],
    }
    return scene(f"proposal_{cid}", title="The Question", location=game.location, focus=cid, kind="heart", music="romance", nodes=[
        N("The ring has been in your pocket for days, getting heavier. You take it out. Your hands are shaking. Theirs are too."),
        S("you", "neutral", "I don't have a speech. I have a pot, a home, and every evening I've ever wanted to come back to. Will you marry me?"),
        *lines.get(cid, []),
        FX(call=["engage", cid], rel={cid: {"trust": 6, "comfort": 6, "spark": 6}}, hearth=8,
           memory={"cid": cid, "text": "The question. The answer.", "feeling": "joy", "weight": 5.0, "key": "proposal"}),
        N("You'll marry in three days. The whole valley will hear about it by morning."),
    ])


def wedding(game: "Game", cid: str) -> dict:
    s = game.s
    guests = []
    if "rosie_stew" in s.flags:
        guests.append(S("barnaby", "happy", "Rosie would've had a cry and then danced the legs off everyone. I'll do my best on both counts."))
    if "lily_apprentice" in s.flags:
        guests.append(S("lily", "happy", "I made the cake! It's a bit lopsided. It's the BEST lopsided cake in the whole valley."))
    if "sebastian_friend" in s.flags:
        guests.append(S("sebastian", "neutral", "I brought the wine. Don't look at me like that. Even I have a heart. Small. Well-seasoned."))
    places = {"clara": "riverside", "sarah": "hilltop", "victoria": "riverside"}
    vows = {
        "clara": S("clara", "happy", "I promise to paint you every year, so we can see ourselves getting older. I promise to never let anything we make together die by Thursday."),
        "sarah": S("sarah", "shy", "I promise to tell you the truth, always, even the small ones. I promise you every Sunday. I've written them all down."),
        "victoria": S("victoria", "shy", "I promise to stop. Every evening. To come home and stop. And I promise you'll never have to wonder whose name is on anything. It's ours."),
    }
    return scene(f"wedding_{cid}", title="The Wedding", location=places.get(cid, "riverside"), focus=cid, kind="heart", music="romance", nodes=[
        N("The whole valley comes. Of course it does. You've fed every single one of them."),
        N("Garrick officiates, because nobody else could be trusted to keep it short."),
        S("garrick", "happy", "I've married off half this town and none of them made me cry. You've got four minutes."),
        *guests,
        vows[cid],
        C(O("\"I promise to be home. Every evening. To come home and stay.\"", "warm"),
          O("\"I promise that whatever we build, we build it for this.\"", "honest"),
          O("\"I promise to feed you forever. Literally. I have a pot.\"", "witty")),
        N("Garrick cries in under four minutes. Nobody mentions it."),
        FX(call=["marry", cid], memory={"cid": cid, "text": "Our wedding day.", "feeling": "joy", "weight": 5.0, "key": "wedding"}),
        N("That night, the pot glows so bright the whole square thinks the Great Hearth has come back."),
    ])
