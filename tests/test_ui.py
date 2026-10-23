"""Rendering and interface, headless (software canvas, offscreen Qt)."""
import os

import pytest

from game.render import assets


SCENES = ["street", "stall", "shop", "restaurant", "tavern", "market", "archive", "docks", "riverside", "hilltop",
          "bistro", "room", "cottage", "porch", "map"]


def test_generated_ui_assets_present():
    for name in ("panel_dark", "panel_paper", "button_normal", "meter"):
        assert os.path.exists(assets.path("ui", name + ".png"))
    for e in ("heart", "coin", "angry", "note", "sparkle", "music"):
        assert os.path.exists(assets.path("ui", "emotes", e + ".png"))


def _gl():
    try:
        import moderngl
        return moderngl.create_standalone_context(require=330)
    except Exception:
        return None


@pytest.fixture(scope="module")
def glctx():
    ctx = _gl()
    if ctx is None:
        pytest.skip("no OpenGL 3.3 available")
    return ctx


def test_every_person_builds_in_every_mood():
    from game.content import characters as C
    from game.render3d.character import EXPRESSIONS, body_for
    from game.render3d.rig import pose
    keys = list(C.CHARACTERS) + [f"player_{i}" for i in range(len(C.PLAYER_LOOKS))] + [f"folk_{i}" for i in range(C.TOWNSFOLK_COUNT)]
    for k in keys:
        for e in EXPRESSIONS:
            b = body_for(k, e)
            assert {"head", "torso", "arm_l", "arm_r", "leg_l", "leg_r"} <= set(b.parts)
            assert b.parts["head"].vol.solid.any()
        mats = pose(body_for(k), pos=(10, 4, 10), facing=1.0, sit=True, eat=0.5, walk=0.3, moving=True)
        assert all(m.shape == (4, 4) for m in mats.values())


@pytest.mark.parametrize("sid", SCENES)
def test_diorama_layout_is_sound(sid):
    """Spots, seats and paths sit inside the diorama, on open floor (nobody spawns inside a table)."""
    from game.render3d import scenedef
    scenedef._register()
    b = scenedef.BUILDERS[sid]()
    m = b.meta
    # Furniture that can be moved brings its seats and spots along: check them where they start.
    from game.render3d import layout
    m = dict(m, seats=list(m["seats"]), spots={k: list(v) for k, v in m["spots"].items()})
    for i, rec in enumerate(b.movables):
        info = b._finish_movable(rec, i)["info"]
        w = layout.placed(info, layout.default_pos(info))
        m["seats"] += w["seats"]
        for n, lst in w["spots"].items():
            m["spots"].setdefault(n, []).extend(lst)
    sx, sy, sz = m["size"]
    g = m["ground"]
    solid = b.vol.solid & ((b.vol.flags & 1) == 0)
    for name, lst in m["spots"].items():
        for sp in lst:
            x, z, ang, pose_ = sp[:4]
            yoff = int(sp[4]) if len(sp) > 4 else 0
            assert 0 <= x < sx and 0 <= z < sz, (sid, name)
            if sid == "map":
                continue
            lo = g + yoff + (7 if pose_ == "sit" else 1)
            col = solid[int(x), lo:g + 15, int(z)]
            assert not col.any(), f"{sid}: spot {name} at {(x, z)} is inside something"
    for s in m["seats"]:
        assert 0 <= s["x"] < sx and 0 <= s["z"] < sz
        assert not solid[int(s["x"]), g + 7:g + 15, int(s["z"])].any(), f"{sid}: seat {s} is blocked"
    for name, pts in m["walk"].items():
        for (x, z) in pts:
            assert 0 <= x < sx and 0 <= z < sz, (sid, name)
    if sid in ("street", "stall", "shop", "restaurant"):
        assert m["spots"].get("cook") and m["walk"].get("queue") and m["seats"]
        assert any(h.get("action") == "pot" for h in m["hotspots"])
    if sid not in ("map",):
        assert m["spots"].get("arrive") or sid == "tavern"
    if sid == "map":
        assert {h["action"] for h in m["hotspots"]} >= {f"travel:{p}" for p in ("home", "tavern", "market", "archive", "docks",
                                                                                 "riverside", "hilltop", "shop", "bistro")}


@pytest.mark.parametrize("sid", SCENES)
def test_scene_renders_at_all_hours(qapp, glctx, sid):
    import numpy as np
    from game.render3d.engine import VoxelRenderer
    from game.render3d.stage import Stage
    with glctx:
        r = VoxelRenderer(glctx)
        st = Stage()
        st.set_scene(sid, lambda q: True)
        for sp in (st.spots("arrive") or [])[:1]:
            st.place("player_0", sp)
        W, H = 320, 180
        tex = glctx.texture((W, H), 4)
        fbo = glctx.framebuffer(color_attachments=[tex])
        for minute, weather in ((6 * 60, "Clear"), (12 * 60, "Rain"), (18 * 60 + 40, "Snow"), (23 * 60, "Fog"), (2 * 60, "Storm")):
            st.set_clock(minute, 10, weather)
            for _ in range(3):
                st.frame(0.05)
                st.render(r, fbo, (0, 0, W, H), 0.05)
            px = np.frombuffer(fbo.read(components=3), dtype=np.uint8).reshape(H, W, 3).astype(int)
            assert px.std() > 6, f"{sid} at {minute}: flat image"
            magenta = ((px[..., 0] > 200) & (px[..., 1] < 40) & (px[..., 2] > 200)).mean()
            assert magenta < 0.01, f"{sid} at {minute}: corrupted image"
            hdr = np.frombuffer(r.hdr.read(), dtype=np.float16)
            assert np.isfinite(hdr).all(), f"{sid} at {minute}: NaN/inf in the lit pass"


def test_crowd_follows_service_ticks(qapp):
    from game.render3d.stage import Stage
    sv = Stage()
    sv.set_scene("shop", lambda r: True)
    sv.service_event(arrivals=5, served=3, left=1, revenue=30, tips=3, golden=True)
    assert len(sv.customers) >= 3
    for _ in range(600):
        sv.frame(0.05)
    assert len(sv.customers) <= 5


def test_gated_props_follow_the_game(qapp):
    from game.render3d.stage import Stage
    sv = Stage()
    sv.set_scene("street", lambda r: r.get("tier") == [0, 0] or r.get("tier") == [0, 1])
    assert sv.pot_pos() is not None
    seats_t0 = len(sv.seats())
    sv.set_scene("street", lambda r: r.get("tier") in ([1, 1], [0, 1]) or r.get("upgrade") == "stools")
    assert len(sv.seats()) > seats_t0


def test_voxel_portraits(qapp, glctx):
    from game.render3d.portraits import portrait
    for k in ("clara", "garrick", "player_2", "folk_5"):
        img = portrait(k, "happy", 96)
        assert not img.isNull() and img.width() == 96
        # Something was drawn, and the corners stay transparent.
        assert img.pixelColor(48, 48).alpha() > 0
        assert img.pixelColor(1, 1).alpha() == 0


def test_picking_people_and_hotspots(qapp, glctx):
    from game.render3d.engine import VoxelRenderer, project
    from game.render3d.stage import Stage
    with glctx:
        r = VoxelRenderer(glctx)
        st = Stage()
        st.set_scene("market", lambda q: True)
        a = st.place("clara", st.spots("stallkeeper")[0], aid="clara", name="Clara", clickable=True)
        tex = glctx.texture((320, 180), 4)
        fbo = glctx.framebuffer(color_attachments=[tex])
        st.frame(0.05)
        st.render(r, fbo, (0, 0, 320, 180), 0.05)
        nx, ny, _ = project(st.last_vp, (a.x, st.ground + 9, a.y))
        got, _ = st.pick(nx * 0.5 + 0.5, 0.5 - ny * 0.5)
        assert got is a
        hs = next(h for h in st.meta["hotspots"] if h["id"] == "gift_stall")
        x0, y0, z0, x1, y1, z1 = hs["box"]
        nx, ny, _ = project(st.last_vp, ((x0 + x1) / 2, y1 - 1, (z0 + z1) / 2))
        _, h = st.pick(nx * 0.5 + 0.5, 0.5 - ny * 0.5)
        assert h is not None


def ui_window(qapp):
    from game.ui.main_window import MainWindow
    win = MainWindow(use_gl=False)
    win.resize(1280, 720)
    win.show()
    qapp.processEvents()
    return win


def play_dialogue(gs, choice=0):
    guard = 0
    while gs.dialogue.active and guard < 400:
        guard += 1
        b = gs.dialogue.beat
        if b and b.kind == "choice":
            en = [c for c in b.choices if c.enabled]
            gs.dialogue.choose(en[choice % len(en)].index)
        else:
            gs.dialogue.shown_chars = 1e9
            gs.dialogue.click()


def settle(gs):
    for _ in range(30):
        play_dialogue(gs)
        if gs.modal.modal is not None:
            if gs.night_report is not None and gs.modal.modal.__class__.__name__ == "NightModal":
                return
            gs.modal.close_modal()
        if gs.game.scene_queue:
            gs.play_scenes()
        elif not gs.dialogue.active:
            return


def test_new_game_day_cycle_through_ui(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr("game.ui.main_window.data_dir", lambda: str(tmp_path))
    os.makedirs(tmp_path / "saves", exist_ok=True)
    win = ui_window(qapp)
    win.start_new("Tess", 2, "she")
    gs = win.game_screen
    settle(gs)
    g = gs.game
    assert g.phase == "morning"
    gs.start_day("work")
    settle(gs)
    while g.phase == "service":
        gs.skip_service()
        settle(gs)
    assert g.phase == "free"
    gs.open_map()
    gs.travel("market")
    settle(gs)
    for cid in g.people_here():
        gs.open_person(cid)
        gs.person_action(cid, "talk")
        settle(gs)
    for name in ("business", "home", "journal", "gifts"):
        gs.open_modal(name)
        qapp.processEvents()
        gs.close_modal()
    gs.go_home_and_sleep()
    assert gs.night_report is not None
    gs.after_night()
    settle(gs)
    assert g.day == 2 and g.phase == "morning"
    assert win.has_autosave()
    loaded = win.load_from(0)
    assert loaded.day == 2
    win.close()


def test_ui_soak_with_a_bot(qapp, tmp_path, monkeypatch):
    """A strategy bot plays three weeks through the interface itself."""
    monkeypatch.setattr("game.ui.main_window.data_dir", lambda: str(tmp_path))
    os.makedirs(tmp_path / "saves", exist_ok=True)
    from game.core import people
    from game.sim import STRATEGIES, Bot
    win = ui_window(qapp)
    win.start_new("Bot", 0, "they")
    gs = win.game_screen
    bot = Bot(STRATEGIES["balanced"], 0)
    bot.g = gs.game
    g = gs.game
    for _ in range(21):
        settle(gs)
        if g.phase == "ended":
            break
        bot.manage()
        gs.refresh()
        settle(gs)
        if gs.side.sliders:
            # Like a sensible player: close before you drop.
            o = gs.side.sliders["open"].value
            gs.side.sliders["close"].set_value(min(gs.side.sliders["close"].value, o + bot.affordable_hours()))
        gs.start_day("work" if g.day % 7 else "off")
        settle(gs)
        while g.phase == "service":
            gs.skip_service()
            settle(gs)
        # Evening: go where the romance target is and talk, through the UI.
        cid = "clara"
        loc = people.where_is(g.s, cid)
        if loc and loc != g.location and g.can_travel(loc)[0]:
            gs.travel(loc)
            settle(gs)
        if cid in g.people_here():
            gs.person_action(cid, "talk")
            settle(gs)
        gs.go_home_and_sleep()
        if gs.night_report is not None:
            gs.after_night()
        settle(gs)
        qapp.processEvents()
    assert g.day >= 15
    assert people.bond(g.s, "clara").met
    win.close()


def test_ending_screen_plays_out(qapp):
    from game.core.game import Game
    win = ui_window(qapp)
    g = Game(seed=5)
    g.s.ending = "quiet_life"
    g.s.world.phase = "ended"
    win.show_ending(g)
    es = win.ending_screen
    for _ in range(200):
        es.advance()
        if es.done:
            break
    assert es.done
    win.show_title()
    win.close()


def test_sandbox_upkeep_and_arranging_through_the_ui(qapp, tmp_path, monkeypatch):
    """Jump into the sandbox from the title, tidy, rearrange a table, buy decor; nothing touches the autosave."""
    from PySide6.QtCore import Qt
    monkeypatch.setattr("game.ui.main_window.data_dir", lambda: str(tmp_path))
    os.makedirs(tmp_path / "saves", exist_ok=True)
    win = ui_window(qapp)
    win.open_sandbox()
    qapp.processEvents()
    assert win.game_screen.modal.modal.__class__.__name__ == "DebugModal"
    win.start_sandbox({"tier": 3, "housing": "cottage", "phase": "free", "location": "shop", "hour": 19.0, "mess": "messy"})
    gs = win.game_screen
    settle(gs)
    g = gs.game
    assert g.s.business.tier == 3 and gs.scene_id == "shop"
    # One button cleans everything that's dirty.
    assert any(a.aid == "cleanup" for a in g.upkeep_actions())
    gs.upkeep_action("cleanup")
    assert not [a for a in g.upkeep_actions() if a.aid == "cleanup"]
    # Rearrange: pick a table up, carry it somewhere it fits, set it down.
    gs.start_arrange()
    assert gs.arranging and gs.side.mode == "arrange"
    sv = gs.sv
    sv.arrange_pick("table0")
    spot = None
    for x in range(10, 90, 4):
        for z in range(30, 80, 4):
            if sv._fits("table0", [x, z, 0]):
                spot = [x, z, 0]
                break
        if spot:
            break
    assert spot
    sv.arrange["pos"], sv.arrange["valid"] = spot, True
    gs._canvas_click(0.5, 0.5, Qt.LeftButton)
    assert g.s.layouts["shop"]["table0"] == [float(spot[0]), float(spot[1]), 0.0]
    gs.end_arrange()
    assert not gs.arranging
    # Decor arrives in the room.
    g.s.player.cash = 1000
    g.buy_decor("fern", "shop")
    gs.after_change()
    assert any(p["key"] == "decor:fern#1" for p in sv.placed)
    # The sandbox never writes the autosave.
    win.autosave(g)
    assert not win.has_autosave()
    win.close()


def test_portraits_are_opaque_and_framed(qapp):
    """Portraits must be solid (the main shader's blur-weight alpha once leaked into them) with headroom."""
    import numpy as np
    from game.render3d.portraits import _CACHE, portrait
    _CACHE.clear()
    for key in ("garrick", "sebastian", "player_2"):
        img = portrait(key, "neutral", 256).convertToFormat(portrait(key).Format.Format_RGBA8888)
        a = np.frombuffer(img.constBits(), dtype=np.uint8, count=img.sizeInBytes()).reshape(256, 256, 4)[..., 3]
        body = a > 8
        assert body.mean() > 0.2, key
        assert (a[body] > 250).mean() > 0.97, f"{key}: see-through portrait"
        rows = np.nonzero(body.any(axis=1))[0]
        assert rows[0] >= 4, f"{key}: head cut off at the top"


def test_portraits_survive_the_offscreen_stage(qapp, tmp_path, monkeypatch):
    """Rendering portraits must not leave their GL context current under the game view (it scrambled both)."""
    import numpy as np
    from game.render3d.portraits import _CACHE, portrait
    monkeypatch.setattr("game.ui.main_window.data_dir", lambda: str(tmp_path))
    os.makedirs(tmp_path / "saves", exist_ok=True)
    win = ui_window(qapp)
    win.start_sandbox({"phase": "free", "location": "tavern", "hour": 15})
    for _ in range(3):
        qapp.processEvents()
        win.canvas.repaint()
    _CACHE.clear()
    first = portrait("barnaby", "neutral", 128)
    img = win.canvas.render_image(320, 180, 0.03)
    assert img is not None
    px = np.frombuffer(img.constBits(), dtype=np.uint8, count=img.sizeInBytes()).reshape(180, 320, 4)
    assert px[..., :3].std() > 6, "the stage went blank after a portrait was drawn"
    _CACHE.clear()
    again = portrait("barnaby", "neutral", 128)
    a = np.frombuffer(first.constBits(), dtype=np.uint8, count=first.sizeInBytes())
    b = np.frombuffer(again.constBits(), dtype=np.uint8, count=again.sizeInBytes())
    assert np.abs(a.astype(int) - b.astype(int)).mean() < 2, "portrait changed after the stage rendered"
    win.close()
