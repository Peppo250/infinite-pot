"""The context panel on the right: it becomes whatever the moment needs."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..core import business as biz
from ..core import clock, config, health, people, upkeep
from ..core.game import LOCATIONS
from ..content import characters as chars
from . import theme
from .skin import SKIN
from .widgets import (UI, HourSlider, IconButton, IconText, Panel, PixelButton, PortraitView, ScrollColumn, body_font,
                      chip, hrow, label, title_font)

if TYPE_CHECKING:
    from .game_screen import GameScreen

LOCATION_BLURB = {
    "home": {"cot": "The cot behind your cart. The stars are free; the cold is too.",
             "room": "The room above the Copper Kettle. Small, slanted, and full of other people's laughter.",
             "cottage": "Willow Cottage. Stone walls, a crooked chimney, and a porch swing that complains."},
    "shop": "Your shop, after hours. The pot simmers to itself in the dark.",
    "tavern": "The Copper Kettle: lamplight, woodsmoke, and everyone who doesn't want to go home yet.",
    "market": "Market Row: honey, copper pans, flowers and gossip, sold by the bunch.",
    "archive": "The Hall of Records. Two hundred years of Oakhaven, in boxes only Sarah can find.",
    "docks": "Willowrun Docks. Rope, river and barges low with cider bound for the capital.",
    "riverside": "Willow Bridge, where the river slows down and so do you.",
    "hilltop": "Lantern Hill. Every light below is somebody's evening.",
    "bistro": "Bistro Gourmet: white linen, gilt mirrors and a chef who has never once been satisfied.",
}

FACET_COLORS = {"trust": QColor(140, 200, 255), "comfort": QColor(255, 180, 120), "spark": QColor(255, 130, 170),
                "respect": QColor(220, 200, 120), "friendship": QColor(170, 220, 140)}


class Bar(QWidget):
    def __init__(self, name: str, value: float, color: QColor, parent=None, maximum: float = 100.0) -> None:
        super().__init__(parent)
        self.name, self.value, self.color, self.max = name, value, color, maximum
        self.setMinimumHeight(UI.px(24))
        self.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        f = body_font(20)
        p.setFont(f)
        lw = UI.px(84)
        p.setPen(theme.MUTED)
        p.drawText(QRect(0, 0, lw, self.height()), Qt.AlignLeft | Qt.AlignVCenter, self.name)
        r = QRect(lw, self.height() // 2 - UI.px(5), self.width() - lw - UI.px(40), UI.px(10))
        p.fillRect(r, QColor(20, 14, 18))
        p.fillRect(QRect(r.left(), r.top(), int(r.width() * max(0, min(1, self.value / self.max))), r.height()), self.color)
        p.setPen(theme.CREAM)
        p.drawText(QRect(r.right() + UI.px(6), 0, UI.px(40), self.height()), Qt.AlignLeft | Qt.AlignVCenter, f"{self.value:.0f}")
        p.end()


class PersonChip(QWidget):
    """Portrait + name + stage, clickable."""

    def __init__(self, cid: str, game, on_click, parent=None) -> None:
        super().__init__(parent)
        self.cid = cid
        self.game = game
        self.on_click = on_click
        self.hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(UI.px(70))
        self.setAttribute(Qt.WA_TranslucentBackground)

    def enterEvent(self, ev) -> None:
        self.hover = True
        self.update()

    def leaveEvent(self, ev) -> None:
        self.hover = False
        self.update()

    def mousePressEvent(self, ev) -> None:
        from .. import audio
        audio.sfx("click")
        self.on_click(self.cid)

    def paintEvent(self, ev) -> None:
        from .skin import portrait
        p = QPainter(self)
        SKIN.nine(p, self.rect(), "button_hover" if self.hover else "button_normal", 3, scale=max(1, SKIN.scale - 1))
        s = self.game.s
        b = people.bond(s, self.cid)
        c = chars.get(self.cid)
        expr = {"Glowing": "happy", "Happy": "happy", "Hurt": "sad", "Cold": "sad", "Worried": "sad"}.get(b.mood, "neutral")
        img = portrait(self.cid, expr)
        sz = self.height() - UI.px(8)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRect(UI.px(6), UI.px(4), sz, sz), img)
        x = UI.px(12) + sz
        right = self.width() - (UI.px(56) if b.met else UI.px(8))
        tw = max(10, right - x)
        f1 = body_font(25)
        p.setFont(f1)
        p.setPen(QColor(c.accent))
        p.drawText(QRect(x, UI.px(4), tw, self.height() // 2), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(f1).elidedText(c.name, Qt.ElideRight, tw))
        f2 = body_font(19)
        p.setFont(f2)
        p.setPen(theme.MUTED)
        stage = b.stage if b.met else "Stranger"
        mood = f" · {b.mood.lower()}" if b.met else ""
        p.drawText(QRect(x, self.height() // 2 - UI.px(2), tw, self.height() // 2), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(f2).elidedText(f"{stage}{mood} · {c.role}", Qt.ElideRight, tw))
        # Affection heart.
        if b.met:
            aff = people.level(s, self.cid)
            hx_ = self.width() - UI.px(46)
            SKIN.draw_icon(p, "heart" if c.romanceable else "people", hx_, UI.px(10), SKIN.icon_size())
            p.setPen(theme.CREAM)
            p.setFont(body_font(19))
            p.drawText(QRect(hx_ - UI.px(6), self.height() - UI.px(28), UI.px(50), UI.px(24)), Qt.AlignCenter, f"{aff:.0f}")
        p.end()


class SidePanel(Panel):
    def __init__(self, ctrl: "GameScreen", parent=None) -> None:
        super().__init__(parent)
        self.ctrl = ctrl
        self.header = label("", 13, theme.GOLD, kind="title")
        self.sub = label("", 22, theme.MUTED)
        self.lay.addWidget(self.header)
        self.lay.addWidget(self.sub)
        self.scroll = ScrollColumn()
        self.lay.addWidget(self.scroll, 1)
        self.footer = QWidget()
        self.footer.setAttribute(Qt.WA_TranslucentBackground)
        self.flay = QVBoxLayout(self.footer)
        self.flay.setContentsMargins(0, 0, 0, 0)
        self.flay.setSpacing(UI.px(6))
        self.lay.addWidget(self.footer)
        self.mode = ""
        self.sliders: dict[str, HourSlider] = {}

    # ------------------------------------------------------------ helpers
    def _reset(self, title: str, sub: str = "") -> None:
        self.header.setText(title)
        self.header.setFont(title_font(12))
        self.sub.setText(sub)
        self.sub.setFont(body_font(22))
        self.sub.setVisible(bool(sub))
        self.scroll.clear()
        while self.flay.count():
            it = self.flay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def _section(self, text: str) -> None:
        self.scroll.add(label(text, 9, theme.GOLD, kind="title"))

    def _note(self, text: str, color: QColor = theme.MUTED, size: float = 22) -> QLabel:
        lb = label(text, size, color)
        self.scroll.add(lb)
        return lb

    def _btn(self, text: str, icon: str, sub: str, cb, enabled: bool = True, reason: str = "", accent: bool = False,
             footer: bool = False) -> PixelButton:
        b = PixelButton(text, icon, sub, accent=accent)
        b.setEnabled(enabled)
        b.reason = reason
        if reason and not enabled:
            b.setToolTip(reason)
        b.clicked.connect(cb)
        if footer:
            self.flay.addWidget(b)
        else:
            self.scroll.add(b)
        return b

    # ------------------------------------------------------------ morning
    def show_morning(self, game) -> None:
        self.mode = "morning"
        s = game.s
        w = s.world
        self._reset(f"Morning · Day {game.day}", clock.date_label(game.day))
        fest = clock.festival(game.day)
        wtxt = f"{w.weather} today · {w.tomorrow_weather.lower()} tomorrow"
        self.scroll.add(IconText({"Clear": "sun", "Cloudy": "cloud", "Rain": "rain", "Storm": "storm", "Fog": "fog", "Snow": "snow"}[w.weather], wtxt, theme.CREAM, 22))
        if fest:
            self._note(f"<b>{fest['name']}</b> — {fest['text']} Crowds are bigger today.", theme.GOLD)
        elif clock.upcoming_festival(game.day, 4):
            uf = clock.upcoming_festival(game.day, 4)
            self._note(f"{uf['name']} in {uf['start'] - game.day} days.", theme.MUTED)
        if w.climate != "Steady Times":
            self._note(f"{w.climate}: {config.section('climates')[w.climate]['text']}", theme.SKY, 20)
        if health.sick(s):
            self._note(f"<b>You're sick</b> ({s.player.sick_cause or 'a chill'}): {s.player.sick_days} more "
                       f"day{'s' if s.player.sick_days > 1 else ''}. You serve slower, tire faster and the soup suffers. "
                       f"A day off in a warm bed is the quickest cure; the herbalist on Market Row sells a tonic.", theme.BAD, 21)
        elif health.sleeps_outdoors(s) and w.tomorrow_weather in ("Rain", "Storm", "Snow"):
            self._note(f"{w.tomorrow_weather} tonight. Sleeping out on the cot, you could catch a chill. "
                       f"A tarp helps; a real bed helps more.", theme.SKY, 20)
        # Commitments.
        appts = [a for a in s.appointments if a.status == "pending" and a.day == game.day]
        proms = [p for p in s.promises if p.status == "pending" and p.due_day == game.day]
        if appts or proms:
            self._section("TODAY YOU PROMISED")
            for a in appts:
                self.scroll.add(IconText("calendar", f"{chars.get(a.cid).name}, {clock.fmt_hour(a.hour)} at {LOCATIONS[a.location]['name']}", theme.LOVE, 21))
            for p in proms:
                self.scroll.add(IconText("quill", f"{p.text} ({chars.get(p.cid).name})", theme.LOVE, 21))
        # Plan.
        self._section("TODAY'S HOURS")
        lo, hi = game.plan_limits()
        open_s = HourSlider(lo, 12.0, w.open_hour)
        close_s = HourSlider(w.open_hour + 1, hi, w.close_hour, color=QColor(170, 120, 220))
        for a in appts:
            close_s.marks.append((min(hi, max(close_s.lo, a.hour - 0.75)), theme.LOVE, ""))
        info = label("", 21, theme.CREAM)
        warn = label("", 21, theme.BAD)

        def refresh_info(_=None):
            oh, chh = open_s.value, close_s.value
            close_s.lo = oh + 1
            close_s.min_value = oh + 1
            if close_s.value < oh + 1:
                close_s.set_value(oh + 1)
            hours = close_s.value - oh
            free_at = close_s.value + biz.chore_hours(s)
            est = self._energy_estimate(game, hours)
            info.setText(f"Open <b>{clock.fmt_hour(oh)}</b> – close <b>{clock.fmt_hour(close_s.value)}</b> · "
                         f"{hours:g}h of service<br>Free from about {clock.fmt_hour(free_at)} · "
                         f"about {est:.0f} energy left")
            msgs = []
            for a in appts:
                if free_at + 0.34 > a.hour + 0.75:
                    msgs.append(f"You'd miss {chars.get(a.cid).name} at {clock.fmt_hour(a.hour)}.")
            for pr in proms:
                if pr.key == "short_day" and close_s.value > 17.0:
                    msgs.append(f"You promised {chars.get(pr.cid).name} you'd close by 17:00.")
            if hours >= 10:
                msgs.append("Ten hours or more wears on your heart.")
            if est < 10:
                msgs.append("You'll be running on fumes.")
            warn.setText("<br>".join(msgs))
            warn.setVisible(bool(msgs))
            close_s.update()
        open_s.changed.connect(refresh_info)
        close_s.changed.connect(refresh_info)
        self.scroll.add(hrow(label("Open", 20, theme.MUTED), open_s))
        self.scroll.add(hrow(label("Close", 20, theme.MUTED), close_s))
        self.scroll.add(info)
        self.scroll.add(warn)
        self.sliders = {"open": open_s, "close": close_s}
        refresh_info()
        # Price.
        self._section("PRICE PER BOWL")
        lo_p, hi_p = biz.price_range(s)
        fair = biz.fair_price(s)
        price_lb = label("", 24, theme.CREAM)

        def set_price(delta):
            game.set_price(s.business.price + delta)
            upd_price()
            self.ctrl.hud_refresh()

        def upd_price():
            pr = s.business.price
            mood = "a bargain" if pr < fair - 0.4 else "fair" if pr <= fair + 0.4 else "steep" if pr <= hi_p else "outrageous"
            price_lb.setText(f"<b>${pr:.2f}</b> <span style='color:#c8b6a0'>· {mood} · Oakhaven's fair price ${fair:.2f}</span>")
        minus = PixelButton("−", "", size=26)
        plus = PixelButton("+", "", size=26)
        for b_, d in ((minus, -0.25), (plus, 0.25)):
            b_.setFixedWidth(UI.px(44))
            b_.clicked.connect(lambda _=False, dd=d: set_price(dd))
        self.scroll.add(hrow(minus, price_lb, plus))
        upd_price()
        self._note("Cheaper bowls bring more people and goodwill. Dearer ones earn more per bowl, until the queue thins.", theme.DIM, 19)
        self._upkeep_section(game, morning=True)
        self.scroll.stretch()
        # Footer: how to spend the day.
        self._btn("Open the shop", "shop", "Work the pot today", lambda: self.ctrl.start_day("work"), accent=True, footer=True)
        ok, why = game.can_delegate()
        if game.s.business.tier >= 3:
            self._btn("Let the staff run it", "key", "Earn without you; the day is yours", lambda: self.ctrl.start_day("delegate"),
                      enabled=ok, reason=why, footer=True)
        self._btn("Take the day off", "moon", "Shutters down. Rest, see people.", lambda: self.ctrl.start_day("off"), footer=True)
        self._icon_row(game)

    def _icon_row(self, game) -> None:
        row = hrow(IconButton("bank", "Business & bank (B)"), IconButton("home", "Home & life (H)"), IconButton("book", "Journal (J)"),
                   IconButton("brush", "Decor & arranging (E)"), IconButton("save", "Save"), "stretch")
        btns = row.findChildren(IconButton)
        btns[0].clicked.connect(lambda: self.ctrl.open_modal("business"))
        btns[1].clicked.connect(lambda: self.ctrl.open_modal("home"))
        btns[2].clicked.connect(lambda: self.ctrl.open_modal("journal"))
        btns[3].clicked.connect(lambda: self.ctrl.open_modal("decor", tab=0 if game.at_business() or game.location == "shop" else 1))
        btns[4].clicked.connect(lambda: self.ctrl.open_modal("save"))
        self.flay.addWidget(row)

    def _upkeep_section(self, game, morning: bool = False) -> None:
        """Tidying jobs and one-off projects, when you're standing at your business."""
        acts = game.upkeep_actions()
        if game.can_arrange() and not self.ctrl.map_open:
            self._section("THE PLACE")
            self._btn("Arrange the space", "hands", "Move fittings, furniture and decor anywhere (E)", self.ctrl.start_arrange)
        if not acts:
            if game.at_business():
                self._note("Swept, scrubbed and in good repair. It shows.", theme.GOOD, 20)
            return
        from ..core import jobs as J
        clean = upkeep.cleanliness(game.s) * J.appeal_factor(game.s)
        mood = "spotless" if clean > 0.98 else "tidy enough" if clean > 0.75 else "getting scruffy" if clean > 0.5 else "a mess"
        self._section("KEEPING THE PLACE")
        self._note(f"The place looks {mood}. Click any mess in the scene to deal with it, or clean up everything at once. "
                   + ("Every job pushes your opening time back." if morning else "Whatever's left is still there in the morning, worse."),
                   theme.DIM, 19)
        for a in acts:
            parts = []
            if a.minutes:
                parts.append(f"{a.minutes // 60}h{a.minutes % 60:02d}" if a.minutes >= 60 else f"{a.minutes} min")
            if a.energy:
                parts.append(f"−{abs(a.energy):.0f} energy")
            if a.cash:
                parts.append(f"−${abs(a.cash):.0f}")
            sub = " · ".join(parts) + ("  ·  " + a.desc if a.aid == "cleanup" else "")
            self._btn(a.label, a.icon or "broom", sub, lambda _=False, aid=a.aid: self.ctrl.upkeep_action(aid),
                      enabled=a.enabled, reason=a.reason)
        if any(a.aid.startswith("project:") for a in acts):
            self._note("Projects stay done: they make the place better for good.", theme.DIM, 18)

    def _energy_estimate(self, game, hours: float) -> float:
        s = game.s
        t = biz.tier_cfg(s)
        n = len(biz.present_staff(s))
        relief = 1.0 / (1.0 + config.section("service")["staff_energy_relief"] * n)
        e = 0.0
        mult = health.energy_mult(s, s.world.weather)
        for h in range(int(hours * 4)):
            rate = t["energy_per_hour"] * 0.95 * relief * (1.0 + biz.upgrade_sum(s, "energy")) * 0.25 * mult
            if h / 4 >= 8:
                rate *= 1.5
            e += rate
        e += biz.chore_hours(s) * config.section("service")["chore_energy_per_hour"] * mult
        slow = max(0.0, self.sliders["open"].value - max(7.0, game.hour)) * 3.0 if self.sliders else 0.0
        return min(100.0, s.player.energy + slow) - e

    def plan(self) -> tuple[float, float]:
        return self.sliders["open"].value, self.sliders["close"].value

    # ------------------------------------------------------------ service
    def show_service(self, game) -> None:
        self.mode = "service"
        s = game.s
        self._reset(f"{config.tier(s.business.tier)['short']} · Open", f"Closing at {clock.fmt_hour(s.world.close_hour)}")
        self.svc = {}
        for key, icon, name in (("served", "plate", "Bowls served"), ("away", "warning", "Turned away"),
                                ("takings", "coin", "Takings today"), ("queue", "people", "Waiting now"),
                                ("sat", "heart", "Happy diners")):
            it = IconText(icon, f"{name}: —", theme.CREAM, 23)
            self.scroll.add(it)
            self.svc[key] = (it, name)
        self._section("ON SHIFT")
        staff = biz.present_staff(s)
        helpers = game.session.helpers if game.session else []
        if not staff and not helpers:
            self._note("Just you and the pot.", theme.MUTED, 21)
        for m in staff:
            self._note(f"• {m.name} — {m.trait.lower()}, skill {m.skill:.2f}", theme.CREAM, 21)
        for cid in helpers:
            self._note(f"• {chars.get(cid).name} is helping today", theme.LOVE, 21)
        absent = [m for m in s.business.staff if not m.present_today]
        for m in absent:
            self._note(f"• {m.name} called in sick", theme.DIM, 20)
        self._section("PRICE")
        lb = label("", 22, theme.CREAM)

        def setp(d):
            game.set_price(s.business.price + d)
            lb.setText(f"${s.business.price:.2f} · fair ${biz.fair_price(s):.2f}")
        m_ = PixelButton("−", size=26)
        p_ = PixelButton("+", size=26)
        for b_, d in ((m_, -0.25), (p_, 0.25)):
            b_.setFixedWidth(UI.px(44))
            b_.clicked.connect(lambda _=False, dd=d: setp(dd))
        self.scroll.add(hrow(m_, lb, p_))
        setp(0)
        self._section("JOBS IN THE PLACE")
        self.jobs_box = QWidget()
        self.jobs_box.setAttribute(Qt.WA_TranslucentBackground)
        self.jobs_lay = QVBoxLayout(self.jobs_box)
        self.jobs_lay.setContentsMargins(0, 0, 0, 0)
        self.jobs_lay.setSpacing(UI.px(4))
        self.scroll.add(self.jobs_box)
        self._fill_jobs(game)
        self.scroll.stretch()
        self._btn("Close up now", "moon", "End service early", self.ctrl.close_early, footer=True)
        self._btn("Skip to closing", "faster", "Let the hours pass", self.ctrl.skip_service, footer=True)

    def _fill_jobs(self, game) -> None:
        from ..core import jobs as J
        from .widgets import _clear_layout
        _clear_layout(self.jobs_lay)
        js = game.s.business.jobs
        if not js:
            self.jobs_lay.addWidget(label("All clear. Spills, crumbs and dirty bowls turn up here as you serve.", 19, theme.DIM))
            return
        for j in js[:8]:
            if j.who:
                who = "you" if j.who == "player" else next((m.name for m in game.s.business.staff if m.uid == j.who),
                                                            chars.get(j.who).name if j.who in chars.CHARACTERS else "someone")
                self.jobs_lay.addWidget(label(f"• {J.label(j)}: {who} {'are' if who == 'you' else 'is'} on it", 19, theme.GOOD))
                continue
            b = PixelButton(J.label(j), "broom", f"{J.minutes(j)} min · click it in the scene, or here", size=21, height=44)
            b.clicked.connect(lambda _=False, uid=j.uid: self.ctrl.handle_job(uid))
            self.jobs_lay.addWidget(b)
        if len(js) > 8:
            self.jobs_lay.addWidget(label(f"…and {len(js) - 8} more", 19, theme.DIM))

    def update_service(self, game) -> None:
        if self.mode != "service" or not game.session:
            return
        if getattr(self, "jobs_lay", None) is not None:
            try:
                self._fill_jobs(game)
            except RuntimeError:
                self.jobs_lay = None
        se = game.session
        led = game.s.ledger
        vals = {"served": f"{se.served}", "away": f"{se.turned_away}", "takings": f"${se.revenue + se.tips:,.2f}",
                "queue": f"{se.queue_len}", "sat": f"{led.avg_satisfaction:.0f}%" if led.served else "—"}
        for k, (it, name) in self.svc.items():
            col = theme.BAD if (k == "away" and se.turned_away > 0) else theme.CREAM
            it.set(f"{name}: {vals[k]}", col)

    # ------------------------------------------------------------ free time
    def show_location(self, game) -> None:
        self.mode = "free"
        s = game.s
        loc = game.location
        info = LOCATIONS[loc]
        name = info["name"] if loc != "home" else config.section("housing")[s.player.housing]["name"]
        if loc == "shop":
            name = config.tier(s.business.tier)["name"]
        self._reset(name.upper(), f"{clock.fmt_time(game.minute)} · {clock.weekday(game.day)}")
        blurb = LOCATION_BLURB.get(loc, "")
        if isinstance(blurb, dict):
            blurb = blurb.get(s.player.housing, "")
        self._note(blurb, theme.MUTED, 21)
        here = game.people_here()
        if here:
            self._section("HERE NOW")
            for cid in here:
                self.scroll.add(PersonChip(cid, game, self.ctrl.open_person))
        acts = game.location_actions()
        if acts:
            self._section("THINGS TO DO")
        for a in acts:
            parts = []
            if a.minutes:
                parts.append(f"{a.minutes // 60}h{a.minutes % 60:02d}" if a.minutes >= 60 else f"{a.minutes} min")
            if a.energy:
                parts.append(f"{'+' if a.energy > 0 else '−'}{abs(a.energy):.0f} energy")
            if a.cash:
                parts.append(f"−${abs(a.cash):.0f}")
            sub = " · ".join(parts) or a.desc
            if a.aid == "sleep":
                continue
            self._btn(a.label, a.icon or "sparkle", sub, lambda _=False, aid=a.aid: self.ctrl.do_action(aid),
                      enabled=a.enabled, reason=a.reason)
        nxt = [ap for ap in s.appointments if ap.status == "pending" and ap.day == game.day]
        for ap in nxt:
            self._note(f"♥ {chars.get(ap.cid).name} is expecting you at {LOCATIONS[ap.location]['name']}, {clock.fmt_hour(ap.hour)}.",
                       theme.LOVE, 21)
        late = game.hour >= 23
        if late:
            self._note("It's late. Tomorrow is already coming.", theme.BAD, 21)
        if game.at_business() or game.location == "home":
            self._upkeep_section(game)
        if health.sick(s):
            self._note(f"You're sick: {s.player.sick_days} more day{'s' if s.player.sick_days > 1 else ''}. Rest somewhere warm.",
                       theme.BAD, 20)
        self.scroll.stretch()
        self._btn("Travel…", "map", "20 minutes between places", self.ctrl.open_map, footer=True)
        sleep = next((a for a in acts if a.aid == "sleep"), None)
        if sleep:
            self._btn(sleep.label, "zzz", sleep.desc, self.ctrl.sleep, accent=late or game.s.player.energy < 20, footer=True)
        else:
            self._btn("Head home to sleep", "zzz", "Travel home and end the day", self.ctrl.go_home_and_sleep, footer=True)
        self._icon_row(game)

    # ------------------------------------------------------------ arranging
    def show_arrange(self, game) -> None:
        self.mode = "arrange"
        sv = self.ctrl.sv
        self._reset("ARRANGING", "Make it yours")
        self._note("<b>Click</b> a piece to pick it up, move the mouse to carry it, <b>click</b> again to set it down. "
                   "<b>R</b>, right-click or the mouse wheel turns it. <b>Esc</b> puts it back.", theme.CREAM, 21)
        self._note("Keep the door, the queue and the places people work clear. Gold means it fits; red means it doesn't.",
                   theme.DIM, 19)
        self._section("IN THIS ROOM")
        for p in sorted(sv.placed, key=lambda p: p["m"]["info"].get("label", "")):
            label_ = p["m"]["info"].get("label", p["key"])
            self._btn(label_, "hands", "Pick it up", lambda _=False, k=p["key"]: sv.arrange_pick(k))
        self.scroll.stretch()
        self._btn("Decor shop", "brush", "Buy more pieces", lambda: self.ctrl.open_modal(
            "decor", tab=0 if game.at_business() else 1), footer=True)
        self._btn("Put everything back", "left", "Reset this room to how it started", self.ctrl.reset_arrange, footer=True)
        self._btn("Done", "check", "Keep this layout (Enter)", self.ctrl.end_arrange, accent=True, footer=True)

    # ------------------------------------------------------------ person
    def show_person(self, game, cid: str) -> None:
        self.mode = "person"
        s = game.s
        c = chars.get(cid)
        b = people.bond(s, cid)
        self._reset(c.name.upper(), c.role)
        pv = PortraitView(cid, {"Glowing": "happy", "Happy": "happy", "Hurt": "sad", "Cold": "sad"}.get(b.mood, "neutral"))
        pv.setMinimumHeight(UI.px(200))
        self.scroll.add(pv)
        self._note(f"<i>{c.tagline}</i>", theme.MUTED, 21)
        stage = b.stage if b.met else "Stranger"
        aff = people.level(s, cid)
        nxt = _next_stage_hint(game, cid)
        self._note(f"<b style='color:{c.accent}'>{stage}</b> · feeling {b.mood.lower()} · affection {aff:.0f}"
                   + (f"<br><span style='color:#a89888'>{nxt}</span>" if nxt else ""), theme.CREAM, 22)
        if c.romanceable:
            for f in ("trust", "comfort", "spark", "respect"):
                self.scroll.add(Bar(f.title(), getattr(b, f), FACET_COLORS[f]))
        else:
            self.scroll.add(Bar("Bond", b.friendship, FACET_COLORS["friendship"]))
        if b.met and aff >= 20:
            known = f"Loves: {', '.join(config.gift(g)['name'] for g in c.loves) or '—'}"
            self._note(known, theme.DIM, 19)
        if b.met and aff >= 30 and c.needs:
            self._note(f"Needs: {c.needs}", theme.DIM, 19)
        if c.romanceable and b.stage in ("Partner", "Engaged", "Married") and c.perk_desc:
            self._note(c.perk_desc, theme.GOOD, 19)
        self._section("TOGETHER")
        for a in game.person_actions(cid):
            sub = a.desc
            if a.minutes:
                sub = f"{a.minutes} min" + (f" · −${abs(a.cash):.0f}" if a.cash else "")
            self._btn(a.label, a.icon, sub, lambda _=False, aid=a.aid: self.ctrl.person_action(cid, aid), enabled=a.enabled,
                      reason=a.reason)
        if c.romanceable and b.stage in people.ROMANTIC_STAGES:
            self._btn("End things", "heartbreak", "Some endings are kinder than staying", lambda: self.ctrl.confirm_breakup(cid))
        self.scroll.stretch()
        self._btn("Back", "left", "", lambda: self.ctrl.refresh(), footer=True)

    # ------------------------------------------------------------ map
    def show_map(self, game) -> None:
        self.mode = "map"
        s = game.s
        self._reset("WHERE TO?", f"{clock.fmt_time(game.minute)} · each trip takes 20 minutes")
        for loc, info in LOCATIONS.items():
            if loc == game.location:
                continue
            if info.get("flag") and info["flag"] not in s.flags:
                continue
            ok, why = game.can_travel(loc)
            name = info["name"]
            if loc == "home":
                name = f"Home · {config.section('housing')[s.player.housing]['name']}"
            if loc == "shop":
                name = config.tier(s.business.tier)["name"]
            present = [chars.get(c).name for c in people.present_at(s, loc) if people.bond(s, c).met and c not in ("quill", "pendleton")]
            # Peek ahead 20 minutes: who'll be there when you arrive.
            sub = ", ".join(present) if present else ("Nobody you know" if ok else why)
            appt = next((a for a in s.appointments if a.status == "pending" and a.day == game.day and a.location == loc), None)
            if appt:
                sub = f"♥ {chars.get(appt.cid).name} at {clock.fmt_hour(appt.hour)} · " + sub
            icon = {"home": "home", "shop": "shop", "tavern": "mug", "market": "bag", "archive": "book", "docks": "boat",
                    "riverside": "leaf", "hilltop": "star", "bistro": "plate"}.get(loc, "map")
            self._btn(name, icon, sub, lambda _=False, l=loc: self.ctrl.travel(l), enabled=ok, reason=why)
        self.scroll.stretch()
        self._btn("Stay here", "left", "", lambda: self.ctrl.close_map(), footer=True)


def _next_stage_hint(game, cid: str) -> str:
    s = game.s
    b = people.bond(s, cid)
    c = chars.get(cid)
    if not b.met:
        return "You haven't really met."
    th = config.section("relationships")["stage_thresholds"]
    a = people.level(s, cid)
    if b.stage in ("Stranger", "Acquaintance") and a < th["Friend"]:
        return f"Friends at {th['Friend']}"
    if b.stage == "Friend" and a < th["Close"]:
        return f"Close at {th['Close']}"
    if c.romanceable and b.stage == "Close":
        return "Something is unspoken between you."
    if b.stage == "Dating":
        return "They're waiting to see if this is real."
    if b.stage == "Partner":
        if s.player.housing != "cottage":
            return "A future needs a home."
        if not s.player.has_ring:
            return "Perhaps a ring, someday."
        return f"Ready for a question, at affection {config.section('relationships')['engage_affection_required']}."
    return ""
