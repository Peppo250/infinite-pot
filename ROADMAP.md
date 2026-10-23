# Infinite Pot: Design Document & Roadmap

This document describes the game as it is built, explains why it is built that way, and lists what comes next.
Every number below comes from `game/data/balance.json`, which is the one place the economy is tuned. If this
document and that file disagree, the file is right.

---

## 1. Premise and philosophy

### 1.1 The pot
Your grandmother left you a black iron pot that is never empty, and a note: *"Feed people. Don't count the bowls."*
Food is infinite and free, so the game has no ingredients, spoilage or supply chains. What runs out is everything
real businesses actually run out of: **hours, energy, seats, hands, money for rent, goodwill, and the people you
love**.

### 1.2 The question
Tycoon games ask "how big can you get?". This one asks **"when is enough, enough?"** Growth is easy to want and
expensive to keep: every tier adds rent, wages and upkeep that arrive every night whether anyone came or not, and
every hour at the pot is an hour not spent with anyone.

### 1.3 The duality is a mechanic, not a theme
The business and your life are two halves of one system, joined by the pot:

- **Hearth** (0–100) is your inner life. People, rest, days off, kept promises and quiet evenings feed it.
  Overwork, loneliness and broken promises drain it.
- **The pot cooks with your Hearth.** Pot warmth runs from 0.55× (Hearth 0) to 1.25× (Hearth 100). A full heart
  makes golden meals, better satisfaction and rising standing. An empty one makes thin, grey soup, and the business
  suffers. On screen the pot's glow and its light shift from cold blue-white to gold.
- So you can't grind your way to success. You have to live well enough that the food stays good.

### 1.4 Setting
**Oakhaven**, a valley town grown around the Great Hearth, a stone hearth said to have burned without fuel for
two hundred years. The pot may be a shard of it; the game never says. Places you can go: your business, home,
**the Copper Kettle** (tavern), **Market Row**, **the Hall of Records**, **Willowrun Docks**, **Willow Bridge**,
**Lantern Hill**, and later **Bistro Gourmet**. Every trip takes 20 minutes, and each place has opening hours.

### 1.5 Arc
A life of up to 120 days (four 30-day seasons). You start with **$60**, 90 energy, Hearth 45, standing 25, a
borrowed handcart, a cot behind it, and a pitch that is overgrown and littered. The early game is physical: a day
at the pot empties you, the weeds need pulling, and a wet night on the cot can lay you up with a fever. You can
retire from **day 50**. In the middle game the town opens up (friends, romance, staff, the cottage) and the places
become yours to arrange. Late in the game **Chef Sebastian** arrives and tests whether you're still whole.

---

## 2. The day

```
 MORNING (clock stopped)        SERVICE (real time)              FREE TIME             NIGHT
 plan hours, price, staff,  ->  15-min ticks: arrivals, queue, -> travel, talk, date, -> ledger, overheads,
 fittings, bank, the day        seats, satisfaction, coins,       drink, gift, rest,    sleep, promises,
 off or "let the staff run it"  golden meals, mishaps             keep your plans       events, Gazette
```

- **Clock**: you wake at 06:00. You can open from 07:00 and close by 23:00 (default 08:00–17:00). Bedtime is
  midnight, with a hard stop at 02:00.
- **Morning**: set the opening and closing hours (the cost in energy and free time is shown before you commit),
  set the price per bowl against Oakhaven's *fair price*, hire and fire staff, buy fittings, borrow or repay. If
  you slept at the cart, you can tidy the pitch or do a project first (each job pushes your opening time back). Or
  take the day off, or (with skilled staff) let them run it without you.
- **Service**: simulated in 15-minute ticks that you watch at pause/1×/2×/4×. Customers walk in, queue, sit, eat,
  pay and leave. You can close early or skip to closing.
- **Closing up**: chores take 0.5–2 hours and 5 energy an hour depending on tier; some fittings buy that time back.
  Afterwards you can tidy, do projects or rearrange the furniture before heading out.
- **Free time**: the town is yours until bedtime. Conversations take 30 min, drinks 30 min ($8), gifts 10 min.
  Making plans with someone for an evening creates a promise.
- **Night**: the ledger (meals, tips, rent, utilities, wages, upkeep, household, loan interest), sleep recovery,
  promise audit, relationship drift, events, and the **Oakhaven Gazette** every week.
- **Calendar**: weekday traffic (Monday 0.88× → Saturday 1.25×), seasons (Summer 1.1×, Winter 0.9×), weather
  (Clear, Cloudy, Rain, Storm, Fog, Snow; storms 0.6×), weekly economic climates (Harvest Boom, Lean Week, River
  Flood, Carters' Strike, Travelling Fair), and festivals: Blossom Day (day 18), Midsummer Night (45), the
  Founder's Feast (76–80), Lantern Night (106).

---

## 3. You

| Stat | Range | What moves it |
| :--- | :--- | :--- |
| **Cash** | — | Meals, tips, overheads, purchases. At **−$500** the Savings & Loan takes the pot (game over). |
| **Energy** | 0–100 | 8 per hour worked at the pushcart, easing to 4.7 at the restaurant (staff share the load), ×1.5 after 8 hours, plus every job you do yourself and the clean-up (7 an hour). Early on, a full day leaves you spent: sleep on the cot gives back 55. Below 20 you serve 25% slower and worse. |
| **Health** | well / sick | Sleeping out on the cot (pushcart to stall) in rain 50%, storm 75%, snow 80%, winter cold +30%, working soaked for 2+ hours, or collapsing from exhaustion can give you a fever. Sick for 2 days: you serve 35% slower, tire 40% faster, the soup is worse, you wake with at most 60 energy and Hearth slips. A quiet day in a warm bed cures it in a night; a partner's care helps; Market Row sells a willow-bark tonic ($9). Another cold wet night makes it worse. |
| **Hearth** | 0–100 | Days off +6, kept promise +3, broken −6, stargazing +4, lonely day −1.5, 10h/12h days −3/−6; social gains capped at +6/day and shrink as Hearth rises; a slow baseline decay. Hoarding over $3,500 while living rough costs −1.5/day. |
| **Standing** | 0–100 | Drifts toward how satisfied your customers actually are; turned-away customers pull it down. |

**Housing** decides how much sleep restores and whether a partner can live with you:

| Home | Cost | Sleep restores | Notes |
| :--- | :--- | :---: | :--- |
| Cot behind the cart | $2/night | 55 | Where you start. Under the sky until the shop: rain and cold cost sleep and risk a chill. A tarp (a project) halves the risk. |
| A bed for the night at the Copper Kettle | $7 | 72 | Any evening while you sleep rough: warm and dry, just tonight. |
| Room above the Copper Kettle | $11/night | 72 | From tier 1. |
| Willow Cottage | $3,600, then $16/night | 88 + furniture | From tier 2. Needed for a committed partner. Furnish it: couch, rug, bookshelf, oak table, window garden, gramophone, four-poster bed, telescope. Furniture adds sleep, evening Hearth and better dates. |

---

## 4. The business

### 4.1 Tiers

| Tier | Name | Upgrade | Rent + utilities | Seats | Price range | Staff | Chores |
| :---: | :--- | ---: | ---: | :---: | :--- | :---: | :---: |
| 0 | The Pushcart | — | $0 | 6 | $2–4 | 0 | 0.5h |
| 1 | The Food Cart | $220 | $10 | 10 | $3–6 | 0 | 0.75h |
| 2 | The Market Stall | $700 | $36 | 16 | $4.50–8 | 1 | 1h |
| 3 | The Edge-of-Town Shop | $2,200 | $135 | 26 | $7–12 | 2 | 1.5h |
| 4 | The Hearth & Cauldron | $6,000 | $470 | 44 | $10–17 | 4 | 2h |

Each tier is a different place on screen: the handcart on Lamp Street, the kiosk with stools, a stall on Market
Row, the shop with its counter and dining room, and the restaurant on the square with its hearth and open kitchen.

### 4.2 A service tick (15 minutes)
1. **Arrivals** are Poisson-distributed around `tier traffic × hour-of-day curve × weekday × season × weather ×
   climate × festival × appeal`. Appeal combines standing, price against the fair price, decor, how well kept the
   place is, fittings and projects, evening lighting, the rival's pressure, and anyone helping you.
2. **Throughput**: you serve 5 bowls/hour, a partner 5, staff 3 + 5 × skill (shaped by their traits), and the
   pass-through adds +20% for everyone. Exhaustion, a fever and missing hands slow it down.
3. **Seats** free up as diners finish (20 min to 1 hour per meal, by tier). The oldest in the queue are served
   first. Anyone who waits more than two ticks leaves, and costs you standing.
4. **Satisfaction** = quality (Hearth, team skill, staff traits, exhaustion) 42% + value (price vs fair) 25% + wait
   18% + ambience (decor, fittings, weather, Clara's flowers) 15%.
5. **Golden meals**: when the pot is singing, some bowls are unforgettable. You get a gold burst, a toast, and a
   boost to standing.
6. Standing drifts toward satisfaction, regulars build up, decor wears, energy drains. If you owe the bank, a
   share of takings is **garnished** (8–15% by tier) until the loan is cleared.

### 4.3 Fittings (each one appears on screen when you buy it)

| Tier | Fitting | Cost | Upkeep | Effect |
| :---: | :--- | ---: | ---: | :--- |
| 0 | Chalkboard Menu | $35 | — | +6% appeal |
| 0 | String of Lanterns | $60 | $0.50 | +14% evening appeal |
| 1 | Extra Stools | $90 | $0.50 | +4 seats |
| 1 | Copper Tea Urn | $120 | $1 | +$0.75 per customer |
| 1 | Flower Boxes | $75 | $0.50 | appeal and ambience |
| 2 | Wash Basin & Rack | $160 | $1 | −20 min of chores |
| 2 | Oilcloth Canopy | $240 | $1.50 | +4 seats, rainproof |
| 3 | Steam Dishwasher | $420 | $2.50 | −36 min of chores, less tiring |
| 3 | Dessert Cabinet | $480 | $3 | +$1.50 per customer |
| 3 | Cosy Booths | $620 | $3 | +8 seats, ambience |
| 3 | Glowstone Sign | $360 | $2 | appeal, evening appeal |
| 3 | Brass Pass-Through | $700 | $3 | +20% throughput |
| 4 | Musicians' Corner | $950 | $16 | appeal and ambience; counters Sebastian's harpist |
| 4 | Small Plates Bar | $820 | $6 | +$2 per customer |
| 4 | Cider Cellar | $1,100 | $8 | +$2.50 per customer |

Every fitting that stands on the floor (stools, chalkboard, booths, dessert cabinet, the musicians' corner...) can
be moved and turned anywhere in the room; wall and counter fittings stay put.

### 4.4 Keeping the place
**Jobs during service** turn up in the place as you serve and sit where they happen: **a spill** on one of the tables
(−2 seats until wiped), **crumbs** by a seat, **dirty bowls** on the counter (each slows service 8%), **mud** at the
door on wet days, an **overflowing bin**. Each costs appeal while it waits. Click one in the scene (or in the service
panel): do it yourself (5–10 minutes of not serving, 2–4 energy) or send a member of staff. Staff take jobs on their
own when the queue is short; Clara and Sarah handle them when they drop by. At closing the washing-up becomes a job
too (shared by any staff on shift), and one **Clean up everything** button does whatever's left, costing time and
energy by the amount. Undone jobs carry over and get worse overnight.

**Mess sites** build up over days and show in the diorama: **weeds** (fast in spring, slow in winter), **puddles**
after rain, **fallen leaves** in autumn, **snow** in winter, **cobwebs**. They cost up to 16% appeal and some
ambience. Click one in the scene to deal with it, or include it in the clean-up. A filthy stall,
shop or restaurant draws the health inspector (a fine and −4 standing).

**Projects** are one-off improvements you can see, done with time, energy and a little money:

| Place | Project | Cost | Effect |
| :--- | :--- | :--- | :--- |
| Lamp Street | Clear the overgrown verge | 2h, 16 energy | +5% appeal; brambles become a flower border |
| Lamp Street | Mend the old bench | 1h, 8 energy, $6 | +3 seats |
| Lamp Street | Lay a gravel path to the cart | 1.5h, 12 energy, $14 | +2% appeal, rain hurts trade half as much |
| Lamp Street | Rig a tarp over your cot | 30 min, 4 energy, $8 | halves the chance of a chill on wet nights |
| Market stall | Scrub the flagstones | 1.5h, 12 energy | +3% appeal |
| Market stall | Paint a sign and trim | 2h, 10 energy, $18 | +2% appeal, ambience |
| Shop | Fix the loose floorboards | 2h, 14 energy, $30 | +5% throughput |
| Shop | Limewash the stained walls | 3h, 16 energy, $40 | ambience |
| Restaurant | Wax and buff the floors | 2.5h, 14 energy, $40 | ambience |
| Restaurant | Hang velvet curtains | 1.5h, 8 energy, $90 | +2% appeal, ambience |

### 4.5 Friends who help
Clara, Sarah and Victoria, once they're friends, sometimes drop by mid-service for an hour or two (10–22% of working
days by stage, never two days running). Clara wipes tables and sweeps and lifts the ambience; Sarah keeps the queue
patient and the bowls clean; Victoria drums up custom (+18% appeal) and sells second bowls. Each visit builds the
relationship.

### 4.5b Decor and arranging
Fifteen decor pieces (fern, lemon tree, flower buckets, barrel, crates, garden bench, standing lantern, candle
table, grandfather clock, small rug, bookcase, coat stand, armchair, reading lamp, easel) can be bought for the
business (ambience, up to +0.08; the lantern adds evening appeal) or for home (quiet-evening Hearth, up to +1.5; the
armchair adds sleep). Up to 12 pieces in each, sold back at half price. New pieces find a free spot near a wall.

Press **E** (or *Arrange the space*) at your business or at home, outside service: click a piece to pick it up,
move the mouse to carry it, **R**/right-click/wheel to turn it, click to set it down. It shows gold where it fits
and red where it doesn't (walls, fixtures, other furniture, the door, the queue and where people work stay clear).
Seats, spots and lamps travel with their furniture, customers path around the new layout, and layouts are saved
per place.

### 4.6 Staff
Three candidates a week, each with skill, a wage (`$18 + $70 × skill` a day), reliability, morale and a trait:
Steady, Chatterbox, Perfectionist, Quick Hands, Night Owl, Kind Soul, Restless, Old Hand. Staff can call in sick,
squabble, be poached by Sebastian, and (when skilled enough) run the business on your day off.

### 4.7 The bank
The Oakhaven Savings & Loan (Mr. Quill) lends up to the tier's limit ($150 at tier 1 → $4,000 at tier 4) at 0.3%
daily interest. Garnishing takes a share of every day's takings until you've paid it back.

---

## 5. People

### 5.1 The cast

| Who | Role | Notes |
| :--- | :--- | :--- |
| **Clara** | Florist & painter, Market Row | Romance. Paints the valley in colours it doesn't quite have. |
| **Sarah** | Archivist, Hall of Records | Romance. Keeps your books if you marry her. |
| **Victoria** | Trade factor, Ashford & Co., the docks | Romance. Ambitious; hears ambition differently. |
| Barnaby | Retired miller | Friend arc (Rosie's bench, the ladle). |
| Garrick | Keeper of the Copper Kettle | Friend arc. |
| Lily | Errand-runner | Friend arc; can become your apprentice. |
| Martha | Schoolmistress | Friend; school lunches. |
| Toby | Mail carrier | Friend; the post. |
| Sebastian | Owner, Bistro Gourmet | Rival, maybe one day almost a friend. |
| Mr. Quill / Pendleton | The loan clerk / the County Herald's critic | Set pieces. |

Plus sixteen townsfolk who fill the queues, tables and taverns.

### 5.2 How relationships work
- **Four facets**: trust, comfort, spark and respect. Affection is built from them, but they are not
  interchangeable. Each person weighs them differently.
- **Tone**: every conversation choice has a tone (warm, witty, honest, ambitious, flirty, reserved). Each person
  hears tones differently, and those reactions change as their story changes.
- **Daily fatigue**: the more you push on someone in one day, the less each conversation lands, so you build a
  relationship over weeks rather than one evening.
- **Moods, memories and schedules**: people remember what you did, have moods (Glowing, Happy, Content, Worried,
  Tired, Hurt, Cold), and keep their own rhythms around town. The inner-voice line tells you where someone is right now.
- **Stages**: Stranger → Acquaintance (12) → Friend (28) → Close (42) → Dating (45 affection) → Partner (62) →
  Engaged (78; a $1,200 ring) → Married ($600 wedding). Neglect for 4 days starts a slow drift; partners drift
  twice as fast. A committed partner needs you to own the cottage.
- **Heart events**: six for each romance (five beats plus second-chance branches if one goes wrong), shorter arcs
  for the friends, dates in each person's favourite places, a proposal and a wedding.
- **Promises**: plans for an evening are appointments. Close in time and get there, or it costs Hearth and trust.
- **Partners at work**: a partner can help at the pot (5 bowls/hour). Clara lifts the ambience, Victoria lifts
  sales by 15%, and a married Sarah keeps your books.
- **Two-timing**: dating more than one person risks jealousy and, if you're caught in the same place at the same
  time, a scandal. Consequences include losing the cottage and paying alimony (half your cash, at least $1,500),
  with a $500 court pardon as the way back.

---

## 6. The rival
Sebastian arrives when you reach the restaurant (or the shop, by day 58). Every 4–6 days he makes a move:
**Advertising Blitz** (−15% appeal, can be countered for $45), **Grand Renovation** (counter $400), **Harpist**
(standing drifts down; counter it with the Musicians' Corner), **Price War** (the fair price drops 12%), or a
**Poaching Letter** to your staff. After 24 days comes the **Founder's Cook-Off**, which you win less through
standing than through how whole you are.

---

## 7. Events
Morning events, service moments, night mishaps and story beats, including: hungry kids, Barnaby's lunch, the
critic, the inspector, a rush, rain shelter, the pot sputtering, golden hour, a thief, a busker, a staff squabble,
an engagement at a table, school lunch, visits from Clara/Sarah/Victoria, the smear campaign, sabotage, the
scholars, anniversaries, a partner's crisis, festivals, Toby's post, Lily's note, poaching, and a tired dawn. The
**Gazette** reports your week back to you.

---

## 8. Endings
From day 50 you may retire; by day 120 the story ends on its own.

| Ending | When |
| :--- | :--- |
| **The Respected Tycoon** | Retire married, with the restaurant, Hearth ≥ 55 and standing ≥ 75. |
| **The Quiet Life** | Retire married with Hearth ≥ 70 and standing ≥ 60 (or married with Hearth ≥ 50, below tier 4). |
| **A Full Table** | Unmarried, in the cottage, with 3+ close friends and Hearth ≥ 75 at retirement (≥ 60 on day 120). |
| **The Little Cart** | Day 120 with Hearth ≥ 60 and the business still a cart (tier 0–1). |
| **Lonely Success** | Retire without the life to show for it, or reach day 120 with Hearth < 40 and money or a big business. |
| **The Pot Still Simmers** | Day 120 arrives and none of the above is true: a life, still cooking. |
| *The Pot Is Taken* | Bankruptcy (cash ≤ −$500). |
| *Running on Nothing* | Burnout. |

The ending plays as slides set in the places of your life (your business, the tavern with the friends you made,
the porch or the hill), followed by your numbers: days, bowls, golden meals, money, dates, promises kept.

---

## 9. Look and feel

### 9.1 Direction
**2.5D isometric voxel dioramas**: each place is a cut-away model seen from a fixed three-quarter camera. The world
doesn't stop at its edge: the land carries on all around in bigger voxels (the lane keeps going, rivers keep
flowing, grass turns to fields, hedges, trees and the backs of houses fill the distance, an interior sits in its
cobbled street) and all of it is hazed toward the horizon and blurred, so the diorama is in focus inside a soft town
instead of floating in a void. Town lamps and windows come on at dusk. **Textures are pixel art**: every voxel is a texel, and materials paint plank grain, mortar,
cobbles, roof tiles, grass blades and flowers voxel by voxel. **Light and effects are realistic and dreamlike**:
a moving sun and moon with soft shadows, baked ambient occlusion, warm point lights, bloom, god rays, mist,
depth of field and an Orton glow.

### 9.2 Time of day and weather
- The sun rises behind-left, crosses in front at noon (shadows fall onto the far walls), and sets behind-right,
  so dawn and dusk are backlit with rays. At night the moon takes over with cool, faint shadows.
- Indoors, invisible front walls and roofs still cast shadows, so daylight comes in through the windows in
  patches on the floor.
- Lamps fade on from golden hour and lamplit windows fade in across town. Fireflies come out at night, petals
  fall in spring and summer, leaves in autumn, and rain and snow fall in bad weather.
- Water ripples, reflects the sky with fresnel, and catches the lamps. Leaves sway in the wind, harder in storms.

### 9.3 People
Chibi voxel people (about 19 voxels tall) built from each character's look: skin, hair style and colour, eyes,
outfit (apron, smock, waistcoat, coat, cardigan, chef's coat, suit, shawl, pinafore, post bag), and extras
(glasses, monocle, beards, moustache, freckles, bandana, caps, toque, earrings, flower pin, paint smudge). Eight
expressions. Posed every frame: walking, sitting, eating, stirring the pot, waving, breathing, turning smoothly.
They have soft contact shadows and fade in and out with a pixel dissolve. Portraits are rendered from the same
models.

### 9.4 Interface
A HUD for cash, energy, standing, Hearth, clock and speed. The stage is a true 16:9 view next to a context panel
(morning plan, live service ledger, the place and who is here, a person, the travel list). A dialogue box with
portraits shows an inner-voice line when idle. Modals cover the business, home, journal, gifts, plans, the night
ledger, the Gazette, settings, saves and pause, and decor. Hover over people, places and mess for labels; click to
interact. An arranging mode lets you pick up and place furniture. The camera leans in during conversations. The map
is a miniature model of the town on a walnut table with a "You are here" marker. A **sandbox** (title screen, or
**F10** in game) jumps to any stage with any numbers for testing: tier, home, day, hour, weather, cash, energy,
Hearth, standing, staff, sickness, partner and stage, fittings, furniture, decor, mess, projects, the rival.
Sandbox games never overwrite the autosave.

### 9.5 Sound
Music crossfades by place and mood (home, bar, hotel, romance). Ambience is layered (fire, crowd, kitchen,
rain, wind, birds, night, river) and follows the scene, weather and hour. SFX for coins, pours, doors and UI.

---

## 10. Architecture

```
main.py                    entry: GL check, first-run asset build, --sim, --soft
game/
  data/balance.json        every number in the economy
  core/                    pure simulation (no Qt): state, serde, config, clock, business, people, scenes, game,
                           upkeep (mess, projects, decor), health (sickness, exposure), debug (sandbox)
  content/                 the writing: characters, story, hearts, dates, dialogue, events, rival, gazette, endings
  render3d/                the voxel renderer
    vox.py voxmesh.py      volumes, texel materials, visible-face meshing with baked AO
    props.py kit.py        75 voxel props; room shells, windows, doors, houses, ground, rivers
    scenes_biz.py          street (tiers 0–1), stall, shop, restaurant
    scenes_town.py         the Copper Kettle (+ shared table helper)
    scenes_world.py        market, archive, docks, riverside, hilltop, bistro, map
    scenes_home.py         room, cottage, porch
    scenedef.py            authoring API (put / light / spot / seat / walk / hotspot / movable), mesh cache
    surround.py            the land around each diorama (fine band + coarse ring, scatter, lamp glow)
    layout.py decor.py     movable furniture: quarter-turn transforms, fit checks, auto-placement; decor looks
    nav.py                 walkable floor grid, A*, string-pulling
    character.py rig.py    voxel people from `look` data; per-frame poses
    engine.py glsl.py      moderngl: shadow map, sky, lit HDR pass, bloom/rays/DOF/Orton/ACES/grade
    lighting.py            time of day + weather -> Lighting
    particles3d.py         dust, embers, steam, fireflies, petals, leaves, rain, snow, gold
    stage.py actor.py      the living scene: crowds, picking, focus camera, overlay
    canvas3d.py            GL widget and offscreen fallback; portraits.py: voxel portraits
  render/                  asset paths, time-of-day keyframes
  ui/                      PySide6 interface
  audio.py                 pygame-ce mixer
  sim.py                   strategy bots
tools/                     assetgen (UI skin, emotes, audio, bake dioramas), voxshot, voxservice, uishot
tests/                     ~425 tests
```

**Rendering a frame**: a 2048² shadow map from the sun or moon, a sky gradient with stars and a sun glow, then
the lit HDR pass. That pass applies hemispheric sky/ground ambient × baked AO, PCF shadows, 32 point lights
(flickering by tag), emission scaled by time-of-day layers, soft contact shadows under up to 40 people, water,
foliage sway, height mist, a hover tint and a dither dissolve; beyond the diorama's rectangle it fades into the
horizon haze and writes a blur weight into alpha. Then come quarter-resolution blur, two-level bloom, radial god
rays from the sun or a window, and the final pass (depth of field plus the surroundings blur, Orton glow, ACES,
temperature, saturation, contrast, vignette, chromatic aberration, grain, fades). The surroundings cost about 2 ms
a frame.

**Dioramas are code**: a builder carves and paints volumes, places props facing any of four directions, and
records lights, spots (with pose, height and requirements), customer seats, walk routes, hotspots (3D boxes)
and particle emitters. Props that depend on game state (upgrades, tiers, mess, projects, flags) become separate
gated meshes and nav footprints. Groups wrapped in `with b.movable(key, label):` become movable furniture: one
small mesh drawn with a model matrix, with its seats, spots, lights, hotspots and footprint moving with it. The
saved layout (`GameState.layouts`: place → key → [x, z, turns]) is applied when a place loads. The compiled meshes,
surroundings, movables, nav grids and metadata are cached in `assets/gen/vox2/`, keyed by a hash of the renderer
source.

**Scenes (dialogue) are data**: nested nodes (`say`, `narrate`, `choice`, `if`, `pick`, `effects`) played by one
interpreter for the UI, the bots and the tests alike.

---

## 11. Quality bar and tests
- **Content lint** plays every scene down every branch and checks every effect and condition.
- **Economy guard-rails**: ten bot strategies (balanced, grinder, workaholic, romantic, victoria, modest,
  friends, two_timer, lazy, debtor) play full games. They budget their energy, tidy, do projects and take a bed
  at the inn on wet nights (except the grinder, who burns out). Each must reach its expected ending, and none may
  break the economy.
- **Upkeep, health, decor, layout, sandbox**: mess grows and clears, projects stick, the inspector comes, early
  days drain you, wet nights make you sick and warm beds cure you, decor caps hold, movable transforms agree with
  their seats and boxes, every movable fits somewhere and can be moved, new decor finds a spot, old saves load,
  the sandbox reaches every tier.
- **Saves**: round trips, determinism.
- **Renderer**: every diorama renders at five hours × five weathers with no corrupted pixels or NaNs. Every
  spot, seat and path is on open floor. Picking hits people and hotspots. Every character builds in every
  expression. Portraits render.
- **UI**: a full day through the real interface, a three-week soak played by a bot, and a sandbox session that
  tidies, rearranges a table and buys decor without touching the autosave.

---

## 12. Roadmap

### Done
- [x] Simulation core: clocked days, 15-minute service ticks, queue and patience, satisfaction, golden meals,
      standing drift, decor, garnishing loans, staff with traits, weekly candidates
- [x] The Hearth ↔ pot duality, with diminishing social returns and a baseline decay
- [x] Five tiers, 15 fittings, three homes, 8 pieces of furniture, 10 gifts
- [x] Relationships: facets, tones, fatigue, moods, memories, schedules, promises, stages through marriage,
      jealousy and scandal, court pardon
- [x] Three romances with heart events and second chances; friend arcs; dates
- [x] Sebastian, five rival moves and the Founder's Cook-Off
- [x] Weather, seasons, climates, festivals, the Gazette, 26 events
- [x] Eight endings with slides and stats; retirement from day 50
- [x] Voxel renderer: 15 dioramas, 75 props, voxel people and portraits, moving sun and moon, shadows, lamps,
      water, foliage, particles, bloom, rays, DOF, Orton glow
- [x] Pathfinding crowds, picking, hover labels, focus camera, map marker
- [x] Balance bots, ~425 tests, screenshot tools
- [x] The world beyond the diorama: continued land, scattered town, haze and blur; interiors sit in their street
- [x] Keeping the place: mess sites that grow and show (weeds, litter, puddles, leaves, snow, cobwebs, spills, bins),
      the health inspector, ten visible one-off projects
- [x] A physical early game: energy that empties in a day, chores that cost energy
- [x] Sickness from wet and cold nights, the inn bed, the tonic, care from a partner
- [x] Movable furniture and 15 decor pieces: arrange every place, layouts saved per place
- [x] Sandbox / debug jumps to any stage with any stats (title screen and F10)

### Next
- [ ] **Hunger and meals**: eating from your own pot, skipped meals costing energy
- [ ] **Wear and breakdowns**: fittings that need servicing (the dishwasher jams, the stove flue cracks) instead of
      random mishaps
- [ ] **Wall decor**: paintings, shelves and lamps you hang on walls in arranging mode
- [ ] **Walk-ins**: the player and visitors walk in from the door on arrival instead of appearing on their spot
- [ ] **Expressions in the scene**: drive in-scene faces from the dialogue's current expression for the speaker
- [ ] **Staff animation**: staff carrying bowls between counter and tables during service
- [ ] **Interior day/night windows**: lamplit windows seen from inside; curtains drawn at night
- [ ] **Seasonal dressing**: snow on roofs and ground in winter, autumn-coloured trees, blossom in spring
- [ ] **More life on the map**: tiny walkers on the roads, boats on the river, lit windows by actual opening hours
- [ ] **Accessibility**: text size, reduced motion and effects presets, colour-blind-safe UI accents
- [ ] **Graphics presets**: a low preset (no shadows, half-res post) for older integrated GPUs; resolution scale
- [ ] **Controller support** and rebindable keys
- [ ] **Packaging**: a one-file build with baked dioramas for players without Python
