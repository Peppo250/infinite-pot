"""The window: one canvas, three screens (title, game, ending), saves and settings."""
from __future__ import annotations

import json
import os
import time
from typing import Optional

from PySide6.QtCore import QStandardPaths, Qt, QTimer
from PySide6.QtGui import QIcon, QImage, QKeyEvent, QPixmap
from PySide6.QtWidgets import QMainWindow, QMessageBox

from .. import audio
from ..core import config
from ..core.game import Game
from ..render import assets
from ..render3d.canvas3d import OffscreenCanvas, VoxelCanvas
from ..render3d.stage import Stage
from . import theme
from .ending import EndingScreen
from .game_screen import GameScreen
from .modals import SaveModal, SettingsModal
from .title import TitleScreen
from .widgets import UI

DEFAULT_SETTINGS = {"music": 0.55, "sfx": 0.7, "amb": 0.6, "text_speed": 5, "bloom": True, "rays": True, "dof": True,
                    "grain": True, "shadows": True, "fullscreen": False}


def data_dir() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or os.path.join(assets.ROOT, "userdata")
    d = os.path.join(base, "InfinitePot")
    os.makedirs(os.path.join(d, "saves"), exist_ok=True)
    return d


class MainWindow(QMainWindow):
    def __init__(self, use_gl: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("Infinite Pot")
        icon = assets.path("ui", "icons", "flame.png")
        if os.path.exists(icon):
            pm = QPixmap(icon).scaled(64, 64, Qt.KeepAspectRatio, Qt.FastTransformation)
            self.setWindowIcon(QIcon(pm))
        theme.init()
        self.settings = self._load_settings()
        self.sv = Stage()
        self.canvas = VoxelCanvas(self.sv) if use_gl else OffscreenCanvas(self.sv)
        self.setCentralWidget(self.canvas)
        self.resize(1600, 900)
        self.setMinimumSize(1100, 640)
        UI.set_height(900)
        self.title_screen = TitleScreen(self)
        self.game_screen = GameScreen(self)
        self.ending_screen = EndingScreen(self)
        self.mode = "title"
        audio.AUDIO.init()
        self.apply_settings(self.settings)
        # Show the title once the event loop runs, unless a game has already been started by then.
        QTimer.singleShot(0, lambda: self.show_title() if self.mode == "title" else None)

    # ------------------------------------------------------------ settings
    def _settings_path(self) -> str:
        return os.path.join(data_dir(), "settings.json")

    def _load_settings(self) -> dict:
        s = dict(DEFAULT_SETTINGS)
        try:
            with open(self._settings_path(), "r", encoding="utf-8") as fh:
                s.update(json.load(fh))
        except (OSError, ValueError):
            pass
        return s

    def apply_settings(self, s: dict) -> None:
        self.settings = s
        audio.AUDIO.set_volumes(s["music"], s["sfx"], s["amb"])
        for k in ("bloom", "rays", "dof", "grain", "shadows"):
            self.canvas.quality[k] = bool(s.get(k, True))
        if s.get("fullscreen") and not self.isFullScreen():
            self.showFullScreen()
        elif not s.get("fullscreen") and self.isFullScreen():
            self.showNormal()
        try:
            with open(self._settings_path(), "w", encoding="utf-8") as fh:
                json.dump(s, fh)
        except OSError:
            pass

    def open_settings(self) -> None:
        host = self.game_screen.modal
        host.open(SettingsModal(self.game_screen, dict(self.settings), self.apply_settings), (0.44, 0.7))
        host.show()
        host.raise_()

    # ------------------------------------------------------------ screens
    def show_title(self) -> None:
        self.game_screen.modal.close_modal(silent=True)
        self.game_screen.hide()
        self.game_screen.game = None
        self.ending_screen.hide()
        self.ending_screen.timer.stop()
        self.mode = "title"
        self.canvas.stage = None
        self.sv.set_scene("hilltop", lambda r: True, view="title")
        self.sv.actors = []
        # Two figures on Lantern Hill, watching the valley light up.
        # Turned toward the camera (and a little toward each other), so the title shows faces, not backs.
        for key, sp, ang, (dx, dz) in zip(("player_0", "clara"), self.sv.spots("crest"), (70.0, 20.0), ((-5, 3), (5, -4))):
            self.sv.place(key, [sp[0] + dx, sp[1] + dz, ang] + list(sp[3:]))
        self.sv.set_clock(18 * 60 + 5, 22, "Clear")
        self.sv.desat = 0.0
        self.title_screen.setGeometry(self.canvas.rect())
        self.title_screen.show()
        self.title_screen.raise_()
        self.title_screen.show_menu()
        self.title_screen.refresh()
        audio.AUDIO.music("home")
        audio.AUDIO.ambience({"night": 0.4, "wind": 0.25})
        self._title_t0 = time.time()
        if not hasattr(self, "_title_timer"):
            self._title_timer = QTimer(self)
            self._title_timer.timeout.connect(self._title_tick)
        self._title_timer.start(33)

    def _title_tick(self) -> None:
        if self.mode != "title":
            self._title_timer.stop()
            return
        t = time.time() - self._title_t0
        # Dusk slides gently into night behind the menu.
        self.sv.set_clock(18 * 60 + 5 + min(60, t * 0.5), 22, "Clear")   # a long, slow golden hour
        audio.AUDIO.tick(0.033)

    def start_new(self, name: str, look: int, pronoun: str) -> None:
        g = Game(name=name, look=look, pronoun=pronoun)
        self._enter_game(g, fresh=True)

    def _enter_game(self, g: Game, fresh: bool) -> None:
        self.title_screen.hide()
        self.ending_screen.hide()
        self.mode = "game"
        self.game_screen.begin(g, fresh)
        self.game_screen.layout()
        self.canvas.setFocus()

    def show_ending(self, g: Game) -> None:
        if self.mode == "ending":
            return
        self.mode = "ending"
        self.game_screen.hide()
        self.canvas.stage = None
        self.ending_screen.setGeometry(self.canvas.rect())
        self.ending_screen.begin(g)
        try:
            os.remove(self._slot_path(0))
        except OSError:
            pass

    # ------------------------------------------------------------ saves
    def _slot_path(self, i: int) -> str:
        return os.path.join(data_dir(), "saves", f"slot{i}.json")

    def slot_info(self, i: int) -> dict:
        try:
            with open(self._slot_path(i), "r", encoding="utf-8") as fh:
                return json.load(fh).get("meta", {})
        except (OSError, ValueError):
            return {}

    def has_autosave(self) -> bool:
        return bool(self.slot_info(0))

    def save_to(self, g: Game, i: int) -> None:
        meta = {"name": g.s.player.name, "day": g.day, "cash": g.s.player.cash, "shop": config.tier(g.s.business.tier)["short"],
                "when": time.strftime("%b %d %H:%M")}
        payload = {"meta": meta, "game": g.to_json()}
        tmp = self._slot_path(i) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.replace(tmp, self._slot_path(i))

    def autosave(self, g: Game) -> None:
        if g.s.flags.get("sandbox"):
            return   # sandbox games never overwrite a real story
        try:
            self.save_to(g, 0)
        except OSError:
            pass

    def autosave_quiet(self, g: Game) -> None:
        """Save now if this is a moment that can be saved (after rearranging furniture, say)."""
        if g.can_save():
            self.autosave(g)

    # ------------------------------------------------------------ sandbox
    def open_sandbox(self) -> None:
        from .debug_panel import DebugModal
        host = self.game_screen.modal
        host.open(DebugModal(self.game_screen, live=False, on_start=self.start_sandbox), (0.7, 0.9))
        host.show()
        host.raise_()

    def start_sandbox(self, opts: dict) -> None:
        from ..core import debug
        self.game_screen.modal.close_modal(silent=True)
        g = debug.new_game(opts, name="Tester")
        self._enter_game(g, fresh=False)

    def load_from(self, i: int) -> Optional[Game]:
        try:
            with open(self._slot_path(i), "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return Game.from_json(data["game"])
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, "Infinite Pot", f"That save couldn't be read: {e}")
            return None

    def open_save(self, g: Optional[Game]) -> None:
        if not g:
            return
        if not g.can_save():
            self.game_screen.toast("You can save in the morning, or between moments in the evening.", "bad")
            return
        slots = [self.slot_info(i) for i in range(4)]

        def pick(i: int) -> None:
            self.save_to(g, i)
            self.game_screen.close_modal()
            self.game_screen.toast(f"Saved to slot {i}.", "good", "save")
        self.game_screen.modal.open(SaveModal(self.game_screen, "save", slots, pick), (0.48, 0.6))

    def open_load(self) -> None:
        slots = [self.slot_info(i) for i in range(4)]

        def pick(i: int) -> None:
            g = self.load_from(i)
            self.game_screen.modal.close_modal(silent=True)
            if g:
                self._enter_game(g, fresh=False)
        host = self.game_screen.modal
        host.open(SaveModal(self.game_screen, "load", slots, pick), (0.48, 0.6))
        host.raise_()

    def continue_game(self) -> None:
        g = self.load_from(0)
        if g:
            self._enter_game(g, fresh=False)

    # ------------------------------------------------------------ qt events
    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        UI.set_height(self.canvas.height() or self.height())
        self.title_screen.setGeometry(self.canvas.rect())
        self.ending_screen.setGeometry(self.canvas.rect())
        if self.game_screen.visible:
            self.game_screen.layout()
            if self.game_screen.game:
                self.game_screen.refresh()
        self.game_screen.modal.relayout()

    def keyPressEvent(self, ev: QKeyEvent) -> None:
        if self.mode == "game" and self.game_screen.key(ev):
            return
        if self.mode == "ending":
            self.ending_screen.keyPressEvent(ev)
            return
        if ev.key() == Qt.Key_F11:
            self.settings["fullscreen"] = not self.settings.get("fullscreen")
            self.apply_settings(self.settings)
            return
        if self.mode == "title" and ev.key() == Qt.Key_Escape and self.game_screen.modal.modal:
            self.game_screen.modal.close_modal(silent=True)
            return
        super().keyPressEvent(ev)
