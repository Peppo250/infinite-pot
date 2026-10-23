"""Stage: the living voxel diorama - scene meshes, people, particles, lighting,
picking and the crisp overlay (emotes, floating text, labels).

Drop-in successor of the 2D SceneView: the UI talks to it with the same verbs
(set_scene, spots, add/find/remove, service_event, pick, hover...), but all
positions are floor coordinates in the diorama (x, z).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter

from ..render import assets
from ..render.timeofday import Env, compute
from . import lighting, nav, scenedef
from .actor import Actor
from .engine import DrawItem, IsoCamera, Mesh, project, rot_y, translate
from .particles3d import Particles3D
from .rig import CHAR_SCALE, RigCache, draw_items, head_height, pose


@dataclass
class FloatText:
    text: str
    x: float
    y: float
    z: float
    color: QColor
    ttl: float = 1.6
    t: float = 0.0


@dataclass
class Customer:
    actor: Actor
    state: str = "queue"   # queue | seat | leave
    seat: int = -1
    pay: float = 0.0


def _shadow_disk() -> np.ndarray:
    """A flat dark disk for contact shadows (drawn screen-door transparent)."""
    out = []
    n = 14
    for i in range(n):
        a0, a1 = i / n * math.tau, (i + 1) / n * math.tau
        for (x, z) in ((0, 0), (math.cos(a1), math.sin(a1)), (math.cos(a0), math.sin(a0))):
            out.append([x * 3.4, 0.06, z * 3.0, 0, 1, 0, 0.0, 0.0, 0.0, 1.0, 0.0])
    return np.array(out, dtype=np.float32)


class _GPU:
    """Per-renderer resources: scene meshes (small LRU), rigs, dynamic particle buffers."""

    def __init__(self, renderer) -> None:
        self.r = renderer
        self.scenes: dict[str, dict] = {}
        self.order: list[str] = []
        self.rigs = RigCache(renderer)
        self.disk = renderer.upload(_shadow_disk())
        self.dyn: dict[str, tuple] = {}

    def scene(self, sid: str, data: dict) -> dict:
        if sid in self.scenes:
            self.order.remove(sid)
            self.order.append(sid)
            return self.scenes[sid]
        up = {"static": self.r.upload(data["static"]), "shadow": self.r.upload(data["shadow"]),
              "gated": [(g["requires"], g["tag"], self.r.upload(g["mesh"])) for g in data["gated"]]}
        self.scenes[sid] = up
        self.order.append(sid)
        while len(self.order) > 4:
            old = self.order.pop(0)
            for m in [self.scenes[old]["static"], self.scenes[old]["shadow"]] + [g[2] for g in self.scenes[old]["gated"]]:
                if m:
                    m.release()
            del self.scenes[old]
        return up

    def dynamic(self, name: str, data: np.ndarray) -> Optional[Mesh]:
        """Stream a per-frame vertex array (particles) into a growable buffer."""
        if len(data) == 0:
            return None
        ctx = self.r.ctx
        need = data.nbytes
        cur = self.dyn.get(name)
        if cur is None or cur[0].size < need:
            if cur:
                cur[1].release()
                cur[0].release()
            vbo = ctx.buffer(reserve=max(need, 1 << 16) * 2, dynamic=True)
            vao = ctx.vertex_array(self.r.p_main, [(vbo, "3f 3f 3f 1f 1f", "in_pos", "in_nrm", "in_col", "in_ao", "in_emit")])
            vao_s = ctx.vertex_array(self.r.p_shadow, [(vbo, "3f 32x", "in_pos")])
            cur = (vbo, vao, vao_s)
            self.dyn[name] = cur
        cur[0].orphan()
        cur[0].write(np.ascontiguousarray(data, dtype="f4").tobytes())
        return Mesh(cur[0], cur[1], cur[2], len(data))


class Stage:
    def __init__(self) -> None:
        self.sid = ""
        self.meta: dict = {}
        self.data: Optional[dict] = None
        self.req: Callable[[dict], bool] = lambda r: True
        self.actors: list[Actor] = []
        self.parts = Particles3D()
        self.texts: list[FloatText] = []
        self.minute = 9 * 60.0
        self.day = 1
        self.weather = "Clear"
        self.env: Env = compute(self.minute, self.day, self.weather, True)
        self.t = 0.0
        self.hover_actor: Optional[Actor] = None
        self.hover_spot: Optional[dict] = None
        self.pot_warmth = 1.0
        self.fade = 1.0
        self.fade_target = 0.0
        self.fade_speed = 2.2
        self.flash = 0.0
        self.desat = 0.0
        self.customers: list[Customer] = []
        self.seat_taken: dict[int, Customer] = {}
        self.queue_slots: list[tuple[float, float]] = []
        self.folk_rng = random.Random(7)
        self.font: Optional[QFont] = None
        self.label_font: Optional[QFont] = None
        self.view_override = ""
        self.show_labels = True
        self.focus: Optional[str] = None      # aid the camera leans toward (conversations)
        self.marker: Optional[str] = None     # map: the spot name of where you are
        self._focus_k = 0.0
        self._gpu: dict[int, _GPU] = {}
        self.last_vp: Optional[np.ndarray] = None
        self.last_rect = (0, 0, 1, 1)
        self.cam = IsoCamera()
        self.nav = None
        self.aspect = 16 / 9

    # ================================================================ setup
    def set_scene(self, sid: str, req: Callable[[dict], bool], view: str = "", keep_actors: bool = False) -> None:
        self.sid = sid
        self.data = scenedef.load(sid)
        self.meta = self.data["meta"]
        self.req = req
        self.view_override = view
        if not keep_actors:
            self.actors = []
            self.customers = []
            self.seat_taken = {}
        self.queue_slots = [tuple(p) for p in self.meta.get("walk", {}).get("queue", [])]
        self.nav = self._nav_grid()
        emitters = list(self.meta.get("particles", []))
        pot = self.pot_pos()
        if pot:
            emitters.append({"kind": "steam", "x": pot[0], "y": pot[1] + 1, "z": pot[2]})
            emitters.append({"kind": "sparkle", "x": pot[0], "y": pot[1] + 1, "z": pot[2], "rate": 0.0, "pot": True})
        interior = self.interior
        if not interior:
            emitters += [{"kind": "petals"}, {"kind": "leaves"}]
        sx, sy, sz = self.meta["size"]
        self.parts.configure(emitters, ((0, 0, 0), (sx, sy, sz)), float(self.meta["ground"]), interior)
        self.focus = None
        self._focus_k = 0.0
        self.flash_in()

    @property
    def interior(self) -> bool:
        return bool(self.meta.get("ambient", {}).get("interior", self.meta.get("kind") == "interior"))

    @property
    def ground(self) -> float:
        return float(self.meta.get("ground", 4))

    def flash_in(self) -> None:
        self.fade = 1.0
        self.fade_target = 0.0

    def set_clock(self, minute: float, day: int, weather: str) -> None:
        self.minute, self.day, self.weather = minute, day, weather

    def _nav_grid(self):
        d = self.data
        if d is None or d.get("nav") is None:
            return None
        grid = np.array(d["nav"], dtype=bool)
        for gg in d["gated"]:
            if gg.get("nav") is not None and self._visible({"requires": gg["requires"]}):
                grid |= gg["nav"]
        return grid

    def walk(self, a: Actor, x: float, z: float, on_arrive=None) -> None:
        """Send someone somewhere, around the furniture."""
        a.stand()
        a.go(nav.find_path(self.nav, (a.x, a.y), (x, z)), on_arrive=on_arrive)

    def _visible(self, item: dict) -> bool:
        r = item.get("requires")
        if not r:
            return True
        r = {k: v for k, v in r.items() if not k.startswith("_")}
        return True if not r else bool(self.req(r))

    # ================================================================ actors
    def add(self, actor: Actor) -> Actor:
        self.actors.append(actor)
        return actor

    def remove(self, actor: Actor) -> None:
        if actor in self.actors:
            self.actors.remove(actor)

    def find(self, aid: str) -> Optional[Actor]:
        return next((a for a in self.actors if a.aid == aid), None)

    def spots(self, name: str) -> list:
        return [s for s in self.meta.get("spots", {}).get(name, []) if len(s) < 6 or self._visible({"requires": s[5]})]

    def seats(self) -> list[dict]:
        return [s for s in self.meta.get("seats", []) if self._visible(s)]

    def place(self, key: str, sp: list, aid: str = "", name: str = "", clickable: bool = False, sit_ok: bool = True,
              role: str = "") -> Actor:
        """Put someone on a spot [x, z, angle, pose]."""
        x, z, ang, pose_, y = (list(sp) + [45.0, "stand", 0.0][len(sp) - 2:])[:5]
        a = Actor(key=key, x=x, y=z, aid=aid, name=name, facing=ang, clickable=clickable, role=role)
        a.seat_y = float(y)
        if pose_ == "sit" and sit_ok:
            a.sit(ang)
        return self.add(a)

    # ---------------------------------------------------------------- crowd
    def _door(self) -> tuple[float, float]:
        d = self.meta.get("walk", {}).get("door") or [[self.meta["size"][0] - 6, self.meta["size"][2] - 6]]
        return tuple(self.folk_rng.choice(d))

    def _new_folk(self) -> Actor:
        key = f"folk_{self.folk_rng.randrange(16)}"
        x, z = self._door()
        a = Actor(key=key, x=x + self.folk_rng.uniform(-3, 3), y=z + self.folk_rng.uniform(-3, 3),
                  speed=self.folk_rng.uniform(9, 12.5), role="customer")
        a.alpha = 0.0
        a.fading = -2.5
        return self.add(a)

    def _queue_pos(self, i: int) -> tuple[float, float]:
        if not self.queue_slots:
            sx, _, sz = self.meta["size"]
            return (sx * 0.5, sz * 0.6 + i * 5)
        if i < len(self.queue_slots):
            return self.queue_slots[i]
        last = self.queue_slots[-1]
        prev = self.queue_slots[-2] if len(self.queue_slots) > 1 else (last[0], last[1] - 5)
        dx, dy = last[0] - prev[0], last[1] - prev[1]
        k = i - len(self.queue_slots) + 1
        return (last[0] + dx * k, last[1] + dy * k)

    def _queue_face(self) -> float:
        if len(self.queue_slots) > 1:
            (x0, z0), (x1, z1) = self.queue_slots[0], self.queue_slots[1]
            return math.degrees(math.atan2(x0 - x1, z0 - z1)) % 360
        return 225.0

    def _requeue(self) -> None:
        q = [c for c in self.customers if c.state == "queue"]
        face = self._queue_face()
        for i, c in enumerate(q):
            tx, ty = self._queue_pos(i)
            if abs(c.actor.x - tx) > 0.5 or abs(c.actor.y - ty) > 0.5:
                last = c.actor.path[-1] if c.actor.path else None
                if last is None or abs(last[0] - tx) > 0.5 or abs(last[1] - ty) > 0.5:
                    self.walk(c.actor, tx, ty, on_arrive=lambda a, f=face: a.look(f))

    def service_event(self, arrivals: int, served: int, left: int, revenue: float, tips: float, golden: bool) -> None:
        """Turn a 15-minute simulation tick into people."""
        cap = 12
        visible_queue = sum(1 for c in self.customers if c.state == "queue")
        for _ in range(min(arrivals, max(0, cap - visible_queue))):
            self.customers.append(Customer(self._new_folk()))
        self._requeue()
        per_head = (revenue + tips) / served if served else 0.0
        seats = self.seats()
        q = [c for c in self.customers if c.state == "queue"]
        for _ in range(served):
            c = q.pop(0) if q else Customer(self._new_folk())
            if c not in self.customers:
                self.customers.append(c)
            free = [i for i in range(len(seats)) if i not in self.seat_taken]
            c.pay = per_head
            if free:
                i = self.folk_rng.choice(free)
                self.seat_taken[i] = c
                c.seat = i
                c.state = "seat"
                s = seats[i]
                self.walk(c.actor, s["x"], s["z"], on_arrive=lambda a, s=s: self._sit_down(a, s))
                c.actor.timer = self.folk_rng.uniform(9, 16)
            else:
                # Takeaway: pay at the counter and wander off with a bowl.
                c.state = "leave"
                self._pay(c)
                self._leave(c, happy=True)
        for _ in range(min(left, len(q))):
            c = q.pop()
            c.state = "leave"
            c.actor.say("angry", 1.8)
            c.actor.feel("angry", 2.5)
            self._leave(c, happy=False)
        if golden:
            pot = self.pot_pos()
            if pot:
                self.parts.burst("gold", pot[0], pot[1] + 2, pot[2], 30)
                self.flash = 0.16
        self._requeue()

    def _sit_down(self, a: Actor, s: dict) -> None:
        a.sit(s["angle"])
        a.seat_y = s.get("y", 0.0)

    def _pay(self, c: Customer) -> None:
        if c.pay > 0:
            a = c.actor
            self.texts.append(FloatText(f"+${c.pay:.2f}", a.x, self.ground + 22, a.y, QColor(255, 222, 120)))
            a.say("coin", 1.0)
            a.feel("happy", 2.0)

    def _leave(self, c: Customer, happy: bool) -> None:
        x, z = self._door()

        def gone(a: Actor) -> None:
            a.fading = 2.5
        self.walk(c.actor, x + self.folk_rng.uniform(-3, 3), z + self.folk_rng.uniform(-3, 3), on_arrive=gone)
        c.actor.speed *= 1.1

    def _crowd_update(self, dt: float) -> None:
        for c in list(self.customers):
            a = c.actor
            if c.state == "seat" and a.state == "sit":
                a.timer -= dt
                if a.timer <= 0:
                    self._pay(c)
                    if self.folk_rng.random() < 0.2:
                        a.say(self.folk_rng.choice(["heart", "note", "sparkle"]), 1.4)
                    self.seat_taken.pop(c.seat, None)
                    c.state = "leave"
                    self._leave(c, True)
            if a.fading > 0 and a.alpha <= 0.02:
                self.customers.remove(c)
                self.remove(a)

    def clear_crowd(self) -> None:
        for c in self.customers:
            self.remove(c.actor)
        self.customers = []
        self.seat_taken = {}

    def pot_pos(self) -> Optional[tuple[float, float, float]]:
        for e in self.meta.get("tags", {}).get("pot", []):
            if self._visible(e):
                x0, y0, z0, x1, y1, z1 = e["box"]
                return (x0 + x1) / 2, y1 - 2, (z0 + z1) / 2
        return None

    # ================================================================ camera + picking
    def _camera(self, dt: float) -> IsoCamera:
        cm = self.meta.get("camera", {"target": [50, 10, 50], "zoom": 80})
        if self.view_override and f"camera_{self.view_override}" in self.meta:
            cm = self.meta[f"camera_{self.view_override}"]
        tx, ty, tz = cm["target"]
        zoom = cm["zoom"]
        # A slow breath of movement, so the diorama never feels frozen.
        tx += math.sin(self.t * 0.11) * 0.6
        tz += math.cos(self.t * 0.13) * 0.6
        a = self.find(self.focus) if self.focus else None
        goal = 1.0 if a else 0.0
        self._focus_k += (goal - self._focus_k) * min(1.0, dt * 2.0)
        if a or self._focus_k > 0.01:
            if a:
                self._fx, self._fz = a.x, a.y
            fx, fz = getattr(self, "_fx", tx), getattr(self, "_fz", tz)
            k = self._focus_k
            tx += (fx - tx) * 0.35 * k
            tz += (fz - tz) * 0.35 * k
            ty += (self.ground + 12 - ty) * 0.35 * k
            zoom *= 1.0 - 0.18 * k
        self.cam.target = (tx, ty, tz)
        self.cam.zoom = zoom
        return self.cam

    def _ndc(self, u: float, v: float) -> tuple[float, float]:
        return u * 2 - 1, 1 - v * 2

    def _actor_box(self, a: Actor) -> Optional[tuple]:
        if self.last_vp is None:
            return None
        g = self.ground
        body = self._gpu_any_body(a)
        hh = head_height(body) if body else 19
        top = hh * (0.78 if a.state == "sit" else 1.0)
        fx, fy, fz = project(self.last_vp, (a.x, g, a.y))
        hx, hy, hz = project(self.last_vp, (a.x, g + top, a.y))
        hw = (hy - fy) * 0.32
        return (fx - hw, fy, fx + hw, hy, fz)

    def _gpu_any_body(self, a: Actor):
        from .character import body_for
        try:
            return body_for(a.key, "neutral")
        except Exception:
            return None

    def pick(self, u: float, v: float) -> tuple[Optional[Actor], Optional[dict]]:
        if self.last_vp is None:
            return None, None
        nx, ny = self._ndc(u, v)
        best, best_d = None, 9.0
        for a in self.actors:
            if not a.clickable or a.hidden or a.alpha < 0.5:
                continue
            b = self._actor_box(a)
            if b and b[0] <= nx <= b[2] and b[1] <= ny <= b[3] and b[4] < best_d:
                best, best_d = a, b[4]
        if best:
            return best, None
        hit, area = None, 9.0
        for hs in self.meta.get("hotspots", []):
            if not self._visible(hs):
                continue
            r = self._box_ndc(hs["box"])
            if r[0] <= nx <= r[2] and r[1] <= ny <= r[3]:
                ar = (r[2] - r[0]) * (r[3] - r[1])
                if ar < area:
                    hit, area = hs, ar
        return None, hit

    def _box_ndc(self, box) -> tuple:
        x0, y0, z0, x1, y1, z1 = box
        pts = [project(self.last_vp, (x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def hover(self, u: float, v: float) -> None:
        self.hover_actor, self.hover_spot = self.pick(u, v)

    def float_text(self, text: str, x: float, z: float, color: QColor, ttl: float = 1.8) -> None:
        self.texts.append(FloatText(text, x, self.ground + 22, z, color, ttl))

    # ================================================================ simulation
    def frame(self, dt: float) -> None:
        self.t += dt
        self.env = env = compute(self.minute, self.day, self.weather, self.interior)
        if self.fade != self.fade_target:
            step = dt * self.fade_speed
            self.fade = self.fade_target if abs(self.fade - self.fade_target) < step else self.fade + step * (1 if self.fade_target > self.fade else -1)
        self.flash = max(0.0, self.flash - dt * 0.6)
        for a in list(self.actors):
            a.update(dt)
        self._crowd_update(dt)
        p = self.parts
        p.weather, p.season, p.night, p.pot_warmth = self.weather, env.season, env.night, self.pot_warmth
        for e in p.emitters:
            if e.get("pot"):
                e["rate"] = max(0.0, (self.pot_warmth - 0.75) * 3.0)
        p.update(dt)
        for ft in list(self.texts):
            ft.t += dt
            if ft.t >= ft.ttl:
                self.texts.remove(ft)

    # ================================================================ rendering
    def render(self, renderer, target, viewport: tuple, dt: float) -> None:
        if not self.data:
            return
        gpu = self._gpu.get(id(renderer))
        if gpu is None:
            gpu = self._gpu[id(renderer)] = _GPU(renderer)
        up = gpu.scene(self.sid, self.data)
        vx, vy, w, h = viewport
        self.aspect = w / max(1, h)
        cam = self._camera(dt)
        env = self.env
        items = [DrawItem(up["static"]), DrawItem(up["shadow"], visible=False)]
        w_ = self.pot_warmth
        for req, tag, mesh in up["gated"]:
            lay = req.get("_layer", "")
            if not self._visible({"requires": req}):
                continue
            it = DrawItem(mesh)
            if lay == "night":
                # Lamplit windows: they appear (dithered in) as the light goes.
                gn = max(lighting.gate("night", env), lighting.gate("dusk", env) * 0.6)
                if gn < 0.04:
                    continue
                it.emit_scale = gn
                it.alpha = min(1.0, gn * 2.0)
                it.shadow = False
            elif lay == "pot":
                it.emit_scale = 0.35 + 0.75 * w_
                it.tint = max(0.0, 0.55 - w_) * 0.9
                it.tint_col = (0.55, 0.7, 1.0)
            items.append(it)
        g = self.ground
        occ = []
        for a in self.actors:
            if a.hidden or a.alpha <= 0.01:
                continue
            body, _ = gpu.rigs.get(a.key, a.expr)
            sit = a.state == "sit"
            x, z = a.x, a.y
            ang = math.radians(a.facing)
            if sit:
                x -= math.sin(ang) * 1.0
                z -= math.cos(ang) * 1.0
            mats = pose(body, pos=(x, g + a.seat_y, z), facing=ang, walk=a.walk_phase, moving=a.moving, sit=sit,
                        eat=a.eating(), bob=a.anim_t, wave=a.wave, cook=a.cook)
            hov = a is self.hover_actor
            tint = 0.16 if hov else a.glow * 0.6
            its = draw_items(gpu.rigs, a.key, a.expr, mats, tint=tint, tint_col=(1.0, 0.86, 0.55))
            for it in its:
                it.alpha = a.alpha
            items += its
            if a.alpha > 0.3:
                occ.append((x, g + a.seat_y, z, 4.2 if not sit else 3.6))
        hard = gpu.dynamic("parts", self.parts.mesh(False))
        if hard:
            items.append(DrawItem(hard, shadow=False))
        soft = gpu.dynamic("soft", self.parts.mesh(True))
        if soft:
            items.append(DrawItem(soft, shadow=False, alpha=0.5))
        lt = lighting.build(env, self.meta, self.day, self.t, cam, self.aspect, self._visible_req, self.pot_warmth, self.weather)
        lt.occluders = occ
        lt.fade = self.fade
        lt.flash = self.flash
        lt.desat = self.desat
        sx, sy, sz = self.meta["size"]
        renderer.render(target, viewport, cam, items, lt, ((0, 0, 0), (sx, sy, sz)), dt)
        self.last_vp = renderer.last_vp

    def _visible_req(self, r: dict) -> bool:
        return self._visible({"requires": r})

    # ================================================================ overlay
    def to_widget(self, p, rect) -> tuple[float, float]:
        nx, ny, _ = project(self.last_vp, p)
        x, y, w, h = rect
        return x + (nx * 0.5 + 0.5) * w, y + (0.5 - ny * 0.5) * h

    def paint_overlay(self, p: QPainter, rect) -> None:
        """rect: (x, y, w, h) of the stage in widget pixels."""
        if self.last_vp is None or not self.meta:
            return
        if self.font is None:
            from ..ui import theme
            self.font = theme.font("body", 20)
            self.label_font = theme.font("title", 9)
        scale = rect[3] / 270.0
        g = self.ground
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        # Emotes above heads.
        for a in self.actors:
            if not a.emote or a.hidden or a.alpha < 0.3:
                continue
            body = self._gpu_any_body(a)
            top = (head_height(body) if body else 19) * (0.8 if a.state == "sit" else 1.0)
            x, y = self.to_widget((a.x, g + top + 3, a.y), rect)
            icon = assets.image("ui", "emotes", f"{a.emote}.png")
            if icon.isNull():
                continue
            k = max(2.0, round(scale * 0.9))
            bob = math.sin(self.t * 6) * 1.2 * k
            iw, ih = icon.width() * k, icon.height() * k
            p.setOpacity(a.alpha)
            p.drawImage(QRectF(x - iw / 2, y - ih + bob, iw, ih), icon)
            p.setOpacity(1.0)
        # "You are here" on the map.
        if self.marker:
            sp = self.spots(self.marker)
            if sp:
                x, z = sp[0][0], sp[0][1]
                bob = math.sin(self.t * 3) * 3
                px, py = self.to_widget((x, g + 22, z), rect)
                f = QFont(self.label_font)
                f.setPixelSize(int(max(11, 4.2 * scale)))
                p.setFont(f)
                fm = QFontMetrics(f)
                text = "You are here"
                tw = fm.horizontalAdvance(text)
                r = QRectF(px - tw / 2 - 6, py - fm.height() - 6 + bob, tw + 12, fm.height() + 6)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(24, 16, 22, 210))
                p.drawRoundedRect(r, 3, 3)
                p.setBrush(QColor(255, 210, 120))
                cx = px
                cy = r.bottom()
                from PySide6.QtGui import QPolygonF
                p.drawPolygon(QPolygonF([QPointF(cx - 6, cy), QPointF(cx + 6, cy), QPointF(cx, cy + 9)]))
                p.setPen(QColor(255, 226, 168))
                p.drawText(r, Qt.AlignCenter, text)
        # Floating text.
        for ft in self.texts:
            k = ft.t / ft.ttl
            x, y = self.to_widget((ft.x, ft.y + 6 * k, ft.z), rect)
            a = int(255 * min(1.0, (1 - k) * 2.5))
            f = QFont(self.font)
            f.setPixelSize(int(max(14, 7 * scale)))
            p.setFont(f)
            fm = QFontMetrics(f)
            tw = fm.horizontalAdvance(ft.text)
            p.setPen(QColor(30, 18, 24, a))
            p.drawText(QPointF(x - tw / 2 + 2, y + 2), ft.text)
            c = QColor(ft.color)
            c.setAlpha(a)
            p.setPen(c)
            p.drawText(QPointF(x - tw / 2, y), ft.text)
        # Hover label.
        label = None
        if self.hover_actor and self.hover_actor.name:
            a = self.hover_actor
            body = self._gpu_any_body(a)
            top = (head_height(body) if body else 19) * (0.8 if a.state == "sit" else 1.0)
            label = (a.name, (a.x, g + top + 2, a.y))
        elif self.hover_spot:
            hs = self.hover_spot
            x0, y0, z0, x1, y1, z1 = hs["box"]
            label = (hs.get("label", ""), ((x0 + x1) / 2, y1 + 2, (z0 + z1) / 2))
        if label and label[0] and self.show_labels:
            text, pt = label
            x, y = self.to_widget(pt, rect)
            f = QFont(self.label_font)
            f.setPixelSize(int(max(11, 4.2 * scale)))
            p.setFont(f)
            fm = QFontMetrics(f)
            tw = fm.horizontalAdvance(text)
            pad = 6
            r = QRectF(x - tw / 2 - pad, y - fm.height() - pad, tw + pad * 2, fm.height() + pad)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(24, 16, 22, 210))
            p.drawRoundedRect(r, 3, 3)
            p.setPen(QColor(255, 226, 168))
            p.drawText(r, Qt.AlignCenter, text)
