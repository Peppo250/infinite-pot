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
from . import decor, layout, lighting, nav, scenedef, voxmesh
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
        self.dyn_decor: dict[tuple, Mesh] = {}

    def scene(self, sid: str, data: dict) -> dict:
        if sid in self.scenes:
            self.order.remove(sid)
            self.order.append(sid)
            return self.scenes[sid]
        up = {"static": self.r.upload(data["static"]), "shadow": self.r.upload(data["shadow"]),
              "gated": [(g["requires"], g["tag"], self.r.upload(g["mesh"])) for g in data["gated"]],
              "ring": self.r.upload(data["ring"]) if data.get("ring") is not None else None,
              "ring_glow": self.r.upload(data["ring_glow"]) if data.get("ring_glow") is not None else None,
              "movables": [self.r.upload(m["mesh"]) for m in data.get("movables", [])]}
        self.scenes[sid] = up
        self.order.append(sid)
        while len(self.order) > 4:
            old = self.order.pop(0)
            o = self.scenes[old]
            for m in [o["static"], o["shadow"], o["ring"], o["ring_glow"]] + [g[2] for g in o["gated"]] + o["movables"]:
                if m:
                    m.release()
            del self.scenes[old]
        return up

    def job_mesh(self, kind: str) -> Optional[Mesh]:
        key = ("job", kind)
        if key not in self.dyn_decor:
            from .props import job_prop
            self.dyn_decor[key] = self.r.upload(voxmesh.mesh(job_prop(kind).vol.as_dict(), floor_ao=True))
        return self.dyn_decor[key]

    def decor_mesh(self, m: dict) -> Optional[Mesh]:
        key = (m["info"].get("decor"), m["info"]["origin"][1])
        if key not in self.dyn_decor:
            self.dyn_decor[key] = self.r.upload(m["mesh"])
        return self.dyn_decor[key]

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
        self.hover_job: Optional[dict] = None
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
        # Movable furniture: the game tells us where things stand and what decor you own.
        self.layout_get: Optional[Callable[[str], dict]] = None
        self.layout_set: Optional[Callable[[str, str, list], None]] = None
        self.decor_get: Optional[Callable[[str], list]] = None
        self.base_meta: dict = {}
        self.placed: list[dict] = []
        self._occ: Optional[np.ndarray] = None
        self._static_cells: Optional[np.ndarray] = None
        self.arrange: Optional[dict] = None
        # Jobs (spills, crumbs, bowls, mud, bins): the game lists them; we find them a place and draw them.
        self.jobs_get: Optional[Callable[[], list]] = None
        self.job_items: list[dict] = []
        self._job_home: dict[str, tuple] = {}

    # ================================================================ setup
    def set_scene(self, sid: str, req: Callable[[dict], bool], view: str = "", keep_actors: bool = False) -> None:
        self.sid = sid
        self.data = scenedef.load(sid)
        self.base_meta = self.meta = self.data["meta"]
        self.req = req
        self.view_override = view
        self.arrange = None
        self.job_items = []
        self._job_home = {}
        if not keep_actors:
            self.actors = []
            self.customers = []
            self.seat_taken = {}
        self.queue_slots = [tuple(p) for p in self.meta.get("walk", {}).get("queue", [])]
        self.compose()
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
            if "mess" in (gg["requires"] or {}):
                continue   # you can walk over litter and through puddles
            if gg.get("nav") is not None and self._visible({"requires": gg["requires"]}):
                grid |= gg["nav"]
        return grid

    # ================================================================ movable furniture
    def _keep_clear(self) -> list:
        """Floor points furniture must not cover: the door, the queue, where people work and arrive."""
        b = self.base_meta
        pts = [tuple(p) for lst in b.get("walk", {}).values() for p in lst]
        for name in ("cook", "staff", "helper", "apprentice", "arrive", "home", "visitor", "spouse", "path"):
            pts += [(s[0], s[1]) for s in b.get("spots", {}).get(name, [])]
        return pts

    def compose(self) -> None:
        """Lay the furniture out (saved layout, defaults, or a free spot for new decor) and rebuild
        everything that depends on it: seats, spots, lights, hotspots, tags and the walking grid."""
        base = self.base_meta
        d = self.data
        if not base or d is None:
            return
        lay = dict((self.layout_get(self.sid) if self.layout_get else None) or {})
        meta = dict(base)
        meta["lights"] = list(base.get("lights", []))
        meta["seats"] = list(base.get("seats", []))
        meta["spots"] = {k: list(v) for k, v in base.get("spots", {}).items()}
        meta["hotspots"] = list(base.get("hotspots", []))
        meta["tags"] = {k: list(v) for k, v in base.get("tags", {}).items()}
        entries = [(m["info"]["key"], m, i) for i, m in enumerate(d.get("movables", []))]
        for (inst, did, label) in (self.decor_get(self.sid) if self.decor_get else []):
            entries.append((f"decor:{inst}", decor.movable(did, int(base["ground"]), label), -1))
        sx, _, sz = base["size"]
        static = self._nav_grid()
        self._static_cells = static
        occ = np.zeros((sx, sz), dtype=bool)
        keep = self._keep_clear()
        placed, pending = [], []
        for key, m, idx in entries:
            info = m["info"]
            if info.get("requires") and not self._visible({"requires": info["requires"]}):
                continue
            pos = lay.get(key)
            if pos is None and key.startswith("decor:"):
                pending.append((key, m, idx))
                continue
            pos = layout.default_pos(info) if pos is None else [int(pos[0]), int(pos[1]), int(pos[2]) % 4]
            placed.append({"key": key, "m": m, "idx": idx, "pos": pos})
            if not info.get("flat"):
                layout.stamp(occ, m["mask"], pos)
        for key, m, idx in pending:
            near = base.get("decor_anchor") or (sx * 0.5, sz * 0.62)
            seed = sum(ord(c) for c in key)
            pos = layout.find_spot(m["info"], m["mask"], tuple(base["size"]), static, occ, keep, near, seed) \
                if static is not None else None
            if pos is None:
                continue
            placed.append({"key": key, "m": m, "idx": idx, "pos": pos})
            if not m["info"].get("flat"):
                layout.stamp(occ, m["mask"], pos)
            if self.layout_set:
                self.layout_set(self.sid, key, pos)
        for p in placed:
            w = layout.placed(p["m"]["info"], p["pos"])
            p["w"] = w
            meta["seats"] += w["seats"]
            meta["lights"] += w["lights"]
            meta["hotspots"] += w["hotspots"]
            for n, lst in w["spots"].items():
                meta["spots"].setdefault(n, []).extend(lst)
            for t, lst in w["tags"].items():
                meta["tags"].setdefault(t, []).extend(lst)
        self.meta = meta
        self.placed = placed
        self._occ = occ
        self.nav = None if static is None else (static | layout.to_cells(occ))

    # ================================================================ jobs in the place
    def _job_anchor(self, anchor: str, slot: int) -> tuple[float, float, float]:
        """Where a job sits: on a table top, by a seat, at the door, on the counter, by the bins."""
        m = self.meta
        g = self.ground
        tags = m.get("tags", {})
        rng = random.Random(slot)
        if anchor == "table":
            tables = [e["box"] for t, lst in sorted(tags.items()) if t.startswith("table") for e in lst if self._visible(e)]
            if tables:
                x0, y0, z0, x1, y1, z1 = tables[slot % len(tables)]
                return (x0 + (x1 - x0) * rng.uniform(0.25, 0.6), y1, z0 + (z1 - z0) * rng.uniform(0.25, 0.6))
            anchor = "seat"
        if anchor == "seat":
            seats = self.seats()
            if seats:
                s = seats[slot % len(seats)]
                return (s["x"] + rng.uniform(-3, 3), g, s["z"] + rng.uniform(1, 4))
            anchor = "door"
        if anchor in ("counter", "bins"):
            boxes = [e["box"] for t in ("counter", "cart", "bar") for e in tags.get(t, []) if self._visible(e)]
            if boxes:
                x0, y0, z0, x1, y1, z1 = boxes[0]
                if anchor == "counter":
                    # Counter height, not the top of the box (a cart's box includes its umbrella).
                    return (x0 + (x1 - x0) * rng.uniform(0.15, 0.75), min(y1, g + 11), z1 - 4)
                return (x1 + 2, g, z0 + 1)
        door = (m.get("walk", {}).get("door") or [[m["size"][0] - 6, m["size"][2] - 6]])[0]
        cx, cz = m["size"][0] / 2, m["size"][2] / 2
        dx, dz = cx - door[0], cz - door[1]
        n = max(1e-3, math.hypot(dx, dz))
        k = 7 + rng.uniform(0, 6)
        return (door[0] + dx / n * k + rng.uniform(-3, 3), g, door[1] + dz / n * k + rng.uniform(-3, 3))

    def update_jobs(self) -> None:
        """Re-read the game's jobs: place them, give them hotspots, and walk workers to them and back."""
        if not self.jobs_get or not self.meta:
            self.job_items = []
            return
        items = []
        working = {}
        for j in self.jobs_get():
            x, y, z = self._job_anchor(j["anchor"], j["slot"])
            box = [x - 4, y, z - 4, x + 4, y + 6, z + 4]
            items.append(dict(j, pos=(x, y, z), box=box))
            if j.get("who"):
                working[j["who"]] = (j["uid"], x, z)
        self.job_items = items
        # Workers: walk to their job; walk home when it's done.
        for who, (uid, x, z) in working.items():
            a = self.find("player" if who == "player" else (who if who in ("clara", "sarah", "victoria") else f"staff_{who}"))
            if a is None:
                continue
            if who not in self._job_home:
                self._job_home[who] = (a.x, a.y, a.facing, a.cook)
                a.cook = 0.0
                self.walk(a, x - 2, z + 3, on_arrive=lambda act: act.look(160))
        for who in list(self._job_home):
            if who not in working:
                a = self.find("player" if who == "player" else (who if who in ("clara", "sarah", "victoria") else f"staff_{who}"))
                hx, hz, hf, hc = self._job_home.pop(who)
                if a is not None:
                    self.walk(a, hx, hz, on_arrive=lambda act, f=hf, c=hc: (act.look(f), setattr(act, "cook", c)))

    def pick_job(self, u: float, v: float) -> Optional[dict]:
        if self.last_vp is None:
            return None
        nx, ny = self._ndc(u, v)
        best, area = None, 9.0
        for j in self.job_items:
            if j.get("who"):
                continue
            r = self._box_ndc(j["box"])
            if r[0] <= nx <= r[2] and r[1] <= ny <= r[3]:
                ar = (r[2] - r[0]) * (r[3] - r[1])
                if ar < area:
                    best, area = j, ar
        return best

    def floor_point(self, u: float, v: float, y: Optional[float] = None) -> Optional[tuple[float, float]]:
        """Where a stage-normalised screen point lands on the floor."""
        if self.last_vp is None:
            return None
        inv = np.linalg.inv(self.last_vp)
        nx, ny = self._ndc(u, v)
        a = inv @ np.array([nx, ny, -1.0, 1.0])
        b = inv @ np.array([nx, ny, 1.0, 1.0])
        a, b = a[:3] / a[3], b[:3] / b[3]
        y = self.ground if y is None else y
        if abs(b[1] - a[1]) < 1e-6:
            return None
        t = (y - a[1]) / (b[1] - a[1])
        p = a + (b - a) * t
        return float(p[0]), float(p[2])

    def pick_movable(self, u: float, v: float) -> Optional[str]:
        if self.last_vp is None:
            return None
        nx, ny = self._ndc(u, v)
        best, area = None, 1e9
        for p in self.placed:
            r = self._box_ndc(p["w"]["box"])
            if r[0] <= nx <= r[2] and r[1] <= ny <= r[3]:
                ar = (r[2] - r[0]) * (r[3] - r[1]) * (6.0 if p["m"]["info"].get("flat") else 1.0)
                if ar < area:
                    best, area = p["key"], ar
        return best

    def movable_label(self, key: str) -> str:
        p = next((p for p in self.placed if p["key"] == key), None)
        return p["m"]["info"].get("label", key) if p else key

    def arrange_begin(self) -> None:
        self.arrange = {"hover": None, "carry": None, "pos": None, "valid": False, "orig": None}
        self.hover_actor = self.hover_spot = None

    def arrange_end(self) -> None:
        self.arrange_cancel()
        self.arrange = None
        self.compose()

    def _fits(self, key: str, pos: list) -> bool:
        p = next(p for p in self.placed if p["key"] == key)
        info, mask = p["m"]["info"], p["m"]["mask"]
        others = np.zeros_like(self._occ)
        for q in self.placed:
            if q["key"] != key and not q["m"]["info"].get("flat"):
                layout.stamp(others, q["m"]["mask"], q["pos"])
        return layout.fits(info, mask, pos, tuple(self.base_meta["size"]), self._static_cells, others, self._keep_clear())

    def arrange_hover(self, u: float, v: float) -> None:
        ar = self.arrange
        if ar is None:
            return
        if ar["carry"]:
            p = next(p for p in self.placed if p["key"] == ar["carry"])
            fp = self.floor_point(u, v)
            if fp is None:
                return
            fx, fz = layout.footprint_size(p["m"]["info"], ar["pos"][2])
            pos = [int(round(fp[0] - fx / 2)), int(round(fp[1] - fz / 2)), ar["pos"][2]]
            if pos != ar["pos"]:
                ar["pos"] = pos
                ar["valid"] = self._fits(ar["carry"], pos)
        else:
            ar["hover"] = self.pick_movable(u, v)

    def arrange_click(self, u: float, v: float) -> str:
        """Pick something up, or set it down. Returns what happened: picked | placed | blocked | none."""
        ar = self.arrange
        if ar is None:
            return "none"
        if ar["carry"]:
            if not ar["valid"]:
                return "blocked"
            key, pos = ar["carry"], list(ar["pos"])
            ar["carry"] = None
            if self.layout_set:
                self.layout_set(self.sid, key, pos)
            self.compose()
            return "placed"
        key = self.pick_movable(u, v)
        if not key:
            return "none"
        p = next(p for p in self.placed if p["key"] == key)
        ar["carry"], ar["pos"], ar["orig"], ar["valid"] = key, list(p["pos"]), list(p["pos"]), True
        return "picked"

    def arrange_pick(self, key: str) -> None:
        if self.arrange is None or not any(p["key"] == key for p in self.placed):
            return
        p = next(p for p in self.placed if p["key"] == key)
        self.arrange.update(carry=key, pos=list(p["pos"]), orig=list(p["pos"]), valid=True)

    def arrange_rotate(self, d: int = 1) -> None:
        ar = self.arrange
        if not ar or not ar["carry"]:
            return
        p = next(p for p in self.placed if p["key"] == ar["carry"])
        info = p["m"]["info"]
        fx0, fz0 = layout.footprint_size(info, ar["pos"][2])
        r = (ar["pos"][2] + d) % 4
        fx1, fz1 = layout.footprint_size(info, r)
        # Turn about the footprint's centre.
        ar["pos"] = [int(round(ar["pos"][0] + (fx0 - fx1) / 2)), int(round(ar["pos"][1] + (fz0 - fz1) / 2)), r]
        ar["valid"] = self._fits(ar["carry"], ar["pos"])

    def arrange_cancel(self) -> None:
        ar = self.arrange
        if ar and ar["carry"]:
            ar["carry"] = None
            ar["pos"] = None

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
        self.hover_job = self.pick_job(u, v) if not self.arrange else None
        if self.hover_job:
            self.hover_actor, self.hover_spot = None, None
            return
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
        if up.get("ring"):
            items.append(DrawItem(up["ring"], shadow=False))
        if up.get("ring_glow"):
            # The town's lamps and windows come on as the light goes.
            items.append(DrawItem(up["ring_glow"], shadow=False,
                                  emit_scale=max(lighting.gate("night", env), lighting.gate("dusk", env) * 0.6)))
        ar = self.arrange
        for p in self.placed:
            mesh = up["movables"][p["idx"]] if p["idx"] >= 0 else gpu.decor_mesh(p["m"])
            if mesh is None:
                continue
            pos = p["pos"]
            it = DrawItem(mesh)
            if ar:
                if ar["carry"] == p["key"] and ar["pos"]:
                    pos = ar["pos"]
                    it.tint = 0.45
                    it.tint_col = (1.0, 0.86, 0.45) if ar["valid"] else (1.0, 0.35, 0.3)
                    it.model = layout.model(p["m"]["info"], pos)
                    it.model[1, 3] += 2.0 + math.sin(self.t * 6) * 0.4
                elif ar["hover"] == p["key"] and not ar["carry"]:
                    it.tint = 0.22
                    it.tint_col = (1.0, 0.9, 0.6)
            if it.model is None or ar is None or ar["carry"] != p["key"]:
                it.model = layout.model(p["m"]["info"], pos)
            items.append(it)
        for j in self.job_items:
            mesh = gpu.job_mesh(j["kind"])
            if mesh is None:
                continue
            x, y, z = j["pos"]
            m = translate(x - 4.5, y + 0.05, z - 4.5)
            m[0, 0] = m[1, 1] = m[2, 2] = 1.5        # a touch larger than life, so you can find it
            it = DrawItem(mesh, model=m, shadow=False)
            if j.get("who"):
                it.alpha = 0.55 + 0.35 * math.sin(self.t * 6)        # being dealt with
            elif self.hover_job is j:
                it.tint, it.tint_col = 0.35, (1.0, 0.85, 0.5)
            items.append(it)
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
        for p in self.placed:
            if p["m"]["info"].get("flat") or (ar and ar["carry"] == p["key"]):
                continue
            x0, y0, z0, x1, y1, z1 = p["w"]["box"]
            if y1 - y0 >= 6:
                occ.append(((x0 + x1) / 2, y0, (z0 + z1) / 2, min(7.0, 0.42 * max(x1 - x0, z1 - z0))))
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
            # The smooth body face for everything drawn over the 3D view: the blocky title face is drawn
            # without antialiasing and breaks up on the GL surface at in-between sizes.
            self.font = theme.font("body", 20)
            self.label_font = theme.font("body", 20)
        scale = rect[3] / 270.0
        g = self.ground
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setRenderHint(QPainter.Antialiasing, True)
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
        # A little badge over every job still waiting for someone.
        badge = assets.image("ui", "icons", "broom.png")
        for j in self.job_items:
            if j.get("who") or badge.isNull():
                continue
            x, y, z = j["pos"]
            wx, wy = self.to_widget((x, y + 9, z), rect)
            r = max(11.0, rect[3] * 0.019)
            bob = math.sin(self.t * 4 + j["uid"]) * 2
            p.setPen(QColor(208, 160, 80, 230))
            p.setBrush(QColor(30, 20, 26, 215) if self.hover_job is not j else QColor(150, 90, 50, 235))
            p.drawEllipse(QPointF(wx, wy + bob), r, r)
            p.drawImage(QRectF(wx - r * 0.7, wy + bob - r * 0.7, r * 1.4, r * 1.4), badge)
        # "You are here" on the map.
        if self.marker:
            sp = self.spots(self.marker)
            if sp:
                x, z = sp[0][0], sp[0][1]
                bob = math.sin(self.t * 3) * 3
                px, py = self.to_widget((x, g + 22, z), rect)
                self._tag(p, rect, "You are here", px, py + bob, arrow=True)
        # Floating text.
        for ft in self.texts:
            k = ft.t / ft.ttl
            x, y = self.to_widget((ft.x, ft.y + 6 * k, ft.z), rect)
            a = int(255 * min(1.0, (1 - k) * 2.5))
            f = QFont(self.font)
            f.setPixelSize(int(max(18, 8.5 * scale)))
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
        ar = self.arrange
        if ar and (ar["carry"] or ar["hover"]):
            key = ar["carry"] or ar["hover"]
            pl = next((q for q in self.placed if q["key"] == key), None)
            if pl:
                box = layout.placed(pl["m"]["info"], ar["pos"])["box"] if ar["carry"] and ar["pos"] else pl["w"]["box"]
                x0, y0, z0, x1, y1, z1 = box
                txt = pl["m"]["info"].get("label", key)
                if ar["carry"]:
                    txt += "  ·  R to turn" if ar["valid"] else "  ·  doesn't fit here"
                label = (txt, ((x0 + x1) / 2, y1 + 3, (z0 + z1) / 2))
        elif self.hover_job:
            j = self.hover_job
            x, y, z = j["pos"]
            label = (f"{j['label']} · click to deal with it", (x, y + 6, z))
        elif self.hover_actor and self.hover_actor.name:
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
            self._tag(p, rect, text, x, y)

    def _tag(self, p: QPainter, rect, text: str, x: float, y: float, arrow: bool = False) -> None:
        """A readable label over the 3D view: dark rounded plate, light text, kept inside the stage."""
        f = QFont(self.label_font)
        f.setPixelSize(int(max(20, min(34, rect[3] * 0.044))))
        p.setFont(f)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(text)
        pad = max(6, f.pixelSize() // 3)
        w, h = tw + pad * 2, fm.height() + pad
        left = min(max(x - w / 2, rect[0] + 4), rect[0] + rect[2] - w - 4)
        top = min(max(y - h - (10 if arrow else 4), rect[1] + 4), rect[1] + rect[3] - h - 4)
        r = QRectF(left, top, w, h)
        p.setPen(QColor(208, 160, 80, 200))
        p.setBrush(QColor(24, 16, 22, 225))
        p.drawRoundedRect(r, 4, 4)
        if arrow:
            from PySide6.QtGui import QPolygonF
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 210, 120))
            cx, cy = min(max(x, r.left() + 8), r.right() - 8), r.bottom()
            p.drawPolygon(QPolygonF([QPointF(cx - 7, cy), QPointF(cx + 7, cy), QPointF(cx, cy + 10)]))
        p.setPen(QColor(255, 230, 180))
        p.drawText(r, Qt.AlignCenter, text)
