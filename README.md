# Infinite Pot

*Build a business. Build a life.*

Your grandmother left you a black iron pot that is never empty, and a note: **"Feed people. Don't count the bowls."**
You arrive in Oakhaven with sixty dollars and a borrowed handcart. Every hour you spend at the pot is an hour you
don't spend anywhere else. The game asks one question, over and over, in a hundred small ways: **when is enough, enough?**

A 2.5D life-and-business sim in isometric **voxel dioramas**. Every place in Oakhaven is a little cut-away model
built from voxels, and every voxel is a texel: plank grain, mortar lines, cobbles, grass blades and flowers are
painted voxel by voxel, so surfaces read as crisp pixel textures. The light is not pixel art at all: a real sun and
moon that sweep across the day and cast soft shadows (through windows, under awnings, beneath trees), dozens of
flickering lamps, candles and hearths, baked ambient occlusion, HDR bloom, god rays, rippling water that mirrors the
sky and the lamps, height mist, tilt-shift depth of field and a dreamy Orton glow. People, portraits, props and
places are all generated in code.

The full design (every system, its numbers, and what's next) is in **[ROADMAP.md](ROADMAP.md)**.

## Run it

```bash
python -m venv venv && venv\Scripts\activate      # or: source venv/bin/activate
pip install -r requirements.txt
python main.py               # play (needs OpenGL 3.3)
python main.py --soft        # render offscreen and blit (for drivers that can't host a GL widget)
python main.py --sim         # watch the balance bots play 120-day games
```

The UI skin and audio live in `assets/`; dioramas are built from code on first visit and cached as meshes in
`assets/gen/vox2/` (rebuilt automatically whenever their source changes).

```bash
python -m tools.assetgen.build                 # UI skin, ambience and every diorama
python -m tools.assetgen.build vox             # just bake the dioramas
python tools/voxshot.py tavern 21.5 out.png    # render one place at an hour (offscreen)
python tools/voxservice.py outdir              # each business tier mid-service
```

## Share it

```bash
python tools/ship.py        # -> dist/InfinitePot-1.0-win64.zip (about 120 MB)
```

Bakes every diorama, builds `InfinitePot.exe` with PyInstaller and zips it with the assets and a README.
Friends unzip it anywhere and double-click `InfinitePot.exe` (Windows 10/11, OpenGL 3.3). Saves go to
`%APPDATA%\Infinite Pot`; errors are logged to `%LOCALAPPDATA%\InfinitePot\log.txt`.
`InfinitePot.exe --selftest DIR` boots the game, starts a story and saves screenshots to DIR.

## How it plays

**The day is a clock, and your body keeps it.** Mornings you plan: set your opening and closing hours, your price,
staff, fittings, the bank.
Service runs in real time (pause / 1× / 2× / 4×): customers walk in, queue, sit, eat and pay; coins rise from the
tables; the pot sings when you're happy. After closing (and the chores — fittings like the dishwasher *buy back your
evening*), the town is yours until bedtime: the Copper Kettle, Market Row, the Hall of Records, the docks, Willow
Bridge, Lantern Hill. Every trip takes twenty minutes. Every conversation, date, drink or quiet evening costs time.
Early on, a day at the cart empties you, so you learn to close before you drop.

**Somebody has to serve.** While you work, jobs turn up in the place itself: a spill on one of the tables, crumbs
by a seat, dirty bowls piling on the counter, mud at the door when it rains, the bin overflowing. Each one costs you
custom (a sticky table loses its seats, no clean bowls slows the pot) until someone deals with it. Click it and do it
yourself (and while you're wiping a table, nobody's serving) or send one of your staff, who also pick jobs up on
their own when the queue is short. At closing, the washing-up and anything left wait for one *Clean up* button that
costs time and energy by how much there is; leave it and it's all still there in the morning, worse. At the cart
you do everything yourself; with staff it gets easier.

**The place needs keeping.** Your first pitch is overgrown and littered. Weeds creep back, rain leaves puddles,
autumn buries the lane in leaves and winter in snow; cobwebs come with a roof. Mess shows up in the scene and costs
you custom until you click it and deal with it. One-off
projects stay done: clear the verge, mend the old bench (three more seats), lay a gravel path, rig a tarp over
the cot, scrub the flagstones, fix the floorboards, wax the floors, hang curtains. Let a shop go filthy and the
health inspector comes calling.

**Sleep warm.** A night on the cot in the rain, the snow or the winter cold can give you a fever: two days of slow
hands, short breath and worse soup. A bed at the Copper Kettle for the night, a tarp, a real room, a quiet day
off, the herbalist's tonic or a partner who takes care of you will see you right.

**Make it yours.** Every fitting and piece of furniture that stands on the floor can be picked up, turned and put
down anywhere (press `E` at your business or at home), and fifteen decor pieces (plants, lanterns, benches, a
grandfather clock, an armchair, an easel...) arrive in the room for you to place. Seats, lamps and people's spots
move with the furniture, and every place remembers its layout.

**The duality is mechanical, not just thematic.**
- **Hearth** (your life) is fed by people, rest, kept promises and days off, and drained by overwork, loneliness and
  broken promises. **The Infinite Pot cooks with it**: a full heart makes food people cry over (golden meals, better
  standing); an empty one makes the soup thin and grey, and your business suffers.
- **Standing** drifts toward how happy you actually make people. Price gouging, long queues and tired cooking all
  pull it down.
- **Energy** limits how long you can work; sleeping on a cot, in a rented room or in your own cottage restores very
  different amounts.

**Five tiers**: pushcart → food cart → market stall → shop → The Hearth & Cauldron. Bigger means more customers,
higher prices — and rent, wages and upkeep that arrive every night whether anyone came or not.

**Friends drop by.** Now and then Clara, Sarah or Victoria turns up mid-service to lend a hand, each in her own way:
Clara wipes tables and sweeps, Sarah takes the queue and the washing-up, Victoria works the street and brings in the
barge crews. Dates are whole evenings: the place, two real conversations that don't repeat, and a goodnight that fits
how far you've come.

**People** have four facets (trust, comfort, spark, respect), moods, memories, schedules and needs. Every choice in
conversation has a *tone* (warm, witty, honest, ambitious, flirty, reserved) and each person hears tones differently —
and those reactions change as their stories change. Three romances (Clara the painter, Sarah the archivist, Victoria
the trade factor) each have five heart events, second chances, dates in their favourite places, a proposal and a
wedding; a cast of friends (Barnaby, Garrick, Lily, Martha, Toby — and Sebastian, eventually) have arcs of their own.
Make plans for an evening and you'd better close in time to keep them.

**Chef Sebastian** opens Bistro Gourmet when you hit the big time: ad blitzes, a gilded facade, a harpist, a price
war, poaching your staff, a smear campaign — and the Founder's Cook-Off, which is won less by your standing than by how
whole you are.

**Endings** (from day 50 you may hang up your apron): *The Quiet Life*, *The Respected Tycoon*, *A Full Table*,
*The Little Cart*, *Lonely Success*, *The Pot Still Simmers* — or the pot is taken, or your body makes the decision
for you.

**Places**: fifteen hand-built voxel dioramas, each set in the town around it (the lanes, fields, trees and
houses carry on past the edge, hazed and out of focus): your business at every tier (the handcart and kiosk on Lamp Street,
the market stall, the shop, the restaurant), the Copper Kettle, Market Row, the Hall of Records, Willowrun Docks,
Willow Bridge, Lantern Hill, Bistro Gourmet, your rented room, Willow Cottage (furnished piece by piece as you buy
it) and its porch, and a miniature model of the town that serves as the map.

**Controls**: mouse for everything; `Space`/`Enter` advance dialogue, `1–9` choose; during service `Space` pauses and
`1`/`2`/`3` set speed; `M` map, `J` journal, `B` business, `H` home, `E` arrange the space (then `R` / right-click /
wheel to turn, `Esc` to put back, `Enter` when done), `F10` sandbox, `Esc` menu, `F11` fullscreen.

**Sandbox (for testing)**: *Sandbox* on the title screen, or `F10` in game, jumps to any stage of the game with any
numbers: business tier, home, day, hour, weather, cash, energy, Hearth, standing, staff, sickness, a partner at any
stage, fittings, furniture, decor, mess, projects, the rival. Presets cover day one, the food cart, the stall, the
shop, the restaurant and a winter on the cot. Sandbox games never overwrite your autosave.

## Architecture

```
main.py                 entry point (GL capability check, first-run asset build)
game/
  data/balance.json     every number in the economy — the single source of truth
  core/                 pure simulation, no Qt: state, business, people, clock, scenes, game, serde,
                        upkeep (mess, projects, decor), health (sickness), debug (the sandbox)
  content/              the writing: characters, story beats, heart events, dates, dialogue, events,
                        the rival, the Gazette, endings
  render3d/             the voxel renderer:
    vox.py, voxmesh.py    voxel volumes, texel materials, face meshing with baked ambient occlusion
    props.py, kit.py      75 voxel props; room shells, windows, houses, ground slabs, rivers
    scenes_*.py           the 15 dioramas (business tiers, town, home, the map)
    surround.py           the land beyond each diorama, hazed and blurred
    layout.py, decor.py   movable furniture (transforms, fit checks, placement) and decor pieces
    character.py, rig.py  voxel people from each character's look, posed per frame (walk, sit, eat, stir)
    engine.py, glsl.py    moderngl pipeline: shadow map, lit HDR pass, sky, post-processing
    lighting.py           time of day and weather -> sun/moon, ambient, lamps, mist, grading
    stage.py, actor.py    the living scene: crowds, pathfinding (nav.py), picking, particles, overlay
    portraits.py          dialogue portraits rendered from the same voxel people
  render/               asset paths, time-of-day keyframes
  ui/                   PySide6 interface: HUD, context panel, dialogue box, modals, title, ending
  audio.py              music crossfades, SFX, layered ambience (pygame mixer)
  sim.py                strategy bots that play whole games (balance + regression)
tools/
  assetgen/             UI skin, icons, emotes, synthesized ambience; bakes dioramas
  voxshot.py, voxservice.py, uishot.py   render places / business tiers / drive the real UI to screenshots
tests/                  content lint, economy, relationships, flow, saves, playthroughs, renderer, UI
```

**Rendering**: each diorama is one static mesh of visible voxel faces with per-vertex ambient occlusion, plus
"gated" meshes for things that come and go (upgrades, mess, projects, the lamplit windows that fade in at dusk),
movable furniture drawn with its own transform, and a coarse ring of land around it that the shader hazes and the
post pass blurs. Interiors
have invisible walls and roofs that still cast shadows, so daylight only enters through the windows. A frame renders
a 2048² sun/moon shadow map, then a lit HDR pass (hemispheric sky/ground ambient, PCF shadows, 32 point lights,
emission, soft contact shadows under people, water with fresnel sky reflection and lamp glints, foliage that sways in
the wind, height mist), then bloom, god rays, tilt-shift depth of field, the Orton glow, ACES tonemapping and grading.
People are posed voxel rigs; particles (dust, embers, steam, fireflies, petals, rain, snow, gold) are tiny voxels.

**Scenes are data**: `content/` writes dialogue as nested nodes (`say`, `narrate`, `choice`, `if`, `effects`) that a
tiny interpreter (`core/scenes.py`) plays — the same way for the UI, the bots and the tests.

## Tests

```bash
python -m pytest            # ~425 tests, ~35 s
```

Includes a content linter that plays every scene down every branch, balance guard-rails driven by bot playthroughs
(each strategy must reach its ending; no strategy may break the economy), save/load and determinism checks, headless
rendering of every diorama at every hour and weather (checked for corrupted pixels), layout checks that nobody stands
inside the furniture, picking, voxel portraits, upkeep, sickness, decor and furniture layouts (every movable piece
fits somewhere and can be moved), the sandbox, and UI tests that play three weeks and a sandbox session through the
interface.
