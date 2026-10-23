"""Drive the real UI through a scripted session and save screenshots.

    python tools/uishot.py outdir [script]
Scripts: tour (default), ending
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from game.render3d.canvas3d import set_default_format  # noqa: E402


def main() -> None:
    out = sys.argv[1]
    script = sys.argv[2] if len(sys.argv) > 2 else "tour"
    os.makedirs(out, exist_ok=True)
    set_default_format()
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    from game import audio
    audio.AUDIO.muted = True
    import tempfile
    import game.ui.main_window as mw
    # A throwaway profile: screenshots must never touch the player's saves or settings.
    tmp = tempfile.mkdtemp(prefix="ip_uishot_")
    os.makedirs(os.path.join(tmp, "saves"), exist_ok=True)
    mw.data_dir = lambda: tmp
    MainWindow = mw.MainWindow
    win = MainWindow(use_gl=True)
    win.resize(1600, 900)
    win.show()
    gs = win.game_screen
    steps = []
    shots = {"n": 0}

    def shot(name):
        def f():
            img = win.grab()
            p = os.path.join(out, f"{shots['n']:02d}_{name}.png")
            img.save(p)
            shots["n"] += 1
            print("fps", round(win.canvas.fps, 1), flush=True)
            print("shot", p, flush=True)
        return f

    def wait(ms):
        return ("wait", ms)

    def finish_dialogue(choice=0):
        def f():
            guard = 0
            while gs.dialogue.active and guard < 300:
                guard += 1
                b = gs.dialogue.beat
                if b and b.kind == "choice":
                    en = [c for c in b.choices if c.enabled]
                    gs.dialogue.choose(en[min(choice, len(en) - 1)].index)
                else:
                    gs.dialogue.shown_chars = 99999
                    gs.dialogue.click()
        return f

    def advance_some(n):
        def f():
            for _ in range(n):
                if gs.dialogue.active and gs.dialogue.beat and gs.dialogue.beat.kind != "choice":
                    gs.dialogue.shown_chars = 99999
                    gs.dialogue.click()
        return f

    def drain_scenes():
        def f():
            guard = 0
            while guard < 20:
                guard += 1
                finish_dialogue(0)()
                if gs.modal.modal is not None:
                    gs.modal.close_modal()
                if gs.game.scene_queue:
                    gs.play_scenes()
                else:
                    break
            finish_dialogue(0)()
        return f

    def skip_all():
        def f():
            guard = 0
            while gs.game.phase == "service" and guard < 40:
                guard += 1
                gs.skip_service()
                drain_scenes()()
        return f

    if script == "tour":
        steps = [
            wait(2500), shot("title"),
            lambda: win.title_screen.show_new(), wait(600), shot("newgame"),
            lambda: win.start_new("Rin", 1, "they"), wait(2500), advance_some(4), wait(1200), shot("prologue"),
            advance_some(3), wait(800), shot("prologue_choice"),
            drain_scenes(), wait(1500), shot("morning"),
            lambda: gs.start_day("work"), wait(9000), shot("service"),
            lambda: gs.set_speed(3), wait(6000), drain_scenes(), shot("service_busy"),
            skip_all(), drain_scenes(), wait(2500), shot("evening_shop"),
            lambda: gs.open_map(), wait(1800), shot("map"),
            lambda: gs.travel("market"), wait(2000), shot("market_arrive"),
            drain_scenes(), wait(1500), shot("market"),
            lambda: gs.open_person("clara") if "clara" in gs.game.people_here() else None, wait(900), shot("person"),
            lambda: gs.person_action("clara", "talk") if "clara" in gs.game.people_here() else None, wait(1600), advance_some(1),
            wait(1200), shot("talk"),
            drain_scenes(), lambda: gs.open_modal("business"), wait(900), shot("business"),
            lambda: gs.close_modal(), lambda: gs.open_modal("journal"), wait(900), shot("journal"),
            lambda: gs.close_modal(), lambda: gs.travel("tavern"), wait(1500), drain_scenes(), wait(1500), shot("tavern"),
            lambda: gs.go_home_and_sleep(), wait(1500), shot("night_ledger"),
            lambda: gs.after_night(), wait(2500), drain_scenes(), wait(1200), shot("day2"),
        ]
    if script == "map":
        def clear_toasts():
            gs.toasts.items = []
        steps = [wait(1500), lambda: win.start_new("Rin", 1, "they"), wait(1500), drain_scenes(),
                 lambda: gs.start_day("off"), wait(800), drain_scenes(), clear_toasts, lambda: gs.open_map(),
                 wait(2500), clear_toasts, wait(300), shot("map_marker"),
                 lambda: gs.close_map(), lambda: gs.travel("tavern") if gs.game.can_travel("tavern")[0] else None, wait(1500),
                 drain_scenes(), clear_toasts, wait(1500), shot("tavern_labels")]
    if script == "title":
        steps = [wait(3000), shot("title_a"), wait(20000), shot("title_b")]
    if script == "late":
        from game.sim import STRATEGIES, Bot
        from game.core import people
        bot = Bot(STRATEGIES["balanced"], 1)
        while bot.g.day < 62 and bot.g.phase != "ended":
            bot.st.retire = False
            bot.day()
        g = bot.g
        g.scene_queue.clear()

        def enter():
            win._enter_game(g, fresh=False)

        def evening_home():
            if g.phase == "service":
                while g.phase == "service":
                    gs.skip_service()
                    drain_scenes()()
            if g.location != "home" and g.can_travel("home")[0]:
                gs.travel("home")
            drain_scenes()()
            g.s.world.minute = 21 * 60
            gs.refresh()

        def ending():
            g.s.ending = "tycoon"
            g.s.world.phase = "ended"
            win.show_ending(g)

        def advance_ending(n):
            def f():
                for _ in range(n):
                    win.ending_screen.advance()
            return f
        steps = [enter, wait(2500), drain_scenes(), wait(800), shot("late_morning"),
                 lambda: gs.start_day("work"), wait(6000), shot("late_service"),
                 lambda: gs.set_speed(3), wait(5000), drain_scenes(), shot("late_service2"),
                 evening_home, wait(2500), shot("late_home_night"),
                 lambda: gs.open_modal("journal"), wait(800), shot("late_journal"),
                 lambda: gs.close_modal(), lambda: gs.open_modal("home"), wait(800), shot("late_home_modal"),
                 lambda: gs.close_modal(), ending, wait(2500), advance_ending(1), wait(2000), shot("ending1"),
                 advance_ending(12), wait(2000), shot("ending2"), advance_ending(40), wait(1500), shot("ending_stats")]
    queue = list(steps)

    def run_next():
        while queue:
            st = queue.pop(0)
            if isinstance(st, tuple) and st[0] == "wait":
                QTimer.singleShot(st[1], run_next)
                return
            try:
                st()
            except Exception as e:  # keep going, report
                import traceback
                traceback.print_exc()
        QTimer.singleShot(300, app.quit)

    QTimer.singleShot(500, run_next)
    app.exec()


if __name__ == "__main__":
    main()
