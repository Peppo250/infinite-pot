"""The sandbox panel: pick a stage of life and any numbers, then jump there (F10 in game)."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QWidget

from ..core import config, debug
from ..core.game import LOCATIONS
from . import theme
from .widgets import UI, Panel, PixelButton, ScrollColumn, hrow, label

if TYPE_CHECKING:
    from .game_screen import GameScreen

NUMBERS = [  # key, label, step, big step, lo, hi
    ("day", "Day", 1, 10, 1, 120),
    ("hour", "Hour", 0.5, 3, 6, 25.5),
    ("cash", "Cash", 50, 1000, -400, 100000),
    ("energy", "Energy", 5, 25, 0, 100),
    ("hearth", "Hearth", 5, 25, 0, 100),
    ("rep", "Standing", 5, 25, 0, 100),
    ("staff", "Staff", 1, 2, 0, 4),
    ("sick", "Sick days", 1, 2, 0, 4),
]
CYCLES = [
    ("tier", "Business", lambda v: f"{v} · {config.tier(v)['short']}"),
    ("housing", "Home", lambda v: {"cot": "Cot", "room": "Rented room", "cottage": "Willow Cottage"}[v]),
    ("phase", "Moment", lambda v: {"morning": "Morning (planning)", "free": "Free time", "service": "Mid-service"}[v]),
    ("location", "Where (free time)", lambda v: LOCATIONS[v]["name"]),
    ("weather", "Weather", str),
    ("upgrades", "Fittings", lambda v: {"none": "Keep as is", "this tier": "Everything up to this tier", "all": "Everything"}[v]),
    ("partner", "Partner", lambda v: v.title() if v else "Nobody"),
    ("partner_stage", "Partner stage", str),
    ("mess", "Mess", lambda v: {"as is": "Keep as is", "clean": "Spotless", "messy": "Filthy"}[v]),
    ("projects", "Projects", lambda v: {"none": "Keep as is", "all": "All done"}[v]),
]
TOGGLES = [
    ("furniture", "All home furniture"),
    ("decor", "One of every decor piece"),
    ("friends", "Friends with everyone"),
    ("rival", "Sebastian has arrived"),
]

PRESETS = {
    "Day 1 pushcart": {"tier": 0, "housing": "cot", "day": 1, "cash": 60, "energy": 90, "hearth": 45, "rep": 25},
    "Food cart, week 2": {"tier": 1, "housing": "room", "day": 9, "cash": 180, "rep": 34, "upgrades": "this tier"},
    "Market stall": {"tier": 2, "housing": "room", "day": 20, "cash": 600, "rep": 45, "staff": 1, "upgrades": "this tier"},
    "The shop": {"tier": 3, "housing": "cottage", "day": 40, "cash": 2200, "rep": 58, "staff": 2, "upgrades": "this tier",
                 "furniture": True, "partner": "clara", "partner_stage": "Partner"},
    "The restaurant": {"tier": 4, "housing": "cottage", "day": 70, "cash": 9000, "rep": 72, "staff": 4, "upgrades": "all",
                       "furniture": True, "decor": True, "partner": "sarah", "partner_stage": "Married", "rival": True,
                       "projects": "all"},
    "Winter on the cot": {"tier": 1, "housing": "cot", "day": 100, "weather": "Snow", "cash": 120, "energy": 40},
}


class DebugModal(Panel):
    def __init__(self, ctrl: "GameScreen", live: bool, on_start: Optional[Callable[[dict], None]] = None) -> None:
        super().__init__(kind="dark")
        self.ctrl = ctrl
        self.live = live and ctrl.game is not None
        self.on_start = on_start
        self.opts: dict[str, Any] = debug.options_from(ctrl.game) if self.live else dict(debug.DEFAULTS)
        from .modals import _title_row
        _title_row(self, "SANDBOX · JUMP ANYWHERE" if not self.live else "SANDBOX · BEND THIS GAME (F10)", ctrl.close_modal)
        self.lay.addWidget(label("For testing: choose a stage of the game and any numbers, then jump straight there. "
                                 + ("Sandbox games never touch your autosave." if not self.live else
                                    "This changes the game you're playing; it stops autosaving until you load a normal save."),
                                 20, theme.MUTED))
        self.body = ScrollColumn()
        self.lay.addWidget(self.body, 1)
        self.vals: dict[str, Any] = {}
        self.build()
        go = PixelButton("Apply to this game" if self.live else "Start sandbox", "flame", "", accent=True)
        go.clicked.connect(self.go)
        cancel = PixelButton("Close", "close")
        cancel.clicked.connect(ctrl.close_modal)
        self.lay.addWidget(hrow(cancel, go))

    def build(self) -> None:
        self.body.clear()
        self.body.add(label("PRESETS", 10, theme.GOLD, kind="title"))
        row, n = [], 0
        for name, p in PRESETS.items():
            b = PixelButton(name, "star", size=20, height=36)
            b.clicked.connect(lambda _=False, pp=p: self.preset(pp))
            row.append(b)
            n += 1
            if n % 3 == 0:
                self.body.add(hrow(*row))
                row = []
        if row:
            self.body.add(hrow(*row))
        self.body.add(label("WHERE AND WHEN", 10, theme.GOLD, kind="title"))
        grid = QWidget()
        grid.setAttribute(Qt.WA_TranslucentBackground)
        gl = QGridLayout(grid)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setHorizontalSpacing(UI.px(10))
        gl.setVerticalSpacing(UI.px(4))
        r = 0
        for key, name, fmt in CYCLES:
            gl.addWidget(label(name, 20, theme.CREAM), r, 0)
            b = PixelButton(fmt(self.opts[key]), "right", size=20, height=34)
            b.clicked.connect(lambda _=False, k=key, bb=b, f=fmt: self.cycle(k, bb, f))
            gl.addWidget(b, r, 1, 1, 3)
            r += 1
        for key, name, step, big, lo, hi in NUMBERS:
            gl.addWidget(label(name, 20, theme.CREAM), r, 0)
            val = label(self._fmt(key), 22, theme.GOLD)
            self.vals[key] = val
            btns = []
            for d in (-big, -step, step, big):
                b = PixelButton(f"{'+' if d > 0 else '−'}{abs(d):g}", "", size=18, height=32)
                b.setFixedWidth(UI.px(70))
                b.clicked.connect(lambda _=False, k=key, dd=d, l_=lo, h_=hi: self.bump(k, dd, l_, h_))
                btns.append(b)
            gl.addWidget(hrow(btns[0], btns[1], val, btns[2], btns[3]), r, 1, 1, 3)
            r += 1
        self.body.add(grid)
        self.body.add(label("EXTRAS", 10, theme.GOLD, kind="title"))
        for key, name in TOGGLES:
            b = PixelButton(("[on]  " if self.opts.get(key) else "[off] ") + name, "check", size=20, height=34)
            b.clicked.connect(lambda _=False, k=key, bb=b, nm=name: self.toggle(k, bb, nm))
            self.body.add(b)
        self.body.stretch()

    def _fmt(self, key: str) -> str:
        v = self.opts[key]
        if key == "hour":
            h = float(v)
            return f"{int(h) % 24:02d}:{int(round((h % 1) * 60)):02d}"
        if key == "cash":
            return f"${float(v):,.0f}"
        return f"{float(v):g}"

    def preset(self, p: dict) -> None:
        self.opts = dict(debug.DEFAULTS, **p)
        self.build()

    def cycle(self, key: str, btn: PixelButton, fmt) -> None:
        ch = debug.CHOICES[key]
        cur = self.opts[key]
        i = ch.index(cur) if cur in ch else -1
        self.opts[key] = ch[(i + 1) % len(ch)]
        btn.setText(fmt(self.opts[key]))
        btn.update()

    def bump(self, key: str, d: float, lo: float, hi: float) -> None:
        self.opts[key] = max(lo, min(hi, float(self.opts[key]) + d))
        self.vals[key].setText(self._fmt(key))

    def toggle(self, key: str, btn: PixelButton, name: str) -> None:
        self.opts[key] = not self.opts.get(key)
        btn.setText(("[on]  " if self.opts[key] else "[off] ") + name)
        btn.update()

    def go(self) -> None:
        if self.live:
            g = self.ctrl.game
            g.s.flags["sandbox"] = 1
            try:
                out = debug.apply(g, self.opts)
            except Exception as e:  # pragma: no cover - a sandbox should never crash the game
                self.ctrl.toast(f"Sandbox: {e}", "bad")
                return
            self.ctrl.close_modal()
            self.ctrl.daycard.stop()
            self.ctrl.map_open = False
            self.ctrl.scene_id = ""
            self.ctrl.disp_minute = g.minute
            self.ctrl.toast("  ·  ".join(out), "good", "star")
            self.ctrl.refresh()
        elif self.on_start:
            self.on_start(dict(self.opts))
