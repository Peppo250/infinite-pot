"""The top bar: the two sides of your life at a glance."""
from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QHBoxLayout, QWidget

from ..core import business as biz
from ..core import clock, config, people
from ..content import characters as chars
from . import theme
from .skin import SKIN
from .widgets import UI, IconButton, IconText, Meter, PortraitView, body_font, title_font

WEATHER_ICON = {"Clear": "sun", "Cloudy": "cloud", "Rain": "rain", "Storm": "storm", "Fog": "fog", "Snow": "snow"}


class CashLabel(QWidget):
    """Counts up and down when money moves; flashes green or red."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.value = 0.0
        self.shown = 0.0
        self.flash = 0.0
        self.col = theme.GOOD
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.setToolTip("Cash on hand")

    def set_value(self, v: float) -> None:
        if abs(v - self.value) > 0.004:
            self.col = theme.GOOD if v > self.value else theme.BAD
            self.flash = 1.0
            self.timer.start(30)
        self.value = v

    def _tick(self) -> None:
        d = self.value - self.shown
        if abs(d) < 0.01 and self.flash <= 0:
            self.shown = self.value
            self.timer.stop()
        else:
            self.shown += d * 0.18 if abs(d) > 0.5 else d
            self.flash = max(0.0, self.flash - 0.03)
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(UI.px(150), UI.px(34))

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        isz = SKIN.icon_size()
        SKIN.draw_icon(p, "coin", 0, (self.height() - isz) / 2, isz)
        f = body_font(30)
        p.setFont(f)
        txt = f"${self.shown:,.2f}" if abs(self.shown) < 10000 else f"${self.shown:,.0f}"
        r = QRect(isz + UI.px(6), 0, self.width(), self.height())
        p.setPen(QColor(20, 12, 16, 180))
        p.drawText(r.translated(2, 2), Qt.AlignLeft | Qt.AlignVCenter, txt)
        c = theme.CREAM if self.value >= 0 else theme.BAD
        if self.flash > 0:
            c = QColor(int(c.red() + (self.col.red() - c.red()) * self.flash), int(c.green() + (self.col.green() - c.green()) * self.flash),
                       int(c.blue() + (self.col.blue() - c.blue()) * self.flash))
        p.setPen(c)
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.end()


class TopBar(QWidget):
    open_journal = Signal()
    open_business = Signal()
    open_menu = Signal()
    speed_changed = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        lay = QHBoxLayout(self)
        self.lay = lay
        self.shop = IconText("shop", "", theme.GOLD, 24)
        self.shop.setToolTip("Your business")
        self.cash = CashLabel()
        self.energy = Meter("energy", QColor(255, 206, 80), tip="Energy: work and late nights drain it; sleep restores it.")
        self.energy.warn_below = 25
        self.rep = Meter("star", QColor(130, 190, 255), tip="Standing: what Oakhaven thinks of your food. It drifts toward how happy you make people.")
        self.hearth = Meter("flame", QColor(255, 120, 70), tip="Hearth: your life outside the shop. The pot cooks with it.")
        self.hearth.warn_below = 25
        self.clock = IconText("sun", "", theme.CREAM, 24)
        self.partner = PortraitView("", "happy", frame=False)
        self.partner.setToolTip("")
        self.partner.hide()
        self.speeds = []
        for i, (ic, tip) in enumerate((("pause", "Pause"), ("play", "Normal speed"), ("fast", "Fast"), ("faster", "Fastest"))):
            b = IconButton(ic, tip)
            b.clicked.connect(lambda _=False, k=i: self.speed_changed.emit(k))
            self.speeds.append(b)
        self.btn_journal = IconButton("book", "Journal (J)")
        self.btn_journal.clicked.connect(self.open_journal.emit)
        self.btn_menu = IconButton("gear", "Menu (Esc)")
        self.btn_menu.clicked.connect(self.open_menu.emit)
        lay.addWidget(self.shop, 3)
        lay.addWidget(self.cash, 2)
        lay.addWidget(self.energy, 2)
        lay.addWidget(self.rep, 2)
        lay.addWidget(self.hearth, 2)
        lay.addWidget(self.clock, 5)
        for b in self.speeds:
            lay.addWidget(b)
        lay.addWidget(self.partner)
        lay.addWidget(self.btn_journal)
        lay.addWidget(self.btn_menu)
        self.relayout()

    def relayout(self) -> None:
        m = 7 * SKIN.scale + UI.px(4)
        self.lay.setContentsMargins(m, UI.px(4), m, UI.px(4))
        self.lay.setSpacing(UI.px(12))
        s = UI.px(46)
        self.partner.setFixedSize(s, s)
        for b in self.speeds + [self.btn_journal, self.btn_menu]:
            b.setFixedSize(UI.px(40), UI.px(40))

    def show_speeds(self, on: bool, current: int) -> None:
        for i, b in enumerate(self.speeds):
            b.setVisible(on)
            b.toggled_on = i == current
            b.update()

    def update_from(self, game, display_minute: float | None = None) -> None:
        s = game.s
        t = config.tier(s.business.tier)
        self.shop.set(t["name"])
        self.shop.setToolTip(f"{t['name']} — {t['blurb']}")
        self.cash.set_value(s.player.cash)
        self.energy.set_value(s.player.energy)
        if s.player.sick_days > 0:
            self.energy.color = QColor(150, 200, 110)
            self.energy.setToolTip(f"Energy {s.player.energy:.0f} · SICK ({s.player.sick_cause or 'a chill'}), "
                                   f"{s.player.sick_days} more day(s): you tire faster and serve slower. Rest somewhere warm.")
        else:
            self.energy.color = QColor(255, 206, 80)
            self.energy.setToolTip("Energy: work, chores and late nights drain it; sleep restores it. "
                                   "Early on, a day at the pot will empty you.")
        self.rep.set_value(s.business.reputation)
        self.hearth.set_value(s.player.hearth)
        h = s.player.hearth
        warmth = "golden" if h >= 75 else "warm" if h >= 50 else "pale" if h >= 30 else "cold"
        self.hearth.setToolTip(f"Hearth {h:.0f}: the pot burns {warmth}. Time with people, rest and kept promises feed it; "
                               f"overwork, loneliness and broken promises drain it.")
        minute = display_minute if display_minute is not None else s.world.minute
        day_icon = "moon" if clock.daylight(minute, game.day) < 0.3 else WEATHER_ICON.get(s.world.weather, "sun")
        self.clock.icon = day_icon
        fest = clock.festival(game.day)
        extra = f" · {fest['name']}" if fest else ""
        if s.player.sick_days > 0:
            extra += " · Sick"
        if s.flags.get("sandbox"):
            extra += " · Sandbox"
        self.clock.set(f"{clock.fmt_time(int(minute))} · Day {game.day} · {clock.weekday(game.day)[:3]} · "
                       f"{clock.season(game.day)} {clock.day_of_season(game.day)}{extra}")
        self.clock.setToolTip(f"{s.world.weather}. Tomorrow: {s.world.tomorrow_weather}. {s.world.climate}.")
        pid = people.main_partner(s)
        if pid:
            b = people.bond(s, pid)
            self.partner.set(pid, "happy" if b.mood in ("Glowing", "Happy") else "sad" if b.mood in ("Hurt", "Cold") else "neutral")
            self.partner.setToolTip(f"{chars.get(pid).name} — {b.stage}, feeling {b.mood.lower()}. Affection {people.level(s, pid):.0f}")
            self.partner.show()
        else:
            self.partner.hide()

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        SKIN.nine(p, self.rect(), "panel_dark", 7)
        p.end()
