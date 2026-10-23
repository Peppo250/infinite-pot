"""The ending: a short sequence of slides told over the places of your life."""
from __future__ import annotations

import math
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QWidget

from .. import audio
from ..content import endings
from . import theme
from .skin import SKIN
from .widgets import UI, PixelButton, body_font, title_font

if TYPE_CHECKING:
    from ..core.game import Game
    from .main_window import MainWindow

SCENE_FOR = {"business": None, "tavern": "tavern", "porch": "porch", "home": "cottage", "riverside": "riverside",
             "hilltop": "hilltop"}


class EndingScreen(QWidget):
    def __init__(self, win: "MainWindow") -> None:
        super().__init__(win.canvas)
        self.win = win
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.slides: list[dict] = []
        self.i = 0
        self.line = 0
        self.chars = 0.0
        self.stats: list[tuple[str, str]] = []
        self.title = ""
        self.done = False
        self.btn = PixelButton("Return to title", "home", accent=True)
        self.btn.setParent(self)
        self.btn.clicked.connect(self.win.show_title)
        self.btn.hide()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._last = time.perf_counter()
        self.hide()

    def begin(self, game: "Game") -> None:
        self.game = game
        eid = game.s.ending or "simmering"
        self.eid = eid
        self.slides = endings.epilogue(game, eid)
        self.title = endings.TITLES[eid][0]
        self.stats = endings.summary_stats(game)
        self.i = 0
        self.line = 0
        self.chars = 0.0
        self.done = False
        self.btn.hide()
        self._show_slide()
        self.show()
        self.raise_()
        self.setFocus()
        self.timer.start(16)
        audio.music("romance" if eid in ("quiet_life", "tycoon", "full_table", "little_cart") else "home")
        audio.AUDIO.ambience({})

    def _show_slide(self) -> None:
        if self.i >= len(self.slides):
            return
        loc = self.slides[self.i]["location"]
        g = self.game
        biz_scene = {0: "street", 1: "street", 2: "stall", 3: "shop", 4: "restaurant"}[g.s.business.tier]
        sid = SCENE_FOR.get(loc) or biz_scene
        sv = self.win.sv
        sv.set_scene(sid, lambda r: self.win.game_screen.req(r) if self.win.game_screen.game else True)
        sv.actors = []
        minute = {"porch": 19 * 60 + 40, "tavern": 21 * 60, "hilltop": 20 * 60 + 30}.get(loc, 18 * 60 + 30)
        weather = "Rain" if self.eid in ("quiet_life", "lonely_success") and loc == "porch" else "Clear"
        sv.set_clock(minute, g.day, weather)
        sv.desat = 0.35 if self.eid in ("lonely_success", "bankrupt", "burnout") else 0.0
        from ..core import people
        if sid == "tavern":
            # The people slide: the friends you made, around the fire.
            for sp_ in sv.spots("keeper")[:1]:
                sv.place("garrick", sp_)
            guests = [c for c in ("barnaby", "lily", "martha", "toby", "sebastian") if people.level(g.s, c) >= 30]
            for cid, sp_ in zip(guests, sv.spots("guest")):
                sv.place(cid, sp_)
        spots = sv.spots("swing") or sv.spots("bench") or sv.spots("couch") or sv.spots("arrive")
        if spots:
            sv.place(f"player_{g.s.player.look}", spots[0])
            sp = people.spouse(g.s)
            if sp and self.eid not in ("lonely_success",) and len(spots) > 1:
                sv.place(sp, spots[1])
        self.line = 0
        self.chars = 0.0

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        self.win.sv.set_clock(self.win.sv.minute + dt * 2.0, self.game.day, self.win.sv.weather)
        if not self.done and self.i < len(self.slides):
            lines = self.slides[self.i]["lines"]
            if self.line < len(lines):
                self.chars += dt * 34
                if self.chars >= len(lines[self.line]) + 40:
                    self.line += 1
                    self.chars = 0.0
        audio.AUDIO.tick(dt)
        self.update()

    def mousePressEvent(self, ev) -> None:
        self.advance()

    def keyPressEvent(self, ev) -> None:
        if ev.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.advance()

    def advance(self) -> None:
        if self.done:
            return
        lines = self.slides[self.i]["lines"]
        if self.line < len(lines):
            if self.chars < len(lines[self.line]):
                self.chars = len(lines[self.line])
            else:
                self.line += 1
                self.chars = 0.0
            return
        self.i += 1
        if self.i >= len(self.slides):
            self.done = True
            self.btn.show()
            self.resizeEvent(None)
            audio.sfx("chime", 0.6)
            return
        self._show_slide()

    def resizeEvent(self, ev) -> None:
        W, H = self.width(), self.height()
        self.btn.setGeometry((W - UI.px(320)) // 2, H - UI.px(90), UI.px(320), UI.px(52))

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        W, H = self.width(), self.height()
        if self.done:
            p.fillRect(self.rect(), QColor(10, 6, 12, 190))
            p.setFont(title_font(24))
            p.setPen(theme.GOLD)
            p.drawText(QRect(0, int(H * 0.08), W, UI.px(60)), Qt.AlignCenter, self.title)
            p.setFont(body_font(30))
            p.setPen(theme.CREAM)
            p.drawText(QRect(0, int(H * 0.08) + UI.px(60), W, UI.px(44)), Qt.AlignCenter, endings.TITLES[self.eid][1])
            y = int(H * 0.28)
            p.setFont(body_font(28))
            for name, val in self.stats:
                p.setPen(theme.MUTED)
                p.drawText(QRect(0, y, W // 2 - UI.px(10), UI.px(36)), Qt.AlignRight | Qt.AlignVCenter, name)
                p.setPen(theme.CREAM)
                p.drawText(QRect(W // 2 + UI.px(10), y, W // 2, UI.px(36)), Qt.AlignLeft | Qt.AlignVCenter, val)
                y += UI.px(38)
            p.end()
            return
        if self.i >= len(self.slides):
            p.end()
            return
        sl = self.slides[self.i]
        # Letterbox bars for a cinematic feel.
        bar = int(H * 0.09)
        p.fillRect(QRect(0, 0, W, bar), QColor(6, 4, 8, 235))
        p.fillRect(QRect(0, H - int(H * 0.34), W, int(H * 0.34)), QColor(6, 4, 8, 200))
        p.setFont(title_font(16))
        p.setPen(theme.GOLD)
        p.drawText(QRect(0, 0, W, bar), Qt.AlignCenter, sl["title"])
        f = body_font(31)
        f.setItalic(True)
        p.setFont(f)
        y = H - int(H * 0.32)
        tw = int(W * 0.7)
        x = (W - tw) // 2
        for k, line in enumerate(sl["lines"]):
            if k > self.line:
                break
            shown = line if k < self.line else line[:int(self.chars)]
            r = QFontMetrics(f).boundingRect(QRect(x, y, tw, 1000), Qt.TextWordWrap, line)
            p.setPen(QColor(10, 6, 12, 200))
            p.drawText(QRect(x + 2, y + 2, tw, r.height()), Qt.TextWordWrap, shown)
            p.setPen(theme.CREAM)
            p.drawText(QRect(x, y, tw, r.height()), Qt.TextWordWrap, shown)
            y += r.height() + UI.px(10)
        p.setFont(body_font(20))
        p.setPen(QColor(200, 180, 160, int(120 + 100 * math.sin(time.time() * 3))))
        p.drawText(QRect(0, H - UI.px(36), W - UI.px(20), UI.px(30)), Qt.AlignRight, "click to continue")
        p.end()
