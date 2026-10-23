"""GameScreen: the conductor between the simulation, the world and the UI."""
from __future__ import annotations

import math
import random
import time
from typing import TYPE_CHECKING, Callable, Optional

from PySide6.QtCore import QObject, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QWidget

from .. import audio
from ..core import business as biz
from ..core import clock, config, people, upkeep
from ..core.game import LOCATIONS, Game
from ..core.scenes import ScenePlayer
from ..content import characters as chars
from ..render3d.actor import Actor
from . import theme
from .dialogue_box import DialogueBox
from .hud import TopBar
from .debug_panel import DebugModal
from .modals import (BusinessModal, ConfirmModal, DecorModal, GazetteModal, GiftPickModal, GiftShopModal, HomeModal,
                     JournalModal, ModalHost, NightModal, PauseModal, PlansModal)
from .panels import SidePanel
from .skin import SKIN
from .widgets import UI, body_font, title_font

if TYPE_CHECKING:
    from .main_window import MainWindow

BIZ_SCENE = {0: "street", 1: "street", 2: "stall", 3: "shop", 4: "restaurant"}
SPEED_INTERVAL = {0: 0.0, 1: 3.2, 2: 1.6, 3: 0.55}

PREFERRED_SPOT = {
    ("garrick", "tavern"): ["keeper"], ("clara", "market"): ["stallkeeper"], ("sarah", "archive"): ["desk"],
    ("victoria", "docks"): ["desk"], ("barnaby", "riverside"): ["fishing", "bench"], ("clara", "riverside"): ["easel", "bench"],
    ("sarah", "hilltop"): ["crest", "blanket"], ("sebastian", "bistro"): ["chef"], ("lily", "market"): ["browse"],
    ("martha", "market"): ["browse"], ("victoria", "market"): ["browse"], ("sarah", "market"): ["browse"],
}


class Toasts(QWidget):
    """Notifications that slide in under the HUD and fade away."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.items: list[dict] = []
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)
        self._last = time.perf_counter()

    def push(self, text: str, kind: str = "info", icon: str = "") -> None:
        icon = icon or {"good": "check", "bad": "warning", "love": "heart", "golden": "sparkle", "story": "quill"}.get(kind, "sparkle")
        self.items.append({"text": text, "kind": kind, "icon": icon, "t": 0.0, "ttl": 4.5 + len(text) / 40})
        self.items = self.items[-3:]
        if kind == "golden":
            audio.sfx("sparkle", 0.6)
        elif kind == "love":
            audio.sfx("chime", 0.5)
        elif kind in ("good", "story"):
            audio.sfx("notify", 0.5)

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.25, now - self._last)
        self._last = now
        for it in self.items:
            it["t"] += dt
        self.items = [it for it in self.items if it["t"] < it["ttl"]]
        self.update()

    def paintEvent(self, ev) -> None:
        if not self.items:
            return
        p = QPainter(self)
        f = body_font(22)
        p.setFont(f)
        fm = QFontMetrics(f)
        y = 0
        isz = SKIN.icon_size()
        for it in self.items:
            t, ttl = it["t"], it["ttl"]
            a = min(1.0, t * 4) * min(1.0, (ttl - t) * 2)
            maxw = self.width()
            text_w = maxw - isz - UI.px(40)
            br = fm.boundingRect(QRect(0, 0, text_w, 1000), Qt.TextWordWrap, it["text"])
            h = max(isz, br.height()) + UI.px(16)
            slide = (1 - min(1.0, t * 5)) * UI.px(40)
            r = QRect(int(slide), y, maxw, h)
            p.setOpacity(a)
            SKIN.nine(p, r, "panel_dark", 7, scale=max(1, SKIN.scale - 1))
            SKIN.draw_icon(p, it["icon"], r.left() + UI.px(12), r.top() + (h - isz) / 2, isz)
            col = {"good": theme.GOOD, "bad": theme.BAD, "love": theme.LOVE, "golden": theme.GOLD}.get(it["kind"], theme.CREAM)
            p.setPen(col)
            p.drawText(QRect(r.left() + isz + UI.px(22), r.top() + UI.px(8), text_w, h - UI.px(16)), Qt.TextWordWrap | Qt.AlignVCenter,
                       it["text"])
            y += h + UI.px(6)
        p.end()


class DayCard(QWidget):
    """'Day 12 · Tuesday' title that drifts across the dawn."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.t = 99.0
        self.title = ""
        self.sub = ""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def play(self, title: str, sub: str) -> None:
        self.title, self.sub, self.t = title, sub, 0.0
        self._t0 = time.perf_counter()
        self.show()
        self.raise_()
        self.timer.start(30)

    def stop(self) -> None:
        self.t = 99.0
        self.timer.stop()
        self.hide()

    def _tick(self) -> None:
        # Real time, not timer ticks: a busy frame must not stretch the card out.
        self.t = time.perf_counter() - getattr(self, "_t0", time.perf_counter())
        if self.t > 3.6:
            self.timer.stop()
            self.hide()
        self.update()

    def paintEvent(self, ev) -> None:
        if self.t > 3.6:
            return
        a = min(1.0, self.t * 2.0) * min(1.0, (3.6 - self.t) * 1.5)
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setOpacity(a)
        rise = int((1 - min(1, self.t)) * UI.px(10))
        # A dark band behind the card, so it reads over any scene (and doesn't look doubled as it fades).
        band = QRect(0, self.height() // 2 - UI.px(84) + rise, self.width(), UI.px(150))
        p.fillRect(band, QColor(14, 9, 13, 170))
        p.fillRect(QRect(band.left(), band.top(), band.width(), UI.px(2)), QColor(208, 160, 80, 160))
        p.fillRect(QRect(band.left(), band.bottom() - UI.px(1), band.width(), UI.px(2)), QColor(208, 160, 80, 160))
        f = title_font(32)
        p.setFont(f)
        r = QRect(0, self.height() // 2 - UI.px(74) + rise, self.width(), UI.px(74))
        p.setPen(QColor(255, 222, 160))
        p.drawText(r, Qt.AlignCenter, self.title)
        p.setFont(body_font(34))
        r2 = QRect(0, self.height() // 2 + rise, self.width(), UI.px(56))
        p.setPen(theme.CREAM)
        p.drawText(r2, Qt.AlignCenter, self.sub)
        p.end()


class GameScreen(QObject):
    def __init__(self, win: "MainWindow") -> None:
        super().__init__(win)
        self.win = win
        self.canvas = win.canvas
        self.sv = win.sv
        self.game: Optional[Game] = None
        self.hud = TopBar(self.canvas)
        self.side = SidePanel(self)
        self.side.setParent(self.canvas)
        self.dialogue = DialogueBox(self.canvas)
        self.toasts = Toasts(self.canvas)
        self.daycard = DayCard(self.canvas)
        self.modal = ModalHost(self.canvas)
        self.modal.closed.connect(self._modal_closed)
        self.hud.open_journal.connect(lambda: self.open_modal("journal"))
        self.hud.open_menu.connect(self.open_pause)
        self.hud.speed_changed.connect(self.set_speed)
        self.dialogue.finished.connect(self._dialogue_done)
        self.speed = 1
        self.acc = 0.0
        self.disp_minute = 0.0
        self.tick_from = 0.0
        self.scene_id = ""
        self.map_open = False
        self.person: Optional[str] = None
        self.night_report = None
        self.backdrop_restore: Optional[str] = None
        self.after_dialogue: list[Callable[[], None]] = []
        self.visible = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._frame)
        self._last = time.perf_counter()
        self.canvas.clicked.connect(self._canvas_click)
        self.canvas.hovered.connect(self._canvas_hover)
        if hasattr(self.canvas, "wheeled"):
            self.canvas.wheeled.connect(self._canvas_wheel)
        self.arranging = False
        self.sv.layout_get = self._layout_get
        self.sv.layout_set = self._layout_set
        self.sv.decor_get = self._decor_get
        self.sv.jobs_get = self._jobs_get
        self.hide()

    # ================================================================ lifecycle
    def show(self) -> None:
        self.visible = True
        for w in (self.hud, self.side, self.toasts, self.dialogue):
            w.show()
        self.layout()
        self.timer.start(16)

    def hide(self) -> None:
        self.visible = False
        for w in (self.hud, self.side, self.dialogue, self.toasts, self.daycard, self.modal):
            w.hide()
        self.timer.stop()
        self.canvas.stage = None

    def begin(self, game: Game, fresh: bool) -> None:
        self.game = game
        self.map_open = False
        self.person = None
        self.speed = 1
        self.disp_minute = game.minute
        self.scene_id = ""
        self.show()
        self.refresh()
        self.daycard.play(f"Day {game.day}", clock.date_label(game.day))
        QTimer.singleShot(400 if fresh else 200, self.play_scenes)

    def layout(self) -> None:
        from PySide6.QtCore import QRect
        W, H = self.canvas.width(), self.canvas.height()
        UI.set_height(H)
        hud_h = UI.px(62)
        gap = UI.px(8)
        self.hud.setGeometry(gap, UI.px(6), W - 2 * gap, hud_h)
        self.hud.relayout()
        side_w = int(min(W * 0.31, UI.px(480)))
        top = hud_h + UI.px(12)
        self.side.setGeometry(W - side_w - gap, top, side_w, H - top - gap)
        self.side.update_margins()
        # The stage: the scene at a true 16:9, left of the panel, under the HUD.
        avail_w = W - side_w - 3 * gap
        min_dlg = UI.px(200)
        sw = avail_w
        sh = int(sw * 9 / 16)
        if top + sh + min_dlg + gap > H:
            sh = H - top - min_dlg - gap
            sw = int(sh * 16 / 9)
        sx = gap + (avail_w - sw) // 2
        stage = QRect(sx, top, sw, sh)
        self.canvas.stage = stage
        dlg_top = stage.bottom() + gap - UI.px(36)
        self.dialogue.setGeometry(gap, dlg_top, avail_w, H - dlg_top - gap)
        self.dialogue.show()
        tw = int(min(sw * 0.42, UI.px(500)))
        # Top-right of the view: the map's places and most scenes' action sit left and centre.
        self.toasts.setGeometry(stage.right() - tw - UI.px(10), stage.y() + UI.px(10), tw, int(sh * 0.7))
        self.daycard.setGeometry(stage)
        self.modal.relayout()

    # ================================================================ helpers
    def toast(self, text: str, kind: str = "info", icon: str = "") -> None:
        self.toasts.push(text, kind, icon)

    def hud_refresh(self) -> None:
        if self.game:
            self.hud.update_from(self.game, self.disp_minute)

    # ---------------------------------------------------------------- furniture & decor for the stage
    def _layout_get(self, sid: str) -> dict:
        return self.game.s.layouts.get(sid, {}) if self.game else {}

    def _layout_set(self, sid: str, key: str, pos: list) -> None:
        if self.game:
            self.game.set_layout(sid, key, pos)

    def _decor_get(self, sid: str) -> list:
        g = self.game
        if not g:
            return []
        s = g.s
        if sid in BIZ_SCENE.values() and sid == BIZ_SCENE[s.business.tier]:
            items = s.business.decor_items
        elif sid in ("room", "cottage") and sid == {"room": "room", "cottage": "cottage"}.get(s.player.housing):
            items = s.player.decor_items
        else:
            return []
        out = []
        for inst in items:
            did = inst.split("#")[0]
            try:
                name = config.decor(did)["name"]
            except KeyError:
                continue
            out.append((inst, did, name))
        return out

    def _jobs_get(self) -> list:
        g = self.game
        if not g or self.map_open or self.scene_id != BIZ_SCENE.get(g.s.business.tier):
            return []
        from ..core import jobs as J
        return [{"uid": j.uid, "kind": j.kind, "anchor": j.anchor, "slot": j.slot, "sev": j.sev, "who": j.who,
                 "label": J.label(j)} for j in g.s.business.jobs]

    def handle_job(self, uid: int) -> None:
        """Click on a mess: during service choose who deals with it; otherwise do it yourself."""
        g = self.game
        if g.phase == "service":
            opts = g.job_options(uid)
            if not opts:
                return
            from PySide6.QtGui import QCursor
            from PySide6.QtWidgets import QMenu
            menu = QMenu(self.canvas)
            menu.setStyleSheet(
                "QMenu { background: rgb(30,20,26); color: rgb(250,240,220); border: 2px solid rgb(176,128,64);"
                f" font-family: '{theme.family('body')}'; font-size: {UI.px(22)}px; padding: 4px; }}"
                "QMenu::item { padding: 6px 18px; } QMenu::item:selected { background: rgb(150,90,50); }"
                "QMenu::item:disabled { color: rgb(130,110,100); }")
            acts = {}
            for who, text, ok, why in opts:
                a = menu.addAction(text if ok else f"{text} — {why}")
                a.setEnabled(ok)
                acts[a] = who
            menu.addSeparator()
            menu.addAction("Leave it for now")
            chosen = menu.exec(QCursor.pos())
            if chosen in acts:
                self.assign_job(uid, acts[chosen])
            return
        self.assign_job(uid, "player")

    def assign_job(self, uid: int, who: str) -> None:
        g = self.game
        try:
            out = g.assign_job(uid, who)
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        audio.sfx("page", 0.4)
        self.toast("  ·  ".join(out), "good", "broom")
        if g.phase == "service":
            self.sv.update_jobs()
            self.side.update_service(g)
            self.hud_refresh()
        else:
            self.refresh()

    def req(self, r: dict) -> bool:
        s = self.game.s
        for k, v in r.items():
            if k == "mess" and s.business.mess.get(v, 0.0) < config.section("upkeep")["threshold"]:
                return False
            if k == "project" and v not in s.business.projects:
                return False
            if k == "not_project" and v in s.business.projects:
                return False
            if k == "tier" and not (v[0] <= s.business.tier <= v[1]):
                return False
            if k == "upgrade" and v not in s.business.upgrades:
                return False
            if k == "furniture" and v not in s.player.furniture:
                return False
            if k == "not_furniture" and v in s.player.furniture:
                return False
            if k == "housing" and s.player.housing != v:
                return False
            if k == "flag" and v not in s.flags:
                return False
        return True

    def scene_for(self, loc: str) -> str:
        s = self.game.s
        if loc == "shop":
            return BIZ_SCENE[s.business.tier]
        if loc == "home":
            return {"cot": BIZ_SCENE[s.business.tier], "room": "room", "cottage": "cottage"}[s.player.housing]
        return loc

    # ================================================================ refresh
    def refresh(self) -> None:
        g = self.game
        if not g:
            return
        if g.phase == "ended":
            self.win.show_ending(g)
            return
        self.person = None
        if self.arranging and (g.phase not in ("morning", "free") or self.map_open):
            self.end_arrange()
        sid = "map" if self.map_open else self.scene_for(g.location)
        if sid != self.scene_id:
            self._set_scene(sid)
        else:
            self.sv.compose()
            self._populate()
        self.sv._job_home = {}
        self.sv.update_jobs()
        if self.arranging:
            self.side.show_arrange(g)
            self.side.update_margins()
            self.hud_refresh()
            return
        self.sv.marker = f"marker_{g.location}" if self.map_open else None
        if self.map_open:
            self.side.show_map(g)
        elif g.phase == "morning":
            self.side.show_morning(g)
        elif g.phase == "service":
            self.side.show_service(g)
        else:
            self.side.show_location(g)
        self.side.update_margins()
        if g.phase != "service":
            self.disp_minute = g.minute
        self.hud.show_speeds(g.phase == "service", self.speed)
        self.hud_refresh()
        self.dialogue.idle_text, self.dialogue.idle_icon = self.hint()
        self.dialogue.update()
        while g.toasts:
            t = g.toasts.popleft()
            self.toast(t["text"], t["kind"], t["icon"])
        self._audio_for_scene()

    def after_change(self) -> None:
        """Something changed through a modal: refresh state but keep the modal open."""
        self.hud_refresh()
        self.sv.compose()
        if self.modal.modal is not None:
            m = self.modal.modal
            if isinstance(m, BusinessModal):
                self.open_modal("business", tab=m.tabs.index)
            elif isinstance(m, HomeModal):
                self.open_modal("home")
            elif isinstance(m, GiftShopModal):
                self.open_modal("gifts")
            elif isinstance(m, DecorModal):
                self.open_modal("decor", tab=m.tabs.index)
            elif isinstance(m, DebugModal):
                self.open_modal("debug")
        while self.game.toasts:
            t = self.game.toasts.popleft()
            self.toast(t["text"], t["kind"], t["icon"])
        self._populate()
        if self.game.scene_queue and not self.modal.modal:
            self.play_scenes()

    def _set_scene(self, sid: str) -> None:
        self.scene_id = sid
        self.sv.set_scene(sid, self.req)
        self.sv.set_clock(self.disp_minute, self.game.day, self.game.s.world.weather)
        self._populate()

    # ================================================================ inner voice
    def hint(self) -> tuple[str, str]:
        """A quiet line in the dialogue strip: what you notice, what you could do."""
        g = self.game
        s = g.s
        rng = random.Random(g.day * 97 + int(g.minute // 30))
        if self.map_open:
            return ("Every trip across town takes twenty minutes. The people you know keep their own rhythms; "
                    "a week of evenings will teach you where to find them.", "map")
        if g.phase == "morning":
            appts = [a for a in s.appointments if a.status == "pending" and a.day == g.day]
            if appts:
                a = appts[0]
                return (f"Today you promised {chars.get(a.cid).name}: {LOCATIONS[a.location]['name']} at "
                        f"{clock.fmt_hour(a.hour)}. Close in time, and get there.", "heart")
            if s.player.sick_days > 0:
                return ("Your head is full of wool and your bones ache. Work today and the soup will taste of it. "
                        "A day in a warm bed would mend you faster.", "warning")
            if s.player.energy < 35:
                return ("Your hands ache before you've lifted anything. A short day might be wise, or no day at all.", "energy")
            if g.at_business() and len(upkeep.dirty_sites(s)) >= 3:
                return ("Weeds, litter, the bins: the place looks tired, and people notice before they taste anything. "
                        "Click the mess to deal with it, or try the jobs in the panel.", "broom")
            if s.player.hearth < 30:
                return ("The pot's glow is pale this morning. When did you last sit with someone who wasn't buying something?", "flame")
            if g.day <= 2:
                return ("Set your hours. Every hour at the pot is an hour you don't spend anywhere else. "
                        "Evenings are for Oakhaven: the tavern, the market, the river.", "clock")
            return (rng.choice([
                "The pot hums to itself while you plan the day. It seems to know what's coming before you do.",
                "Somewhere across town, someone is deciding whether to come to your counter today.",
                "Enough is a number, or a feeling. You're still finding out which.",
            ]), "pot")
        if g.phase == "service":
            se = g.session
            if se and se.queue_len > 4:
                return ("The queue is long and getting longer. A higher price thins it; a helper would shorten it.", "people")
            if s.player.energy < 25:
                return ("You're slowing down. Mistakes creep in. You could close early; the town will still be hungry tomorrow.", "energy")
            return (rng.choice(["Steam, chatter, coins. The rhythm of a good day.",
                                "You know half these faces now. You're starting to know their orders.",
                                "Every bowl is a small kindness. Every bowl is also three dollars. Both are true."]), "pot")
        # Free time: who's where.
        known = [cid for cid, b in s.bonds.items() if b.met and cid in chars.CHARACTERS and cid not in ("quill", "pendleton")]
        elsewhere = []
        for cid in known:
            loc = people.where_is(s, cid)
            if loc and loc != g.location and loc in LOCATIONS:
                elsewhere.append((cid, loc))
        if g.hour >= 23:
            return ("It's late. Whatever you don't do tonight will still be here tomorrow, and so will you, if you sleep.", "moon")
        if elsewhere:
            cid, loc = rng.choice(elsewhere)
            return (f"{chars.get(cid).name} is at {LOCATIONS[loc]['name']} right now.", "eye")
        if not known or len(known) < 3:
            return ("The evening is yours. Oakhaven is small, but you haven't met most of it. Try the Copper Kettle, or Market Row "
                    "before it closes.", "map")
        return ("A quiet evening. You could rest, or walk, or go and find someone.", "leaf")

    # ================================================================ actors
    def _populate(self) -> None:
        g = self.game
        s = g.s
        sv = self.sv
        keep = [c.actor for c in sv.customers]
        sv.actors = [a for a in sv.actors if a in keep]
        if self.map_open:
            return
        used: set[tuple] = set()

        def take(names: list[str]) -> Optional[list]:
            for n in names:
                for sp in sv.spots(n):
                    key = (sp[0], sp[1])
                    if key not in used:
                        used.add(key)
                        return sp
            return None

        def place(key: str, sp: Optional[list], aid: str, name: str, clickable: bool, sit_ok: bool = True) -> Optional[Actor]:
            if not sp:
                return None
            return sv.place(key, sp, aid=aid, name=name, clickable=clickable, sit_ok=sit_ok)

        pkey = f"player_{s.player.look}"
        if g.phase == "service" or (g.phase == "morning" and g.location == "shop"):
            pa = place(pkey, take(["cook"]), "player", s.player.name, False, sit_ok=False)
            if pa and g.phase == "service":
                pa.cook = 1.0
        elif sv.sid == "cottage" or sv.sid == "room":
            place(pkey, take(["home", "arrive"]), "player", s.player.name, False, sit_ok=False)
        elif g.location == "shop" and g.phase == "free":
            place(pkey, take(["cook", "arrive"]), "player", s.player.name, False, sit_ok=False)
        else:
            place(pkey, take(["arrive", "home"]), "player", s.player.name, False, sit_ok=False)

        if g.phase == "service":
            for m in biz.present_staff(s):
                place(f"folk_{m.look}", take(["staff"]), f"staff_{m.uid}", m.name, False, sit_ok=False)
            for cid in (g.session.helpers if g.session else []):
                place(cid, take(["helper", "staff"]), cid, chars.get(cid).name, True, sit_ok=False)
            if "lily_apprentice" in s.flags:
                place("lily", take(["apprentice", "visitor"]), "lily", "Lily", True, sit_ok=False)
            if "stage" in s.business.upgrades and s.business.tier >= 4:
                a = place("folk_11", take(["musician"]), "musician", "The fiddler", False, sit_ok=False)
                if a:
                    a.say("music", 999)
            return

        here = g.people_here() if g.phase == "free" else []
        if g.phase == "morning" and sv.sid == "cottage":
            sp = people.spouse(s)
            if sp:
                here = [sp]
        for cid in here:
            prefs = PREFERRED_SPOT.get((cid, g.location), []) + ["spouse", "guest", "browse", "bench", "crest", "hearth",
                                                                 "window_table", "bar", "visitor", "work", "desk"]
            place(cid, take(prefs), cid, chars.get(cid).name, True)
        # Ambient townsfolk so public places feel alive.
        r = random.Random(g.day * 31 + hash(g.location) % 997)
        crowd = {"tavern": ("guest", 3 + (2 if clock.weekday(g.day) in ("Friday", "Saturday") else 0)),
                 "market": ("browse", 2), "bistro": ("guest", 2), "docks": ("work", 1)}.get(g.location)
        if crowd and g.phase == "free":
            spot_name, n = crowd
            if g.location == "market" and g.hour > 20:
                n = 0
            for i in range(n):
                sp = take([spot_name])
                place(f"folk_{r.randrange(16)}", sp, f"folk{i}", "", False)

    # ================================================================ frame loop
    def _frame(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        g = self.game
        if not g:
            return
        busy = self.dialogue.active or self.modal.modal is not None
        if g.phase == "service" and not busy and self.speed > 0:
            interval = SPEED_INTERVAL[self.speed]
            self.acc += dt
            frac = min(1.0, self.acc / interval)
            self.disp_minute = g.minute + frac * config.section("clock")["service_tick_minutes"]
            if self.acc >= interval:
                self.acc = 0.0
                self._service_tick()
        elif g.phase != "service":
            self.disp_minute += (g.minute - self.disp_minute) * min(1.0, dt * 3)
        self.sv.set_clock(self.disp_minute, g.day, g.s.world.weather)
        self.sv.pot_warmth = max(0.0, min(1.0, (g.s.player.hearth - 10) / 80))
        audio.AUDIO.tick(dt)
        if int(now * 2) != int((now - dt) * 2):
            self.hud.update_from(g, self.disp_minute)

    def _service_tick(self) -> None:
        g = self.game
        helpers_before = list(g.session.helpers) if g.session else []
        res = g.service_tick()
        self.sv.service_event(res.arrivals, res.served, res.left, res.revenue, res.tips, res.golden)
        if g.session and g.session.helpers != helpers_before:
            self._populate()     # a friend arrived to help, or went home
        self.sv.update_jobs()
        if res.served:
            audio.sfx("coin", 0.35)
        self.side.update_service(g)
        self.hud.update_from(g, self.disp_minute)
        self._audio_levels()
        while g.toasts:
            t = g.toasts.popleft()
            self.toast(t["text"], t["kind"], t["icon"])
        if g.scene_queue:
            self.play_scenes()
        if g.phase != "service":
            self._service_over()

    def _service_over(self) -> None:
        g = self.game
        led = g.s.ledger
        takings = sum(l.amount for l in led.income if l.category in ("Meals", "Tips"))
        self.toast(f"Closed. {led.served} bowls, ${takings:,.2f} in the tin. {led.turned_away} turned away.", "good", "coin")
        self.disp_minute = g.minute
        QTimer.singleShot(1200, self.sv.clear_crowd)
        self.refresh()

    def set_speed(self, k: int) -> None:
        self.speed = k
        self.hud.show_speeds(self.game.phase == "service", k)

    # ================================================================ day actions
    def start_day(self, mode: str) -> None:
        g = self.game
        oh, ch = self.side.plan()
        try:
            g.start_day(mode, oh, ch)
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        self.acc = 0.0
        self.disp_minute = g.minute
        audio.sfx("bell" if mode == "work" else "door", 0.6)
        self.sv.flash_in()
        self.refresh()
        self.play_scenes()

    def close_early(self) -> None:
        g = self.game
        if g.phase == "service":
            g.end_service()
            self._service_over()

    def skip_service(self) -> None:
        g = self.game
        if g.phase != "service":
            return
        guard = 0
        while g.phase == "service" and not g.scene_queue and guard < 200:
            guard += 1
            res = g.service_tick()
        self.sv.clear_crowd()
        self.side.update_service(g)
        if g.scene_queue:
            self.play_scenes()
        if g.phase != "service":
            self._service_over()

    def do_action(self, aid: str) -> None:
        g = self.game
        try:
            out = g.do_action(aid)
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        if out:
            self.toast("  ·  ".join(out), "good")
        if aid in ("notice_board",):
            self.open_modal("business", tab=2)
            return
        if aid == "shop_gifts":
            self.open_modal("gifts")
            return
        self.refresh()
        self.play_scenes()

    def tend(self, target: str) -> None:
        g = self.game
        try:
            out = g.tend(target)
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        audio.sfx("page", 0.5)
        self.toast("  ·  ".join(out), "good", "broom")
        self.refresh()

    def do_project(self, pid: str) -> None:
        g = self.game
        try:
            out = g.do_project(pid)
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        audio.sfx("good", 0.6)
        self.sv.flash = 0.12
        self.toast("  ·  ".join(out), "good", "hammer")
        self.refresh()

    def upkeep_action(self, aid: str) -> None:
        kind, _, arg = aid.partition(":")
        if kind == "cleanup":
            g = self.game
            try:
                out = g.cleanup()
            except ValueError as e:
                self.toast(str(e), "bad")
                return
            audio.sfx("page", 0.6)
            self.toast("  ·  ".join(out), "good", "broom")
            self.refresh()
            return
        if kind == "tend":
            self.tend(arg)
        elif kind == "project":
            self.do_project(arg)

    # ---------------------------------------------------------------- arranging furniture
    def start_arrange(self) -> None:
        g = self.game
        if not g or not g.can_arrange() or self.map_open:
            self.toast("You can rearrange at your business or at home, outside service.", "bad")
            return
        if not self.sv.placed:
            self.toast("Nothing here to move yet. Buy fittings, furniture or decor first.", "info")
            return
        self.arranging = True
        self.sv.arrange_begin()
        self.toast("Click a piece to pick it up · R or right-click to turn · click to set it down · Esc to put it back",
                   "info", "hands")
        self.refresh()

    def end_arrange(self) -> None:
        if not self.arranging:
            return
        self.arranging = False
        self.sv.arrange_end()
        self._populate()
        if self.game:
            self.win.autosave_quiet(self.game)
        self.refresh()

    def reset_arrange(self) -> None:
        g = self.game
        g.reset_layout(self.scene_id)
        self.sv.arrange_cancel()
        self.sv.compose()
        self._populate()
        self.toast("Everything back where it started.", "info", "home")
        self.refresh()

    def _canvas_wheel(self, d: int) -> None:
        if self.arranging:
            self.sv.arrange_rotate(1 if d > 0 else -1)

    def open_map(self) -> None:
        if self.arranging:
            self.end_arrange()
        self.map_open = True
        self.refresh()

    def close_map(self) -> None:
        self.map_open = False
        self.refresh()

    def travel(self, loc: str) -> None:
        g = self.game
        try:
            g.travel(loc)
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        audio.sfx("door", 0.4)
        self.map_open = False
        self.refresh()
        self.play_scenes()

    def go_home_and_sleep(self) -> None:
        g = self.game
        if g.location != "home" and g.can_travel("home")[0]:
            g.travel("home")
        self.sleep()

    def sleep(self) -> None:
        g = self.game
        if g.phase != "free":
            return
        if self.dialogue.active:
            return
        self.sv.fade_target = 1.0
        rep = g.sleep()
        self.night_report = rep
        audio.music("romance" if g.s.player.hearth > 60 else "home")
        self.modal.open(NightModal(self, rep), (0.56, 0.84), closable=False)

    def after_night(self) -> None:
        self.modal.close_modal(silent=True)
        g = self.game
        if g.phase == "ended":
            self.win.show_ending(g)
            return
        self.win.autosave(g)
        self.sv.fade_target = 0.0
        self.map_open = False
        self.refresh()
        self.daycard.play(f"Day {g.day}", clock.date_label(g.day))
        QTimer.singleShot(900, self.play_scenes)

    def retire(self) -> None:
        g = self.game
        try:
            g.retire()
        except ValueError as e:
            self.toast(str(e), "bad")
            return
        self.close_modal()
        self.win.show_ending(g)

    # ================================================================ people
    def open_person(self, cid: str) -> None:
        self.person = cid
        self.side.show_person(self.game, cid)
        a = self.sv.find(cid)
        if a:
            a.glow = 0.25
            QTimer.singleShot(600, lambda: setattr(a, "glow", 0.0))

    def person_action(self, cid: str, aid: str) -> None:
        g = self.game
        if aid == "talk":
            self.play(g.talk(cid))
        elif aid == "drink":
            audio.sfx("pour", 0.6)
            self.play(g.buy_drink(cid))
        elif aid == "gift":
            self.open_modal("giftpick", cid=cid)
        elif aid == "date":
            self.play(g.go_on_date(cid))
        elif aid == "plan":
            self.open_modal("plans", cid=cid)
        elif aid == "propose":
            self.play(g.propose(cid))

    def give_gift(self, cid: str, gid: str) -> None:
        self.close_modal()
        self.play(self.game.give_gift(cid, gid))

    def make_plans(self, cid: str, offer: dict) -> None:
        out = self.game.make_plans(cid, offer)
        self.close_modal()
        self.toast(out[0], "love", "calendar")
        self.open_person(cid)

    def confirm_breakup(self, cid: str) -> None:
        name = chars.get(cid).name
        self.confirm(f"End things with {name}?", "It will hurt both of you. Some things can't be unsaid.",
                     lambda: self._do_breakup(cid), yes="End it")

    def _do_breakup(self, cid: str) -> None:
        out = self.game.fx_break_up(cid)
        self.toast("  ·  ".join(out), "bad", "heartbreak")
        self.refresh()

    # ================================================================ scenes
    def play(self, sp: ScenePlayer) -> None:
        self.after_dialogue.append(self.refresh)
        self._start_dialogue(sp)
        self.refresh_hud_soon()

    def play_scenes(self) -> None:
        g = self.game
        if not g or self.dialogue.active or self.modal.modal is not None:
            return
        sp = g.pop_scene()
        if not sp:
            self.refresh()
            return
        if sp.scene.get("kind") == "gazette":
            self.modal.open(GazetteModal(self, sp.scene), (0.56, 0.82))
            sp.auto_play()
            return
        self._start_dialogue(sp)

    def _start_dialogue(self, sp: ScenePlayer) -> None:
        sc = sp.scene
        g = self.game
        loc = sc.get("location", "")
        # Big moments take you to where they happen.
        if loc and sc.get("kind") in ("heart", "story", "date") and loc not in ("", g.location):
            target = self.scene_for("shop") if loc == "business" else self.scene_for(loc) if loc in LOCATIONS else loc
            if target != self.scene_id and target in _ALL_SCENES:
                self.backdrop_restore = self.scene_id
                self._set_scene(target)
        focus = sc.get("focus", "")
        if focus and focus in chars.CHARACTERS and not self.sv.find(focus) and self.scene_id != "map":
            sp_ = (self.sv.spots("visitor") or self.sv.spots("guest") or self.sv.spots("browse") or self.sv.spots("arrive"))
            if sp_:
                x, z, ang, pose_ = sp_[0][:4]
                a = self.sv.place(focus, sp_[0], aid=focus, name=chars.get(focus).name)
                pl = self.sv.find("player")
                if pl and pose_ != "sit":
                    a.look_at(pl.x, pl.y)
                    pl.look_at(a.x, a.y)
                a.data["temp"] = True
        if focus and self.sv.find(focus):
            self.sv.focus = focus
        if sc.get("music"):
            audio.music(sc["music"])
        self.dialogue.cps = 30 + self.win.settings.get("text_speed", 5) * 9
        sp.on_effects = self._on_effects
        self.dialogue.start(sp, on_done=lambda: None, player_look=g.s.player.look)

    def _on_effects(self, summary: list[str]) -> None:
        self.hud_refresh()
        for s in summary:
            if s.startswith("+$") or s.startswith("−$"):
                audio.sfx("coin", 0.5)
        for s in summary:
            if "·" in s and ("Married" in s or "Partner" in s or "Dating" in s or "Engaged" in s):
                self.toast(s, "love", "heart")

    def _dialogue_done(self) -> None:
        g = self.game
        self.sv.focus = None
        for a in list(self.sv.actors):
            if a.data.get("temp"):
                self.sv.remove(a)
        if self.backdrop_restore:
            self.backdrop_restore = None
            self.scene_id = ""
        cbs, self.after_dialogue = self.after_dialogue, []
        if g.phase == "ended":
            self.win.show_ending(g)
            return
        for cb in cbs:
            cb()
        if g.scene_queue:
            QTimer.singleShot(250, self.play_scenes)
        else:
            self.refresh()
            if self.person and self.person in g.people_here():
                self.open_person(self.person)

    def refresh_hud_soon(self) -> None:
        QTimer.singleShot(50, self.hud_refresh)

    # ================================================================ modals
    def open_modal(self, name: str, tab: int = 0, cid: str = "") -> None:
        if name == "decor":
            self.modal.open(DecorModal(self, tab), (0.6, 0.84))
            return
        if name == "debug":
            self.modal.open(DebugModal(self, live=True), (0.7, 0.9))
            return
        if name == "business":
            self.modal.open(BusinessModal(self, tab), (0.66, 0.84))
        elif name == "home":
            self.modal.open(HomeModal(self), (0.6, 0.84))
        elif name == "journal":
            self.modal.open(JournalModal(self, tab), (0.66, 0.86))
        elif name == "gifts":
            self.modal.open(GiftShopModal(self), (0.56, 0.84))
        elif name == "giftpick":
            self.modal.open(GiftPickModal(self, cid), (0.46, 0.6))
        elif name == "plans":
            self.modal.open(PlansModal(self, cid), (0.46, 0.56))
        elif name == "save":
            self.win.open_save(self.game)

    def close_modal(self) -> None:
        self.modal.close_modal()

    def _modal_closed(self) -> None:
        if self.game and self.game.phase != "ended":
            self.refresh()
            if self.game.scene_queue:
                QTimer.singleShot(150, self.play_scenes)

    def confirm(self, title: str, text: str, on_yes: Callable[[], None], yes: str = "Yes") -> None:
        self.modal.open(ConfirmModal(self, title, text, on_yes, yes=yes), (0.42, 0.36))

    def open_pause(self) -> None:
        g = self.game
        can = g.can_save() if g else False
        acts = [("Resume", "play", self.close_modal, True),
                ("Save", "save", lambda: self.win.open_save(g), can),
                ("Load", "book", self.win.open_load, True),
                ("Settings", "gear", self.win.open_settings, True),
                ("Return to title", "home", lambda: self.confirm("Return to the title?", "Unsaved progress since this morning will be lost.",
                                                                  self.win.show_title), True),
                ("Quit", "close", lambda: self.confirm("Quit?", "Unsaved progress since this morning will be lost.", self.win.close), True)]
        self.modal.open(PauseModal(self, acts), (0.34, 0.66))

    # ================================================================ input
    def _canvas_hover(self, vx: float, vy: float) -> None:
        if not self.visible:
            return
        if self.arranging:
            if vx > -900:
                self.sv.arrange_hover(vx, vy)
            ar = self.sv.arrange or {}
            self.canvas.setCursor(Qt.ClosedHandCursor if ar.get("carry") else Qt.OpenHandCursor if ar.get("hover") else Qt.ArrowCursor)
            return
        self.sv.hover(vx, vy)
        a, hs = self.sv.hover_actor, self.sv.hover_spot
        self.canvas.setCursor(Qt.PointingHandCursor if (a or self.sv.hover_job or (hs and hs.get("action"))) else Qt.ArrowCursor)

    def _canvas_click(self, vx: float, vy: float, button) -> None:
        if not self.visible or not self.game:
            return
        if self.dialogue.active:
            self.dialogue.click()
            return
        if vx < -900:
            return
        if self.arranging:
            if button == Qt.RightButton:
                self.sv.arrange_rotate(1)
                return
            what = self.sv.arrange_click(vx, vy)
            if what == "picked":
                audio.sfx("click", 0.6)
            elif what == "placed":
                audio.sfx("thud", 0.35)
                self._populate()
            elif what == "blocked":
                audio.sfx("thud", 0.6)
                self.toast("It doesn't fit there: keep the walls, the door, the queue and the other furniture clear.", "bad")
            return
        g = self.game
        j = self.sv.pick_job(vx, vy)
        if j:
            if g.at_business() and g.phase in ("morning", "free", "service"):
                self.handle_job(j["uid"])
            return
        a, hs = self.sv.pick(vx, vy)
        if a and a.aid in chars.CHARACTERS and g.phase == "free":
            if a.aid in g.people_here():
                self.open_person(a.aid)
                return
        if a and a.aid in chars.CHARACTERS and g.phase == "service":
            self.toast(f"{chars.get(a.aid).name} catches your eye and smiles. Busy day.", "love", "heart")
            return
        if hs:
            act = hs.get("action", "")
            if act.startswith("travel:"):
                self.travel(act.split(":", 1)[1])
            elif act == "pot":
                h = g.s.player.hearth
                mood = "glows gold, humming" if h >= 75 else "simmers warmly" if h >= 50 else "burns pale" if h >= 30 else "is cold at the rim"
                self.toast(f"The pot {mood}. Warmth {biz.pot_warmth(g.s):.2f}×.", "golden" if h >= 75 else "info", "flame")
                if g.phase == "free" and g.location == "shop":
                    acts = {x.aid: x for x in g.location_actions()}
                    if "sit_pot" in acts and acts["sit_pot"].enabled:
                        self.do_action("sit_pot")
            elif act.startswith("tend:") or act.startswith("project:"):
                if g.phase in ("morning", "free") and g.at_business():
                    self.upkeep_action(act)
                else:
                    self.toast(hs.get("label", "").split(" (")[0] + ". Deal with it before opening or after closing.", "info", "broom")
            elif act == "notice_board":
                self.open_modal("business", tab=2)
            elif act == "shop_gifts" and g.phase == "free" and g.location == "market":
                self.open_modal("gifts")
            elif hs.get("label"):
                self.toast(hs["label"], "info", "eye")

    def key(self, ev) -> bool:
        if not self.visible or not self.game:
            return False
        k = ev.key()
        if self.dialogue.active:
            self.dialogue.keyPressEvent(ev)
            return True
        if self.modal.modal is not None:
            if k == Qt.Key_Escape and self.modal.closable:
                self.close_modal()
                return True
            return False
        g = self.game
        if k == Qt.Key_F10:
            self.open_modal("debug")
            return True
        if self.arranging:
            if k == Qt.Key_R:
                self.sv.arrange_rotate(1)
            elif k == Qt.Key_Escape:
                if self.sv.arrange and self.sv.arrange.get("carry"):
                    self.sv.arrange_cancel()
                else:
                    self.end_arrange()
            elif k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_E):
                self.end_arrange()
            return True
        if k == Qt.Key_E and g.can_arrange() and not self.map_open:
            self.start_arrange()
            return True
        if k == Qt.Key_Escape:
            if self.map_open:
                self.close_map()
            elif self.person:
                self.refresh()
            else:
                self.open_pause()
            return True
        if k == Qt.Key_J:
            self.open_modal("journal")
        elif k == Qt.Key_B:
            self.open_modal("business")
        elif k == Qt.Key_H:
            self.open_modal("home")
        elif k == Qt.Key_M and g.phase == "free":
            self.close_map() if self.map_open else self.open_map()
        elif g.phase == "service" and k in (Qt.Key_Space, Qt.Key_1, Qt.Key_2, Qt.Key_3, Qt.Key_0):
            self.set_speed({Qt.Key_Space: 0 if self.speed else 1, Qt.Key_0: 0, Qt.Key_1: 1, Qt.Key_2: 2, Qt.Key_3: 3}[k])
        else:
            return False
        return True

    # ================================================================ audio
    def _audio_for_scene(self) -> None:
        g = self.game
        meta = self.sv.meta
        if g.phase == "service":
            audio.music("hotel")
        elif self.map_open:
            pass
        elif not self.dialogue.active:
            m = meta.get("music", "home") or "home"
            if g.location == "home" and g.s.player.housing == "cottage" and people.spouse(g.s):
                m = "romance" if g.hour >= 19 else "home"
            audio.music(m)
        self._audio_levels()

    def _audio_levels(self) -> None:
        g = self.game
        env = self.sv.env
        meta = self.sv.meta
        interior = meta.get("ambient", {}).get("interior", meta.get("kind") == "interior")
        lv = {}
        if meta.get("tags", {}).get("hearth"):
            lv["fire"] = 0.55
        if self.sv.sid == "tavern":
            lv["crowd"] = 0.35 + 0.1 * len([a for a in self.sv.actors if not a.clickable])
        if g.phase == "service":
            q = len(self.sv.customers)
            lv["crowd"] = min(0.8, 0.15 + q * 0.05)
            lv["kitchen"] = 0.35
        w = g.s.world.weather
        if w in ("Rain", "Storm"):
            lv["rain"] = 0.75 if not interior else 0.3
        if not interior:
            if env.night > 0.5:
                lv["night"] = 0.5
            elif w in ("Clear", "Cloudy"):
                lv["birds"] = 0.35
            lv["wind"] = 0.2 + (0.4 if w in ("Storm", "Snow") else 0)
            if meta.get("water"):
                lv["river"] = 0.5
        audio.AUDIO.ambience(lv)


_ALL_SCENES = {"tavern", "street", "stall", "shop", "restaurant", "market", "archive", "docks", "riverside", "hilltop", "bistro",
               "room", "cottage", "porch", "map"}
