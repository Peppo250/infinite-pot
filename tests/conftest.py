import os
import sys

# Headless Qt for render/UI tests; must be set before PySide6 is imported.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from game.core.game import Game  # noqa: E402


@pytest.fixture
def game() -> Game:
    g = Game(seed=1234, name="Tester")
    g.scene_queue.clear()
    return g


def drain(g: Game, picker=None) -> list[str]:
    """Play every queued scene to completion, choosing the first enabled option."""
    log: list[str] = []
    guard = 0
    while g.scene_queue and guard < 50:
        guard += 1
        sp = g.pop_scene()
        log += sp.auto_play(picker)
    return log


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from game import audio
    audio.AUDIO.muted = True
    yield app
