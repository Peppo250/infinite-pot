"""The dialogue box: portraits, typewriter text, tone-coded choices, and
the visible consequences of what you say."""
from __future__ import annotations

import math
import time
from typing import Callable, Optional

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QTextLayout, QTextOption
from PySide6.QtWidgets import QWidget

from .. import audio
from ..content import characters as chars
from ..core.scenes import Beat, ScenePlayer
from . import theme
from .skin import SKIN, portrait
from .widgets import UI, body_font, title_font

TONE_LABEL = {"warm": "Warm", "witty": "Witty", "honest": "Honest", "ambitious": "Ambitious", "flirty": "Flirty",
              "reserved": "Reserved"}


class DialogueBox(QWidget):
    finished = Signal()
    effects = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.player: Optional[ScenePlayer] = None
        self.beat: Optional[Beat] = None
        self.shown_chars = 0.0
        self.cps = 55.0
        self.hover_choice = -1
        self.choice_rects: list[tuple[QRect, int, bool]] = []
        self.chips: list[tuple[str, bool, float]] = []
        self.on_done: Optional[Callable[[], None]] = None
        self.player_look = 0
        self.title = ""
        self.title_t = 0.0
        self.t = 0.0
        self.alpha = 0.0
        self.idle_text = ""
        self.idle_icon = "pot"
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        self._last = time.perf_counter()
        self.hide()

    # ------------------------------------------------------------ control
    def start(self, player: ScenePlayer, on_done: Callable[[], None], player_look: int = 0) -> None:
        self.player = player
        self.on_done = on_done
        self.player_look = player_look
        sc = player.scene
        self.title = sc.get("title", "") if sc.get("kind") in ("heart", "story", "event", "date") else ""
        self.title_t = 0.0
        self.alpha = 0.0
        self.chips = []
        self.show()
        self.raise_()
        self.setFocus()
        self.advance()

    def advance(self) -> None:
        if not self.player:
            return
        beat = self.player.next()
        if beat is None:
            self._end()
            return
        self.beat = beat
        self.shown_chars = 0.0 if beat.kind != "choice" else 9999
        self.hover_choice = -1
        if beat.kind == "say":
            c = chars.CHARACTERS.get(beat.speaker)
            if c:
                audio.AUDIO.voice(c.voice)
            elif beat.speaker == "note":
                audio.sfx("page", 0.6)
        self.update()

    def choose(self, idx: int) -> None:
        if not self.player or not self.beat or self.beat.kind != "choice":
            return
        views = [c for c in self.beat.choices if c.index == idx]
        if not views or not views[0].enabled:
            return
        summary = self.player.choose(idx)
        audio.sfx("select")
        if summary:
            self.chips = [(s, not s.startswith("−"), 0.0) for s in summary]
            self.effects.emit(summary)
            if any("Spark" in s or "Comfort" in s for s in summary if not s.startswith("−")):
                audio.sfx("heart", 0.4)
        self.advance()

    def _end(self) -> None:
        self.player = None
        self.beat = None
        self.update()
        cb, self.on_done = self.on_done, None
        self.finished.emit()
        if cb:
            cb()

    @property
    def active(self) -> bool:
        return self.player is not None

    def _full_text(self) -> str:
        return self.beat.text if self.beat else ""

    def click(self) -> None:
        if not self.beat:
            return
        if self.beat.kind == "choice":
            if self.hover_choice >= 0:
                self.choose(self.hover_choice)
            return
        if self.shown_chars < len(self._full_text()):
            self.shown_chars = len(self._full_text())
        else:
            self.advance()

    # ------------------------------------------------------------ events
    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        if not self.isVisible():
            return
        self.t += dt
        self.alpha = min(1.0, self.alpha + dt * 5)
        self.title_t += dt
        if self.beat and self.beat.kind != "choice":
            n = len(self._full_text())
            if self.shown_chars < n:
                before = int(self.shown_chars)
                self.shown_chars += dt * self.cps
                if int(self.shown_chars) // 9 != before // 9 and self.beat.kind == "say" and self.beat.speaker in chars.CHARACTERS:
                    pass
        self.chips = [(t, g, a + dt) for t, g, a in self.chips if a < 3.2]
        self.update()

    def mousePressEvent(self, ev) -> None:
        if not self.beat:
            return
        if self.beat and self.beat.kind == "choice":
            for r, idx, en in self.choice_rects:
                if r.contains(ev.position().toPoint()) and en:
                    self.choose(idx)
                    return
            return
        self.click()

    def mouseMoveEvent(self, ev) -> None:
        old = self.hover_choice
        self.hover_choice = -1
        for r, idx, en in self.choice_rects:
            if r.contains(ev.position().toPoint()) and en:
                self.hover_choice = idx
        if old != self.hover_choice and self.hover_choice >= 0:
            audio.sfx("hover")
        self.setCursor(Qt.PointingHandCursor if self.hover_choice >= 0 or (self.beat and self.beat.kind != "choice") else Qt.ArrowCursor)

    def keyPressEvent(self, ev) -> None:
        k = ev.key()
        if self.beat and self.beat.kind == "choice":
            enabled = [c for c in self.beat.choices]
            if Qt.Key_1 <= k <= Qt.Key_9:
                i = k - Qt.Key_1
                if i < len(enabled) and enabled[i].enabled:
                    self.choose(enabled[i].index)
            return
        if k in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_E):
            self.click()

    # ------------------------------------------------------------ paint
    def paint_idle(self, p: QPainter) -> None:
        W, H = self.width(), self.height()
        box = QRect(0, UI.px(36), W, H - UI.px(36))
        SKIN.nine(p, box, "panel_dark", 7)
        inner = box.adjusted(7 * SKIN.scale + UI.px(14), 7 * SKIN.scale + UI.px(10), -(7 * SKIN.scale + UI.px(14)), -(7 * SKIN.scale + UI.px(10)))
        isz = SKIN.icon_size() * 2
        SKIN.draw_icon(p, self.idle_icon, inner.left(), inner.top() + UI.px(4), isz)
        f = body_font(26)
        f.setItalic(True)
        p.setFont(f)
        p.setPen(QColor(222, 204, 182))
        p.drawText(inner.adjusted(isz + UI.px(16), 0, 0, 0), Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop, self.idle_text)

    def paintEvent(self, ev) -> None:
        if not self.beat:
            if self.idle_text:
                p = QPainter(self)
                self.paint_idle(p)
                p.end()
            return
        p = QPainter(self)
        p.setOpacity(self.alpha)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        W, H = self.width(), self.height()
        b = self.beat
        is_choice = b.kind == "choice"
        speaker = b.speaker if b.kind == "say" else ""
        c = chars.CHARACTERS.get(speaker)
        portrait_key = speaker if c else (f"player_{self.player_look}" if speaker == "you" else "")
        expr = b.expr if b.kind == "say" else "neutral"
        if is_choice and self.player and self.player.focus:
            portrait_key, expr = self.player.focus, "thoughtful"
        # Panel.
        box = QRect(0, UI.px(36), W, H - UI.px(36))
        SKIN.nine(p, box, "panel_dark", 7)
        inner = box.adjusted(7 * SKIN.scale + UI.px(10), 7 * SKIN.scale + UI.px(8), -(7 * SKIN.scale + UI.px(10)), -(7 * SKIN.scale + UI.px(8)))
        x = inner.left()
        # Portrait: head and shoulders standing on the bottom edge of the frame, rising a little above the box.
        if portrait_key:
            img = portrait(portrait_key, expr)
            if not img.isNull():
                sz = min(inner.height() + UI.px(34), int(W * 0.2))
                bob = math.sin(self.t * 2.2) * UI.px(1.5)
                px_ = inner.left()
                py_ = inner.bottom() + 1 - sz + int(bob)
                glow = QColor(chars.CHARACTERS[portrait_key].accent) if portrait_key in chars.CHARACTERS else QColor(255, 200, 140)
                glow.setAlpha(45)
                p.save()
                p.setClipRect(QRect(px_ - UI.px(4), 0, sz + UI.px(8), inner.bottom() + 1))
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QRectF(px_ + sz * 0.1, py_ + sz * 0.08, sz * 0.8, sz * 0.8))
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.drawImage(QRect(px_, py_, sz, sz), img)
                p.restore()
                x = px_ + sz + UI.px(16)
        # Name plate.
        name = ""
        if c:
            name = c.name
        elif speaker == "you":
            name = "You"
        elif speaker == "note":
            name = "A note"
        if name:
            nf = title_font(14)
            p.setFont(nf)
            fm = QFontMetrics(nf)
            ns = max(1, SKIN.scale - 1)
            pad = 7 * ns + UI.px(14)
            nw = fm.horizontalAdvance(name) + 2 * pad
            nh = max(UI.px(36), fm.height() + 2 * 7 * ns)
            plate = QRect(x, max(0, UI.px(36) - nh + 7 * ns), nw, nh)
            SKIN.nine(p, plate, "panel_dark", 7, scale=ns)
            col = QColor(c.accent) if c else theme.GOLD
            p.setPen(QColor(10, 6, 10, 180))
            p.drawText(plate.translated(1, 1), Qt.AlignCenter, name)
            p.setPen(col)
            p.drawText(plate, Qt.AlignCenter, name)
        if self.title and self.title_t < 4.0 and not name:
            tf = body_font(24)
            p.setFont(tf)
            a = max(0.0, min(1.0, 4.0 - self.title_t))
            p.setPen(QColor(255, 210, 140, int(220 * a)))
            p.drawText(QRect(x, 0, W - x, UI.px(36)), Qt.AlignLeft | Qt.AlignVCenter, f"♥ {self.title}" if self.player and self.player.scene.get("kind") == "heart" else self.title)
        text_rect = QRect(x, inner.top(), inner.right() - x, inner.height())
        self.choice_rects = []
        if is_choice:
            y = text_rect.top()
            if b.prompt:
                pf = body_font(24)
                p.setFont(pf)
                p.setPen(theme.MUTED)
                h = QFontMetrics(pf).boundingRect(text_rect, Qt.TextWordWrap, b.prompt).height()
                p.drawText(QRect(text_rect.left(), y, text_rect.width(), h), Qt.TextWordWrap, b.prompt)
                y += h + UI.px(6)
            n = len(b.choices)
            avail = text_rect.bottom() - y
            ch = max(UI.px(34), min(UI.px(52), (avail - UI.px(6) * (n - 1)) // max(1, n)))
            cf = body_font(25 if ch > UI.px(40) else 22)
            for i, cv in enumerate(b.choices):
                r = QRect(text_rect.left(), y, text_rect.width(), ch)
                hov = cv.index == self.hover_choice
                state = "disabled" if not cv.enabled else "hover" if hov else "normal"
                SKIN.nine(p, r, f"button_{state}", 3, scale=max(1, SKIN.scale - 1))
                tcol = theme.TONE_COLORS.get(cv.tone, theme.CREAM)
                gx = r.left() + UI.px(10)
                if cv.tone:
                    # A small tone-coloured pip, drawn (not a font glyph: the pixel font lacks most symbols
                    # and the fallback fonts drew some as colour emoji and others as nothing).
                    pc = QColor(tcol if cv.enabled else theme.DIM)
                    cxp, cyp, rr = gx + UI.px(13), r.center().y(), UI.px(6)
                    p.setPen(QPen(QColor(10, 6, 10, 200), 1))
                    p.setBrush(pc)
                    p.drawPolygon([QPointF(cxp, cyp - rr), QPointF(cxp + rr, cyp), QPointF(cxp, cyp + rr), QPointF(cxp - rr, cyp)])
                gx += UI.px(34)
                p.setFont(cf)
                p.setPen(theme.CREAM if cv.enabled else theme.DIM)
                label = f"{i + 1}.  {cv.text}"
                fm = QFontMetrics(cf)
                tw = r.width() - (gx - r.left()) - UI.px(130)
                p.drawText(QRect(gx, r.top(), tw, r.height()), Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(label, Qt.ElideRight, tw))
                tag = TONE_LABEL.get(cv.tone, "") if cv.enabled else cv.reason
                if tag:
                    sf = body_font(19)
                    p.setFont(sf)
                    p.setPen(tcol if cv.enabled else theme.BAD)
                    p.drawText(QRect(r.right() - UI.px(240), r.top(), UI.px(230), r.height()), Qt.AlignRight | Qt.AlignVCenter, tag)
                self.choice_rects.append((r, cv.index, cv.enabled))
                y += ch + UI.px(6)
        else:
            full = self._full_text()
            shown = full[:int(self.shown_chars)]
            f = body_font(27 if b.kind == "say" else 26)
            if b.kind == "narrate":
                f.setItalic(True)
            p.setFont(f)
            col = theme.CREAM if b.kind == "say" else QColor(232, 216, 196)
            if speaker == "note":
                col = QColor(240, 226, 196)
            p.setPen(QColor(10, 6, 10, 160))
            p.drawText(text_rect.translated(1, 2), Qt.TextWordWrap, shown)
            p.setPen(col)
            p.drawText(text_rect, Qt.TextWordWrap, shown)
            if self.shown_chars >= len(full):
                a = 0.5 + 0.5 * math.sin(self.t * 5)
                p.setPen(QColor(255, 210, 120, int(255 * a)))
                p.setFont(body_font(24))
                p.drawText(QRect(inner.right() - UI.px(40), inner.bottom() - UI.px(26), UI.px(40), UI.px(26)), Qt.AlignRight, "▼")
        # Consequence chips float above the box.
        cx = x
        cf = body_font(21)
        p.setFont(cf)
        fm = QFontMetrics(cf)
        for text, good, age in self.chips:
            a = min(1.0, age * 4) * min(1.0, (3.2 - age) * 2)
            w = fm.horizontalAdvance(text) + UI.px(16)
            r = QRect(cx, UI.px(2) - int(age * UI.px(4)), w, UI.px(28))
            if r.right() > W:
                break
            p.setOpacity(self.alpha * a)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 12, 18, 220))
            p.drawRoundedRect(r, 4, 4)
            col = theme.GOOD if good else theme.BAD
            if "Spark" in text or "Comfort" in text or "Trust" in text or "Respect" in text or "Bond" in text:
                col = theme.LOVE if good else theme.BAD
            p.setPen(col)
            p.drawText(r, Qt.AlignCenter, text)
            cx += w + UI.px(6)
        p.end()
