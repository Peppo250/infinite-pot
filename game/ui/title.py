"""Title screen and character creation, over Lantern Hill at dusk."""
from __future__ import annotations

import math
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from .. import audio
from ..content import characters as chars
from . import theme
from .skin import SKIN, portrait
from .widgets import UI, Panel, PixelButton, PortraitView, body_font, hrow, label, title_font

if TYPE_CHECKING:
    from .main_window import MainWindow


class Logo(QWidget):
    """The game's name, left-aligned over the menu: warm glow, crisp letters, a quiet tagline."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.t0 = time.time()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(33)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        t = time.time() - self.t0
        p.setOpacity(min(1.0, t / 1.5))
        f = title_font(56)
        p.setFont(f)
        fm = QFontMetrics(f)
        line_h = fm.height()
        glow = 0.5 + 0.5 * math.sin(t * 1.3)
        y = 0
        for word in ("INFINITE", "POT"):
            r = QRect(0, y, self.width(), line_h)
            for d, al in ((8, 26), (5, 46), (2, 80)):
                p.setPen(QColor(255, 160, 70, int(al * (0.6 + 0.4 * glow))))
                for dx, dy in ((-d, 0), (d, 0), (0, -d), (0, d)):
                    p.drawText(r.translated(dx, dy), Qt.AlignLeft | Qt.AlignVCenter, word)
            p.setPen(QColor(24, 10, 14))
            p.drawText(r.translated(5, 5), Qt.AlignLeft | Qt.AlignVCenter, word)
            p.setPen(QColor(255, 232, 180))
            p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, word)
            y += line_h + UI.px(6)
        # A brass rule and the tagline.
        p.setOpacity(max(0.0, min(1.0, (t - 0.8) / 1.2)))
        y += UI.px(8)
        p.fillRect(QRect(0, y, UI.px(300), UI.px(3)), QColor(208, 160, 80))
        p.fillRect(QRect(0, y + UI.px(3), UI.px(300), UI.px(1)), QColor(60, 34, 20))
        y += UI.px(14)
        p.setFont(body_font(32))
        sub = QRect(0, y, self.width(), UI.px(44))
        p.setPen(QColor(16, 8, 12, 220))
        p.drawText(sub.translated(2, 2), Qt.AlignLeft | Qt.AlignVCenter, "Build a business. Build a life.")
        p.setPen(theme.CREAM)
        p.drawText(sub, Qt.AlignLeft | Qt.AlignVCenter, "Build a business. Build a life.")
        p.end()


class LookCard(QWidget):
    def __init__(self, i: int, on_pick, parent=None) -> None:
        super().__init__(parent)
        self.i = i
        self.on_pick = on_pick
        self.selected = False
        self.hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def enterEvent(self, ev) -> None:
        self.hover = True
        self.update()

    def leaveEvent(self, ev) -> None:
        self.hover = False
        self.update()

    def mousePressEvent(self, ev) -> None:
        audio.sfx("select")
        self.on_pick(self.i)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        SKIN.nine(p, self.rect(), "button_accent" if self.selected else "button_hover" if self.hover else "button_normal", 3)
        img = portrait(f"player_{self.i}", "happy" if self.selected else "neutral")
        s = min(self.width(), self.height()) - UI.px(12)
        sc = max(1, s // 64)
        sz = 64 * sc
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRect((self.width() - sz) // 2, (self.height() - sz) // 2, sz, sz), img)
        p.end()


class TitleScreen(QWidget):
    def __init__(self, win: "MainWindow") -> None:
        super().__init__(win.canvas)
        self.win = win
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.logo = Logo(self)
        self.menu = Panel(self)
        self.new_panel = Panel(self, title="A NEW LIFE IN OAKHAVEN")
        self.version = label("v1.0 · a game about enough", 18, theme.DIM)
        self.version.setParent(self)
        self._build_menu()
        self._build_new()
        self.new_panel.hide()
        self.hide()

    def _build_menu(self) -> None:
        lay = self.menu.lay
        self.btn_continue = PixelButton("Continue", "play", "", accent=True)
        self.btn_continue.clicked.connect(self.win.continue_game)
        b_new = PixelButton("New game", "sparkle")
        b_new.clicked.connect(self.show_new)
        b_load = PixelButton("Load", "book")
        b_load.clicked.connect(self.win.open_load)
        b_sand = PixelButton("Sandbox", "star")
        b_sand.setToolTip("Jump to any stage of the game with any stats (for testing)")
        b_sand.clicked.connect(self.win.open_sandbox)
        b_set = PixelButton("Settings", "gear")
        b_set.clicked.connect(self.win.open_settings)
        b_quit = PixelButton("Quit", "close")
        b_quit.clicked.connect(self.win.close)
        for b in (self.btn_continue, b_new, b_load, b_sand, b_set, b_quit):
            b.font_size = 26
            b.fixed_h = 48
            lay.addWidget(b)
        self.btn_continue.font_size = 28
        lay.setSpacing(UI.px(10))

    def _build_new(self) -> None:
        lay = self.new_panel.lay
        lay.addWidget(label("Your grandmother left you a black iron pot that is never empty, and a note. "
                            "You've come to the town she was born in, with sixty dollars and a borrowed cart.", 23, theme.CREAM))
        lay.addWidget(label("YOUR NAME", 9, theme.GOLD, kind="title"))
        self.name = QLineEdit("Rin")
        self.name.setMaxLength(14)
        self.name.setStyleSheet("QLineEdit { background: rgba(20,14,18,220); color: rgb(250,240,220); border: 2px solid rgb(176,128,64);"
                                " padding: 4px 8px; }")
        lay.addWidget(self.name)
        lay.addWidget(label("YOU", 9, theme.GOLD, kind="title"))
        row = QWidget()
        row.setAttribute(Qt.WA_TranslucentBackground)
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        self.cards = []
        for i in range(len(chars.PLAYER_LOOKS)):
            c = LookCard(i, self.pick_look)
            self.cards.append(c)
            rl.addWidget(c)
        lay.addWidget(row, 1)
        lay.addWidget(label("CALL ME", 9, theme.GOLD, kind="title"))
        self.pron_btns = []
        prow = []
        for pr in ("they", "she", "he"):
            b = PixelButton(f"{pr}/{chars.PRONOUNS[pr]['obj']}", "")
            b.clicked.connect(lambda _=False, x=pr: self.pick_pronoun(x))
            self.pron_btns.append((pr, b))
            prow.append(b)
        lay.addWidget(hrow(*prow))
        back = PixelButton("Back", "left")
        back.clicked.connect(self.show_menu)
        go = PixelButton("Begin", "flame", "Day 1. Lamp Street. First light.", accent=True)
        go.clicked.connect(self.begin)
        lay.addWidget(hrow(back, go))
        self.look = 0
        self.pronoun = "they"
        self.pick_look(0)
        self.pick_pronoun("they")

    def pick_look(self, i: int) -> None:
        self.look = i
        for c in self.cards:
            c.selected = c.i == i
            c.update()

    def pick_pronoun(self, pr: str) -> None:
        self.pronoun = pr
        for key, b in self.pron_btns:
            b.accent = key == pr
            b.update()

    def begin(self) -> None:
        name = self.name.text().strip() or "Rin"
        audio.sfx("chime")
        self.win.start_new(name, self.look, self.pronoun)

    def show_new(self) -> None:
        self.menu.hide()
        self.logo.hide()
        self.new_panel.show()
        self.name.setFocus()
        self.name.selectAll()

    def show_menu(self) -> None:
        self.new_panel.hide()
        self.menu.show()
        self.logo.show()

    def refresh(self) -> None:
        has = self.win.has_autosave()
        self.btn_continue.setVisible(has)
        self.layout_children()

    def layout_children(self) -> None:
        W, H = self.width(), self.height()
        left = int(W * 0.06)
        self.logo.setGeometry(left, int(H * 0.08), int(W * 0.5), int(H * 0.36))
        mw = UI.px(380)
        n = sum(1 for b in self.menu.findChildren(PixelButton) if not b.isHidden())
        mh = UI.px(30) + n * UI.px(58)
        self.menu.setGeometry(left - UI.px(10), int(H * 0.46), mw, mh)
        self.menu.update_margins()
        nw, nh = int(min(W * 0.7, UI.px(900))), int(H * 0.78)
        self.new_panel.setGeometry((W - nw) // 2, (H - nh) // 2, nw, nh)
        self.new_panel.update_margins()
        self.name.setFont(body_font(28))
        self.version.setGeometry(UI.px(16), H - UI.px(40), UI.px(400), UI.px(30))

    def resizeEvent(self, ev) -> None:
        self.layout_children()

    def paintEvent(self, ev) -> None:
        # A soft dusk shade down the left, so the logo and menu read over the scene.
        from PySide6.QtGui import QLinearGradient
        p = QPainter(self)
        W, H = self.width(), self.height()
        if self.menu.isVisible():
            g = QLinearGradient(0, 0, W * 0.55, 0)
            g.setColorAt(0.0, QColor(12, 7, 10, 215))
            g.setColorAt(0.6, QColor(12, 7, 10, 120))
            g.setColorAt(1.0, QColor(12, 7, 10, 0))
            p.fillRect(QRect(0, 0, int(W * 0.55), H), g)
        else:
            p.fillRect(self.rect(), QColor(10, 6, 9, 140))
        p.end()
