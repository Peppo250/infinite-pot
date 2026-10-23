"""Modal panels: everything you manage between the moments you live."""
from __future__ import annotations

import json
import os
import time
from typing import TYPE_CHECKING, Callable, Optional

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from .. import audio
from ..core import business as biz
from ..core import clock, config, people
from ..core.game import LOCATIONS
from ..content import characters as chars
from ..content import endings
from . import theme
from .skin import SKIN
from .widgets import (UI, HourSlider, IconButton, IconText, Panel, PixelButton, PortraitView, ScrollColumn, Tabs, body_font,
                      hrow, label, title_font)

if TYPE_CHECKING:
    from .game_screen import GameScreen


class ModalHost(QWidget):
    """Dims the world and holds one modal in the middle."""
    closed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.modal: Optional[QWidget] = None
        self.dim = 0.0
        self.closable = True
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.hide()

    def open(self, w: QWidget, size: tuple[float, float] = (0.72, 0.8), closable: bool = True) -> None:
        self.close_modal(silent=True)
        self.modal = w
        self.closable = closable
        w.setParent(self)
        self.size_frac = size
        self.relayout()
        w.show()
        self.show()
        self.raise_()
        self.dim = 0.0
        self.timer.start(16)
        audio.sfx("page", 0.5)

    def relayout(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        if self.modal:
            fw, fh = self.size_frac
            W, H = self.width(), self.height()
            w, h = int(W * fw), int(H * fh)
            self.modal.setGeometry((W - w) // 2, (H - h) // 2 + UI.px(20), w, h)

    def close_modal(self, silent: bool = False) -> None:
        if self.modal:
            self.modal.hide()
            self.modal.deleteLater()
            self.modal = None
        self.hide()
        if not silent:
            self.closed.emit()

    def _tick(self) -> None:
        self.dim = min(1.0, self.dim + 0.08)
        self.update()
        if self.dim >= 1.0:
            self.timer.stop()

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(8, 4, 10, int(150 * self.dim)))
        p.end()

    def mousePressEvent(self, ev) -> None:
        if self.closable and self.modal and not self.modal.geometry().contains(ev.position().toPoint()):
            self.close_modal()

    def keyPressEvent(self, ev) -> None:
        if ev.key() == Qt.Key_Escape and self.closable:
            self.close_modal()


def _title_row(panel: Panel, title: str, on_close: Optional[Callable] = None) -> None:
    row = QWidget()
    row.setAttribute(Qt.WA_TranslucentBackground)
    lay = QHBoxLayout(row)
    lay.setContentsMargins(0, 0, 0, 0)
    t = label(title, 14, theme.GOLD if panel.kind == "dark" else theme.INK, kind="title")
    lay.addWidget(t, 1)
    if on_close:
        x = IconButton("close", "Close (Esc)")
        x.setFixedSize(UI.px(40), UI.px(40))
        x.clicked.connect(on_close)
        lay.addWidget(x)
    panel.lay.addWidget(row)


def _msg(ctrl: "GameScreen", fn: Callable[[], list[str]]) -> Callable[[], None]:
    """Run a game action; show its result or its refusal."""
    def go():
        try:
            out = fn()
            if out:
                ctrl.toast("  ·  ".join(out), "good")
            audio.sfx("good")
        except ValueError as e:
            ctrl.toast(str(e), "bad")
            audio.sfx("thud", 0.5)
        ctrl.after_change()
    return go


class Sparkline(QWidget):
    def __init__(self, series: list[tuple[str, list[float], QColor]], parent=None, zero_line: bool = True) -> None:
        super().__init__(parent)
        self.series = series
        self.zero_line = zero_line
        self.setMinimumHeight(UI.px(130))
        self.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = self.rect().adjusted(UI.px(6), UI.px(24), -UI.px(6), -UI.px(6))
        p.fillRect(r, QColor(20, 14, 18, 160))
        x = UI.px(8)
        p.setFont(body_font(19))
        for name, vals, col in self.series:
            p.setPen(col)
            p.drawText(QRect(x, 0, UI.px(220), UI.px(22)), Qt.AlignLeft | Qt.AlignVCenter, name)
            x += UI.px(200)
            if len(vals) < 2:
                continue
            lo, hi = min(vals + [0.0] if self.zero_line else vals), max(vals)
            if hi - lo < 1e-6:
                hi = lo + 1
            path = QPainterPath()
            for i, v in enumerate(vals):
                px_ = r.left() + i / (len(vals) - 1) * r.width()
                py_ = r.bottom() - (v - lo) / (hi - lo) * r.height()
                if i == 0:
                    path.moveTo(px_, py_)
                else:
                    path.lineTo(px_, py_)
            p.setPen(QPen(col, UI.px(2.5)))
            p.drawPath(path)
            if self.zero_line and lo < 0 < hi:
                zy = r.bottom() - (0 - lo) / (hi - lo) * r.height()
                p.setPen(QPen(QColor(200, 180, 160, 80), 1, Qt.DashLine))
                p.drawLine(r.left(), int(zy), r.right(), int(zy))
        p.end()


# ====================================================================== business
class BusinessModal(Panel):
    def __init__(self, ctrl: "GameScreen", tab: int = 0) -> None:
        super().__init__(kind="dark")
        self.ctrl = ctrl
        g = ctrl.game
        _title_row(self, "THE BUSINESS", ctrl.close_modal)
        names = ["Overview", "Fittings", "Staff", "Bank"]
        icons = ["shop", "hammer", "hands", "bank"]
        if g.s.rival.active:
            names.append("Sebastian")
            icons.append("warning")
        self.tabs = Tabs(names, icons)
        self.lay.addWidget(self.tabs)
        self.body = ScrollColumn()
        self.lay.addWidget(self.body, 1)
        self.tabs.changed.connect(self.show_tab)
        self.tabs.select(min(tab, len(names) - 1))
        self.show_tab(self.tabs.index)

    def show_tab(self, i: int) -> None:
        self.body.clear()
        [self.overview, self.fittings, self.staff, self.bank, self.rival][i]()
        self.body.stretch()

    def _add(self, w):
        return self.body.add(w)

    def overview(self) -> None:
        g = self.ctrl.game
        s = g.s
        t = config.tier(s.business.tier)
        self._add(label(f"<b>{t['name']}</b> — {t['blurb']}", 24, theme.CREAM))
        seats = biz.seats(s)
        stats = (f"Standing <b>{s.business.reputation:.0f}</b> · Price <b>${s.business.price:.2f}</b> (fair ${biz.fair_price(s):.2f})"
                 f" · Seats <b>{seats}</b> · Decor <b>{s.business.decor:.0f}%</b><br>"
                 f"Pot warmth <b>{biz.pot_warmth(s):.2f}×</b> — fed by your Hearth ({s.player.hearth:.0f}) · "
                 f"Regulars <b>{s.business.regulars:.0f}</b> · Bowls served <b>{s.business.meals_total:,}</b>")
        self._add(label(stats, 22, theme.MUTED))
        over = biz.overhead_lines(s)
        tot = sum(l.amount for l in over)
        lines = " · ".join(f"{l.category} ${l.amount:.0f}" for l in over)
        self._add(label(f"Every night costs <b style='color:#ff9a7a'>${tot:,.2f}</b>: {lines}", 22, theme.CREAM))
        hist = s.stats.net_history[-21:]
        if len(hist) >= 2:
            self._add(Sparkline([("Daily profit (3 weeks)", hist, QColor(150, 230, 140))]))
        cost = g.next_tier_cost()
        if cost is not None:
            nt = config.tier(s.business.tier + 1)
            ok, why = g.can_upgrade_tier()
            self._add(label(f"<b>Next: {nt['name']}</b> — {nt['blurb']}<br>"
                            f"Seats {nt['seats']} · price ${nt['price_min']:.0f}–{nt['price_max']:.0f} · staff up to {nt['max_staff']} · "
                            f"rent <b>${nt['rent'] + nt['utilities']:.0f}/night</b>", 22, theme.CREAM))
            b = PixelButton(f"Move up — ${cost:,.0f}", "star", "A bigger place, a bigger life, bigger bills.", accent=ok)
            b.setEnabled(ok)
            b.reason = why
            b.clicked.connect(_msg(self.ctrl, g.upgrade_tier))
            self._add(b)
        else:
            self._add(label("This is as big as it gets. The question now is what it's for.", 22, theme.GOLD))

    def fittings(self) -> None:
        g = self.ctrl.game
        s = g.s
        self._add(label("Fittings stay with you as you grow. Each one changes something you can feel, and the ones that "
                        "stand on the floor can be moved wherever you like (press E at the business).", 21, theme.MUTED))
        dec = PixelButton("Decor & arranging", "brush", "Plants, lanterns, benches: small pieces you place yourself")
        dec.clicked.connect(lambda: self.ctrl.open_modal("decor", tab=0))
        self._add(dec)
        for u in g.available_upgrades():
            eff = []
            if u.get("appeal"):
                eff.append(f"+{u['appeal'] * 100:.0f}% appeal")
            if u.get("evening_appeal"):
                eff.append(f"+{u['evening_appeal'] * 100:.0f}% after dusk")
            if u.get("seats"):
                eff.append(f"+{u['seats']} seats")
            if u.get("addon"):
                eff.append(f"+${u['addon']:.2f}/bowl")
            if u.get("chores"):
                eff.append(f"{u['chores']:+.2f}h closing")
            if u.get("throughput"):
                eff.append(f"+{u['throughput'] * 100:.0f}% speed")
            if u.get("ambience"):
                eff.append("ambience")
            if u.get("rainproof"):
                eff.append("weatherproof")
            if u.get("energy"):
                eff.append(f"{u['energy'] * 100:.0f}% fatigue")
            sub = f"{u['desc']}  [{', '.join(eff)} · upkeep ${u['upkeep']:.1f}/night]"
            if u["owned"]:
                b = PixelButton(f"★ {u['name']}", "check", sub)
                b.setEnabled(False)
                b.reason = "Installed"
            else:
                b = PixelButton(f"{u['name']} — ${u['cost']:,.0f}", "hammer", sub)
                ok = not u["locked"] and u["affordable"]
                b.setEnabled(ok)
                b.reason = f"Needs {config.tier(u['tier'])['short']}" if u["locked"] else "Not enough cash"
                b.clicked.connect(_msg(self.ctrl, lambda uid=u["id"]: g.buy_upgrade(uid)))
            self._add(b)

    def staff(self) -> None:
        g = self.ctrl.game
        s = g.s
        cap = config.tier(s.business.tier)["max_staff"]
        self._add(label(f"<b>Staff {len(s.business.staff)}/{cap}</b>. Staff add hands, ease your back and shorten closing. "
                        f"A happy boss keeps them: your Hearth lifts their morale.", 22, theme.MUTED))
        if cap == 0:
            self._add(label("A cart has no room for help. A market stall will.", 22, theme.DIM))
        for m in s.business.staff:
            tr = config.section("staff")["traits"][m.trait]["desc"]
            self._add(label(f"<b>{m.name}</b> — {m.trait} <span style='color:#a89888'>({tr})</span><br>"
                            f"Skill {m.skill:.2f} · Reliable {m.reliability:.0%} · Morale {m.morale:.0f} · "
                            f"${m.wage * (1 + m.wage_bonus):.0f}/day · {m.days_employed} days", 22, theme.CREAM))
            r1 = PixelButton("Raise +10%", "coin", "Morale +20")
            r1.clicked.connect(_msg(self.ctrl, lambda uid=m.uid: g.raise_wage(uid)))
            r2 = PixelButton("Let go", "close", "Two days' severance")
            r2.clicked.connect(lambda _=False, uid=m.uid, nm=m.name: self.ctrl.confirm(
                f"Let {nm} go?", "They'll get two days' wages. The others will notice.", _msg(self.ctrl, lambda: g.fire(uid))))
            self._add(hrow(r1, r2))
        if cap:
            self._add(label("THE NOTICE BOARD", 10, theme.GOLD, kind="title"))
            for c in s.business.candidates:
                tr = config.section("staff")["traits"][c.trait]["desc"]
                b = PixelButton(f"Hire {c.name} — ${c.wage:.0f}/day", "hands",
                                f"{c.trait}: {tr} Skill {c.skill:.2f}, reliable {c.reliability:.0%}.")
                full = len(s.business.staff) >= cap
                b.setEnabled(not full and g.phase in ("morning", "free"))
                b.reason = "No room for more staff." if full else "Not during service."
                b.clicked.connect(_msg(self.ctrl, lambda uid=c.uid: g.hire(uid)))
                self._add(b)
            self._add(label("New faces appear on the board every Monday.", 20, theme.DIM))

    def bank(self) -> None:
        g = self.ctrl.game
        s = g.s
        lim = g.loan_limit()
        rate = config.section("loans")["daily_interest"]
        if people.bond(s, "sarah").stage in ("Partner", "Engaged", "Married"):
            rate *= 0.5
        self._add(label(f"<b>Oakhaven Savings & Loan</b>. Mr. Quill lends against your business: up to <b>${lim:,.0f}</b> at "
                        f"{rate * 100:.2f}% a day. While you owe, <b>{config.tier(s.business.tier)['garnish'] * 100:.0f}%</b> "
                        f"of every sale goes straight to him.", 22, theme.CREAM))
        self._add(label(f"Owed: <b style='color:#ff9a7a'>${s.loan.balance:,.2f}</b> · Interest paid so far ${s.loan.interest_paid:,.2f}", 24, theme.CREAM))
        room = max(0.0, lim - s.loan.balance)
        row = []
        for amt in (50, 200, 500, 1500):
            if amt <= room + 0.01:
                b = PixelButton(f"Borrow ${amt:,}", "coin")
                b.clicked.connect(_msg(self.ctrl, lambda a=amt: g.take_loan(a)))
                row.append(b)
        if row:
            self._add(hrow(*row))
        elif lim == 0:
            self._add(label("Mr. Quill doesn't lend to pushcarts.", 22, theme.DIM))
        if s.loan.balance > 0:
            rep = []
            for amt in (50, 200, 1000):
                b = PixelButton(f"Repay ${amt:,}", "check")
                b.setEnabled(s.player.cash >= 1)
                b.clicked.connect(_msg(self.ctrl, lambda a=amt: g.repay_loan(a)))
                rep.append(b)
            allb = PixelButton("Repay all", "check", accent=True)
            allb.clicked.connect(_msg(self.ctrl, lambda: g.repay_loan(s.loan.balance)))
            rep.append(allb)
            self._add(hrow(*rep))

    def rival(self) -> None:
        g = self.ctrl.game
        s = g.s
        rv = s.rival
        self._add(PortraitView("sebastian", "neutral"))
        if rv.resolved:
            self._add(label("The rivalry is over. Bistro Gourmet and your place share the square, and sometimes a bottle of wine.", 22, theme.GOOD))
            return
        cfg = config.section("rival")["moves"]
        if rv.move:
            self._add(label(f"<b>Current campaign: {rv.move}</b> ({rv.move_days_left} days left)<br>{cfg[rv.move]['text']}", 22, theme.CREAM))
        else:
            self._add(label("Sebastian is quiet. He is never quiet for long.", 22, theme.MUTED))
        if rv.renovation_drain > 0:
            self._add(label(f"His gilded facade is drawing {rv.renovation_drain * 100:.0f}% of your trade.", 22, theme.BAD))
            b = PixelButton(f"Renovate your facade — ${cfg['Grand Renovation']['counter_cost']:.0f}", "brush")
            b.clicked.connect(_msg(self.ctrl, g.renovate_facade))
            self._add(b)
        if rv.move == "Advertising Blitz":
            b = PixelButton(f"Counter-posters today — ${cfg['Advertising Blitz']['counter_cost']:.0f}", "board",
                            "Blunts his blitz for today")
            b.setEnabled(not rv.counter_today)
            b.reason = "Already countered today"
            b.clicked.connect(_msg(self.ctrl, g.counter_marketing))
            self._add(b)
        if rv.move == "Harpist":
            self._add(label("A Musicians' Corner of your own would blunt the harpist's effect.", 21, theme.MUTED))
        if rv.cookoff_day > g.day and not rv.cookoff_result:
            self._add(label(f"<b>The Founder's Cook-Off</b> is on day {rv.cookoff_day} ({rv.cookoff_day - g.day} days). "
                            f"The judges will taste more than food: your standing, your staff, and how whole you are.", 22, theme.GOLD))
        elif rv.cookoff_result:
            self._add(label(f"Cook-Off: you {rv.cookoff_result}.", 22, theme.GOOD if rv.cookoff_result == "won" else theme.BAD))
        self._add(label(f"Respect between you: {rv.respect:.0f}", 21, theme.MUTED))


# ====================================================================== home & life
class HomeModal(Panel):
    def __init__(self, ctrl: "GameScreen") -> None:
        super().__init__(kind="dark")
        self.ctrl = ctrl
        g = ctrl.game
        s = g.s
        _title_row(self, "HOME & LIFE", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        hs = config.section("housing")
        cur = hs[s.player.housing]
        body.add(label(f"You live in <b>{cur['name']}</b>: ${cur['nightly']:.0f} a night, and a night's sleep restores "
                       f"{cur['sleep']:.0f} energy.", 23, theme.CREAM))
        if s.player.housing == "cot":
            b = PixelButton(f"Rent the room above the Copper Kettle — ${hs['room']['nightly']:.0f}/night", "key",
                            f"Sleep restores {hs['room']['sleep']:.0f}. Garrick wants to see you can pay.")
            b.setEnabled(s.business.tier >= hs["room"]["min_tier"])
            b.reason = "Needs a food cart first"
            b.clicked.connect(_msg(ctrl, g.rent_room))
            body.add(b)
        if s.player.housing != "cottage":
            c = hs["cottage"]
            b = PixelButton(f"Buy Willow Cottage — ${c['price']:,.0f}", "home",
                            f"A home of your own: sleep {c['sleep']:.0f}, quiet evenings that feed the Hearth, room for someone.",
                            accent=s.player.cash >= c["price"])
            ok = s.player.cash >= c["price"] and s.business.tier >= c["min_tier"]
            b.setEnabled(ok)
            b.reason = "Needs a market stall first" if s.business.tier < c["min_tier"] else f"Needs ${c['price']:,.0f}"
            b.clicked.connect(lambda: ctrl.confirm("Buy Willow Cottage?", f"${c['price']:,.0f}. A deed in your name. A place to come home to.",
                                                   _msg(ctrl, g.buy_cottage)))
            body.add(b)
        else:
            body.add(label("FURNISHING", 10, theme.GOLD, kind="title"))
            dec = PixelButton("Decor & arranging", "brush", "Small pieces for home, and moving everything around", accent=False)
            dec.clicked.connect(lambda: ctrl.open_modal("decor", tab=1))
            body.add(dec)
            for f in config.furniture_list():
                owned = f["id"] in s.player.furniture
                sub = f"{f['desc']}  [sleep +{f['sleep']}, quiet evenings +{f['home_hearth']}, dates +{f['date'] * 100:.0f}%]"
                b = PixelButton(("★ " if owned else "") + f"{f['name']}" + ("" if owned else f" — ${f['cost']:,.0f}"), "home", sub)
                b.setEnabled(not owned and s.player.cash >= f["cost"])
                b.reason = "In your home" if owned else "Not enough cash"
                b.clicked.connect(_msg(ctrl, lambda fid=f["id"]: g.buy_furniture(fid)))
                body.add(b)
        body.add(label("THE BIG QUESTIONS", 10, theme.GOLD, kind="title"))
        ring = config.section("relationships")["ring_cost"]
        if s.player.has_ring:
            body.add(label("The ring is in your pocket. You touch it more often than you'd admit.", 22, theme.LOVE))
        elif people.committed(s):
            b = PixelButton(f"Buy a ring — ${ring:,.0f}", "ring", "For when the words finally come.")
            b.setEnabled(s.player.cash >= ring)
            b.reason = "Not enough cash"
            b.clicked.connect(_msg(ctrl, g.buy_ring))
            body.add(b)
        if s.dating_banned:
            fee = config.section("relationships")["court_pardon_fee"]
            b = PixelButton(f"Pay the court pardon — ${fee:,.0f}", "quill", "Seal the record. Start again from nothing.")
            b.setEnabled(s.player.cash >= fee)
            b.reason = "Not enough cash"
            b.clicked.connect(_msg(ctrl, g.pay_court_pardon))
            body.add(b)
        ok, reqs = g.retirement_check()
        body.add(label("WHEN IS ENOUGH, ENOUGH?", 10, theme.GOLD, kind="title"))
        for text, done in reqs:
            body.add(IconText("check" if done else "lock", text, theme.GOOD if done else theme.DIM, 21))
        b = PixelButton("Hang up your apron", "flame", "Retire, and see what your life became.", accent=ok)
        b.setEnabled(ok)
        b.reason = "Not yet."
        b.clicked.connect(lambda: ctrl.confirm("Retire?", "This ends your story in Oakhaven. Are you sure you have enough?", ctrl.retire))
        body.add(b)
        body.stretch()


# ====================================================================== journal
class JournalModal(Panel):
    def __init__(self, ctrl: "GameScreen", tab: int = 0) -> None:
        super().__init__(kind="paper")
        self.ctrl = ctrl
        _title_row(self, "JOURNAL", ctrl.close_modal)
        self.tabs = Tabs(["People", "Memories", "Ledger", "Lore"], ["people", "heart", "chart", "book"])
        self.lay.addWidget(self.tabs)
        self.body = ScrollColumn()
        self.lay.addWidget(self.body, 1)
        self.tabs.changed.connect(self.show_tab)
        self.tabs.select(tab)
        self.show_tab(tab)

    def _ink(self, text: str, size: float = 22, color: QColor = theme.INK) -> QLabel:
        return self.body.add(label(text, size, color))

    def show_tab(self, i: int) -> None:
        self.body.clear()
        [self.people_tab, self.memories_tab, self.ledger_tab, self.lore_tab][i]()
        self.body.stretch()

    def people_tab(self) -> None:
        g = self.ctrl.game
        s = g.s
        met = [cid for cid, b in s.bonds.items() if b.met and cid in chars.CHARACTERS and cid not in ("quill", "pendleton")]
        if not met:
            self._ink("You haven't met anyone yet. Oakhaven is waiting after closing time.")
        for cid in sorted(met, key=lambda c: -people.level(s, c)):
            c = chars.get(cid)
            b = people.bond(s, cid)
            row = QWidget()
            row.setAttribute(Qt.WA_TranslucentBackground)
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            pv = PortraitView(cid, "neutral", frame=False)
            pv.setFixedSize(UI.px(96), UI.px(96))
            lay.addWidget(pv)
            aff = people.level(s, cid)
            bio_n = min(len(c.bio), 1 + int(aff // 22))
            bio = " ".join(c.bio[:bio_n])
            facets = (f"Trust {b.trust:.0f} · Comfort {b.comfort:.0f} · Spark {b.spark:.0f} · Respect {b.respect:.0f}"
                      if c.romanceable else f"Bond {b.friendship:.0f}")
            where = people.where_is(s, cid)
            wtxt = f" · now at {LOCATIONS[where]['name']}" if where in LOCATIONS else ""
            txt = label(f"<b>{c.full_name}</b> — {c.role}<br><span style='color:#5a4030'>{b.stage}, feeling {b.mood.lower()}"
                        f" · {facets}{wtxt}</span><br>{bio}", 21, theme.INK)
            lay.addWidget(txt, 1)
            self.body.add(row)

    def memories_tab(self) -> None:
        g = self.ctrl.game
        s = g.s
        mems = []
        for cid, b in s.bonds.items():
            for m in b.memories:
                mems.append((m.day, cid, m))
        mems.sort(key=lambda x: -x[0])
        if not mems:
            self._ink("No memories yet. They're made after closing time.")
        icon = {"joy": "♥", "tender": "♥", "warm": "♦", "proud": "★", "amused": "♪", "sad": "•", "hurt": "▲", "angry": "▲"}
        for day, cid, m in mems[:60]:
            col = theme.INK if m.feeling not in ("hurt", "angry", "sad") else QColor(140, 40, 40)
            self._ink(f"<b>Day {day}</b> · {chars.get(cid).name} {icon.get(m.feeling, '•')} <i>“{m.text}”</i>", 21, col)
        if s.journal:
            self.body.add(label("MILESTONES", 10, theme.INK, kind="title"))
            for line in reversed(s.journal[-20:]):
                self._ink(line, 20, QColor(90, 64, 48))

    def ledger_tab(self) -> None:
        g = self.ctrl.game
        s = g.s
        st = s.stats
        self.body.add(Sparkline([("Daily profit", st.net_history[-30:], QColor(60, 130, 60))]))
        self.body.add(Sparkline([("Hearth", st.hearth_history[-30:], QColor(200, 80, 40)),
                                 ("Standing", st.rep_history[-30:], QColor(60, 90, 170))], zero_line=False))
        self._ink(f"Total earned <b>${st.total_income:,.0f}</b> · total spent <b>${st.total_expenses:,.0f}</b> · best day "
                  f"<b>${st.best_day:,.0f}</b> · profitable streak <b>{st.profit_streak}</b> days")
        self._ink(f"Dates {st.dates} · gifts {st.gifts_given} · promises kept {st.promises_kept}, broken {st.promises_broken} · "
                  f"children fed {st.kids_fed} · days off {s.player.days_off} · hours worked {s.player.total_hours_worked:.0f}")
        if s.last_ledger:
            led = s.last_ledger
            inc = "<br>".join(f"+ ${l.amount:,.2f}  {l.category} {l.note}" for l in led.income) or "—"
            exp = "<br>".join(f"− ${l.amount:,.2f}  {l.category} {l.note}" for l in led.expenses) or "—"
            self._ink(f"<b>Yesterday (day {led.day})</b><br>{inc}<br>{exp}<br><b>Net ${led.net:,.2f}</b>", 20)

    def lore_tab(self) -> None:
        g = self.ctrl.game
        s = g.s
        self._ink("<i>“It was born here, in Oakhaven, before I was. Take it home. Feed people. Don't count the bowls.”</i>"
                  "<br>— your grandmother's note")
        from ..content.story import records_scene  # noqa: F401
        texts = {
            "lore_1": "The Founding Roll: a Traveller came over the Dunmere Pass with a hearth of grey stone on her back. It burned, though nothing fed it.",
            "lore_2": "A recipe in a tax ledger: barley, thyme, onion. 'The Hearth does the rest. Ask who's hungry first.'",
            "lore_3": "Year forty: the Council resolved to tally the Hearth's warmth and charge each household by the bowl. 'Shame on us.'",
            "lore_4": "Year forty-one: 'The Hearth is cold.' Thirty pages cut away.",
            "lore_5": "The families who took shards of the cracked Hearth home. One of them was yours.",
            "sarah_pages": "The missing pages: the Hearth burned on what was brought to the table. 'Enough is a place you can live.'",
        }
        found = [k for k in texts if k in s.flags]
        if not found:
            self._ink("The Hall of Records keeps the town's oldest pages. Somebody there has been looking for something for six years.", 21,
                      QColor(90, 64, 48))
        for k in found:
            self._ink(f"• {texts[k]}", 22)


# ====================================================================== small modals
class GiftShopModal(Panel):
    def __init__(self, ctrl: "GameScreen") -> None:
        super().__init__(kind="dark")
        self.ctrl = ctrl
        g = ctrl.game
        s = g.s
        _title_row(self, "TRINKETS & TREASURES", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        body.add(label("Something chosen with someone in mind. People remember gifts that show you listened.", 22, theme.MUTED))
        hints: dict[str, list[str]] = {}
        for cid, b in s.bonds.items():
            if b.met and cid in chars.CHARACTERS and people.level(s, cid) >= 20:
                for gid in chars.get(cid).loves:
                    hints.setdefault(gid, []).append(chars.get(cid).name)
        for gf in config.gifts():
            have = s.player.gifts.get(gf["id"], 0)
            loved = f"  ♥ {', '.join(hints[gf['id']])}" if gf["id"] in hints else ""
            b = PixelButton(f"{gf['name']} — ${gf['cost']:.0f}" + (f"  (have {have})" if have else ""), "gift", gf["desc"] + loved)
            b.setEnabled(s.player.cash >= gf["cost"])
            b.reason = "Not enough cash"
            b.clicked.connect(_msg(ctrl, lambda gid=gf["id"]: g.buy_gift(gid)))
            body.add(b)
        body.stretch()


class GiftPickModal(Panel):
    def __init__(self, ctrl: "GameScreen", cid: str) -> None:
        super().__init__(kind="dark")
        g = ctrl.game
        _title_row(self, f"A GIFT FOR {chars.get(cid).name.upper()}", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        for gid, n in g.s.player.gifts.items():
            if n <= 0:
                continue
            gf = config.gift(gid)
            b = PixelButton(f"{gf['name']} (x{n})", "gift", gf["desc"])
            b.clicked.connect(lambda _=False, x=gid: ctrl.give_gift(cid, x))
            body.add(b)
        body.stretch()


class PlansModal(Panel):
    def __init__(self, ctrl: "GameScreen", cid: str) -> None:
        super().__init__(kind="dark")
        g = ctrl.game
        _title_row(self, f"PLANS WITH {chars.get(cid).name.upper()}", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        body.add(label("Pick an evening and a place. Then keep it. People remember who shows up, and who doesn't.", 22, theme.MUTED))
        for off in g.plan_options(cid):
            b = PixelButton(off["label"], "calendar", "A promise, written in their calendar")
            b.clicked.connect(lambda _=False, o=off: ctrl.make_plans(cid, o))
            body.add(b)
        body.stretch()


class NightModal(Panel):
    def __init__(self, ctrl: "GameScreen", rep) -> None:
        super().__init__(kind="paper")
        self.ctrl = ctrl
        led = rep.ledger
        _title_row(self, f"THE LEDGER · DAY {rep.day}")
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        ink = theme.INK
        body.add(label(f"<i>{rep.reflection}</i>", 25, QColor(80, 50, 40)))
        inc_lines = "".join(f"<tr><td>{l.category}</td><td align='right'>+${l.amount:,.2f}</td><td>&nbsp;{l.note}</td></tr>" for l in led.income)
        exp_lines = "".join(f"<tr><td>{l.category}</td><td align='right'>−${l.amount:,.2f}</td><td>&nbsp;{l.note}</td></tr>" for l in led.expenses)
        net = led.net
        body.add(label(f"<table width='100%' cellspacing='2'>{inc_lines}{exp_lines}</table>", 21, ink))
        body.add(label(f"<b>Net today: <span style='color:{'#2e7a3a' if net >= 0 else '#a83a2a'}'>${net:,.2f}</span></b>"
                       f" · Cash ${rep.cash_after:,.2f}" + (f" · Owed ${rep.loan_after:,.2f}" if rep.loan_after > 0 else ""), 25, ink))
        if led.served or led.turned_away:
            body.add(label(f"{led.served} bowls served · {led.turned_away} turned away · diners {led.avg_satisfaction:.0f}% happy", 21, ink))

        def delta(name, a, b):
            d = b - a
            col = "#2e7a3a" if d >= 0 else "#a83a2a"
            return f"{name} {b:.0f} <span style='color:{col}'>({'+' if d >= 0 else ''}{d:.1f})</span>"
        body.add(label(" · ".join([delta("Hearth", rep.hearth_before, rep.hearth_after), delta("Standing", rep.rep_before, rep.rep_after),
                                   f"Energy after sleep {rep.energy_after:.0f}"]), 22, ink))
        for n in rep.notes:
            body.add(label(f"• {n}", 21, QColor(90, 60, 50)))
        if rep.weather_tomorrow:
            body.add(label(f"Tomorrow: {rep.weather_tomorrow.lower()}.", 21, QColor(90, 60, 50)))
        body.stretch()
        b = PixelButton("Sleep", "zzz", "A new day", accent=True)
        b.clicked.connect(ctrl.after_night)
        self.lay.addWidget(b)


class GazetteModal(Panel):
    def __init__(self, ctrl: "GameScreen", sc: dict) -> None:
        super().__init__(kind="paper")
        gz = sc.get("gazette", {})
        _title_row(self, "THE OAKHAVEN GAZETTE", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        g = ctrl.game
        body.add(label(f"Week {gz.get('week', 1)} · {clock.date_label(g.day)} · one copper", 20, QColor(100, 70, 50)))
        body.add(label(gz.get("headline", "").upper(), 16, theme.INK, kind="title"))
        body.add(label(f"<i>{gz.get('sub', '')}</i>", 24, QColor(70, 50, 40)))
        for it in gz.get("items", []):
            body.add(label(f"♦ {it}", 22, theme.INK))
        body.stretch()


class ConfirmModal(Panel):
    def __init__(self, ctrl: "GameScreen", title: str, text: str, on_yes: Callable[[], None], yes: str = "Yes", no: str = "Not yet") -> None:
        super().__init__(kind="dark")
        _title_row(self, title.upper())
        self.lay.addWidget(label(text, 25, theme.CREAM), 1)
        y = PixelButton(yes, "check", accent=True)
        n = PixelButton(no, "close")

        def do_yes():
            ctrl.close_modal()
            on_yes()
        y.clicked.connect(do_yes)
        n.clicked.connect(ctrl.close_modal)
        self.lay.addWidget(hrow(n, y))


class SettingsModal(Panel):
    def __init__(self, ctrl, settings: dict, on_change: Callable[[dict], None]) -> None:
        super().__init__(kind="dark")
        self.settings = settings
        _title_row(self, "SETTINGS", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        for key, name in (("music", "Music"), ("sfx", "Sound effects"), ("amb", "Ambience")):
            s = HourSlider(0, 10, settings.get(key, 0.6) * 10, color=theme.GOLD)
            s.changed.connect(lambda v, k=key: (settings.__setitem__(k, v / 10), on_change(settings)))
            body.add(hrow(label(name, 22, theme.CREAM), s))
        ts = HourSlider(1, 10, settings.get("text_speed", 5), color=theme.SKY)
        ts.changed.connect(lambda v: (settings.__setitem__("text_speed", v), on_change(settings)))
        body.add(hrow(label("Text speed", 22, theme.CREAM), ts))
        for key, name in (("bloom", "Bloom & glow"), ("rays", "Light rays"), ("dof", "Depth of field"), ("grain", "Film grain"),
                          ("fullscreen", "Fullscreen")):
            b = PixelButton(("[on]  " if settings.get(key, True) else "[off] ") + name, "gear")

            def toggle(_=False, k=key, btn=b, nm=name):
                settings[k] = not settings.get(k, True)
                btn.setText(("[on]  " if settings[k] else "[off] ") + nm)
                on_change(settings)
            b.clicked.connect(toggle)
            body.add(b)
        body.stretch()


class SaveModal(Panel):
    def __init__(self, ctrl, mode: str, slots: list[dict], on_pick: Callable[[int], None]) -> None:
        super().__init__(kind="dark")
        _title_row(self, "SAVE YOUR STORY" if mode == "save" else "CONTINUE A STORY", ctrl.close_modal)
        body = ScrollColumn()
        self.lay.addWidget(body, 1)
        for i, info in enumerate(slots):
            name = "Autosave" if i == 0 else f"Slot {i}"
            if info:
                sub = f"{info.get('name', '')} · Day {info.get('day')} · {info.get('shop', '')} · ${info.get('cash', 0):,.0f} · saved {info.get('when', '')}"
            else:
                sub = "Empty"
            b = PixelButton(name, "save", sub)
            b.setEnabled((mode == "save" and i > 0) or (mode == "load" and bool(info)))
            b.reason = "Empty" if mode == "load" else "Autosave only"
            b.clicked.connect(lambda _=False, k=i: on_pick(k))
            body.add(b)
        body.stretch()


class PauseModal(Panel):
    def __init__(self, ctrl, actions: list[tuple[str, str, Callable[[], None], bool]]) -> None:
        super().__init__(kind="dark")
        _title_row(self, "PAUSED", ctrl.close_modal)
        for text, icon, cb, enabled in actions:
            b = PixelButton(text, icon)
            b.setEnabled(enabled)
            b.clicked.connect(cb)
            self.lay.addWidget(b)
        self.lay.addStretch(1)


class DecorModal(Panel):
    """Pieces to buy and place yourself: for the business, and for home."""

    def __init__(self, ctrl: "GameScreen", tab: int = 0) -> None:
        super().__init__(kind="dark")
        self.ctrl = ctrl
        _title_row(self, "DECOR & ARRANGING", ctrl.close_modal)
        self.tabs = Tabs(["For the business", "For home"], ["shop", "home"])
        self.lay.addWidget(self.tabs)
        self.body = ScrollColumn()
        self.lay.addWidget(self.body, 1)
        self.tabs.changed.connect(self.show_tab)
        self.tabs.select(min(tab, 1))
        self.show_tab(self.tabs.index)

    def show_tab(self, i: int) -> None:
        self.body.clear()
        g = self.ctrl.game
        s = g.s
        where = "shop" if i == 0 else "home"
        items = s.business.decor_items if where == "shop" else s.player.decor_items
        cap = config.section("decor_caps")["max_items"]
        if where == "home" and s.player.housing == "cot":
            self.body.add(label("You sleep on a cot behind the cart. Decor needs walls: rent the room above the Copper Kettle, "
                                "or buy a cottage.", 22, theme.MUTED))
            self.body.stretch()
            return
        here = (where == "shop" and g.at_business()) or (where == "home" and g.location == "home" and s.player.housing != "cot")
        self.body.add(label(f"Everything you buy turns up in the room, and you can move it anywhere: "
                            f"press <b>E</b> or <b>Arrange the space</b> when you're there. "
                            f"{len(items)}/{cap} pieces.", 21, theme.MUTED))
        if here and g.can_arrange():
            b = PixelButton("Arrange the space now", "hands", "Pick things up, turn them, put them down", accent=True)
            b.clicked.connect(lambda: (self.ctrl.close_modal(), self.ctrl.start_arrange()))
            self.body.add(b)
        eff_key = "ambience" if where == "shop" else "hearth"
        tot = upkeep_decor_sum(s, eff_key, where)
        capv = config.section("decor_caps")[eff_key]
        self.body.add(label(("Ambience" if where == "shop" else "Quiet-evening Hearth") +
                            f" from decor: <b>+{tot:.2f}</b> (up to +{capv:.2f})", 21, theme.CREAM))
        for d in g.decor_catalog(where):
            eff = []
            if d.get("ambience") and where == "shop":
                eff.append(f"ambience +{d['ambience']:.3f}")
            if d.get("evening_appeal") and where == "shop":
                eff.append(f"+{d['evening_appeal'] * 100:.0f}% after dusk")
            if d.get("hearth") and where == "home":
                eff.append(f"evenings +{d['hearth']:.2f} Hearth")
            if d.get("sleep") and where == "home":
                eff.append(f"sleep +{d['sleep']}")
            owned = f" · you have {d['owned']}" if d["owned"] else ""
            b = PixelButton(f"{d['name']} — ${d['cost']:,.0f}", "brush", f"{d['desc']}  [{', '.join(eff) or 'looks nice'}]{owned}")
            ok = d["affordable"] and not d["full"]
            b.setEnabled(ok)
            b.reason = "No more room" if d["full"] else "Not enough cash"
            b.clicked.connect(_msg(self.ctrl, lambda did=d["id"], w=where: g.buy_decor(did, w)))
            self.body.add(b)
        if items:
            self.body.add(label("SELL BACK (HALF PRICE)", 10, theme.GOLD, kind="title"))
            for inst in items:
                try:
                    d = config.decor(inst.split("#")[0])
                except KeyError:
                    continue
                b = PixelButton(f"Sell the {d['name'].lower()}", "coin", f"+${d['cost'] * 0.5:.0f}")
                b.clicked.connect(_msg(self.ctrl, lambda it=inst, w=where: g.sell_decor(it, w)))
                self.body.add(b)
        self.body.stretch()


def upkeep_decor_sum(s, key: str, where: str) -> float:
    from ..core import upkeep
    return upkeep.decor_sum(s, key, where)
