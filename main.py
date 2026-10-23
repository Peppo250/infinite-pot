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


def main() -> int:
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
    win = MainWindow(use_gl=use_gl)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
