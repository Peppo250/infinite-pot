"""Infinite Pot — build a business to build a life.

    python main.py            # play
    python main.py --soft     # render offscreen and blit (drivers that cannot host a GL widget)
    python main.py --sim      # run the balance bots instead
"""
import os
import sys


def _gl_available() -> bool:
    from PySide6.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat
    ctx = QOpenGLContext()
    ctx.setFormat(QSurfaceFormat.defaultFormat())
    if not ctx.create():
        return False
    fmt = ctx.format()
    return (fmt.majorVersion(), fmt.minorVersion()) >= (3, 3)


def _log_to_file() -> None:
    """A packaged (windowed) build has no console: keep errors in a log a player can send you."""
    if not getattr(sys, "frozen", False):
        return
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "InfinitePot")
    os.makedirs(d, exist_ok=True)
    fh = open(os.path.join(d, "log.txt"), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = fh
    import traceback

    def hook(t, v, tb):
        traceback.print_exception(t, v, tb, file=fh)
    sys.excepthook = hook


def _selftest(app, win, out: str) -> None:
    """--selftest DIR: boot, screenshot the title, start a game, screenshot the morning, quit."""
    from PySide6.QtCore import QTimer
    os.makedirs(out, exist_ok=True)

    def title():
        win.grab().save(os.path.join(out, "1_title.png"))
        win.start_new("Tester", 0, "they")
        gs = win.game_screen
        gs.game.scene_queue.clear()
        if gs.dialogue.active:
            gs.dialogue.hide()
        QTimer.singleShot(4000, morning)

    def morning():
        win.game_screen.daycard.stop()
        win.grab().save(os.path.join(out, "2_morning.png"))
        win.game_screen.open_map()
        QTimer.singleShot(2500, mapshot)

    def mapshot():
        win.game_screen.toasts.items = []
        win.grab().save(os.path.join(out, "3_map.png"))
        print("selftest ok", "gl" if win.canvas.__class__.__name__ == "VoxelCanvas" else "soft", flush=True)
        app.quit()
    QTimer.singleShot(5000, title)


def main() -> int:
    _log_to_file()
    if "--sim" in sys.argv:
        from game.sim import matrix
        matrix()
        return 0
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from game.render.assets import GEN
    from game.render3d.canvas3d import set_default_format

    if not os.path.exists(os.path.join(GEN, "ui", "emotes", "heart.png")):
        print("Generating UI art and audio (first run)...")
        from tools.assetgen.build import main as build
        build(["ui", "audio"])
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    set_default_format()
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName("Infinite Pot")
    use_gl = "--soft" not in sys.argv and _gl_available()
    from game.ui.main_window import MainWindow
    if "--selftest" in sys.argv:
        import tempfile
        import game.ui.main_window as mw
        tmp = tempfile.mkdtemp(prefix="ip_selftest_")
        os.makedirs(os.path.join(tmp, "saves"), exist_ok=True)
        mw.data_dir = lambda: tmp     # never touch real saves
    win = MainWindow(use_gl=use_gl)
    win.show()
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        _selftest(app, win, sys.argv[i + 1] if i + 1 < len(sys.argv) else "selftest")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
