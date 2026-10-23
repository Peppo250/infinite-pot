"""Particles as tiny voxels: dust motes, embers, steam, fireflies, petals, rain, snow, gold."""
from __future__ import annotations

import math
import random

import numpy as np

# A unit cube centred on the origin, as 36 vertices: pos, normal.
_F = [((1, 0, 0), [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, -1), (1, 1, 1), (1, -1, 1)]),
      ((-1, 0, 0), [(-1, -1, -1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)]),
      ((0, 1, 0), [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (-1, 1, -1), (1, 1, 1), (1, 1, -1)]),
      ((0, -1, 0), [(-1, -1, -1), (1, -1, 1), (-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)]),
      ((0, 0, 1), [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
      ((0, 0, -1), [(-1, -1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1)])]
CUBE_P = np.array([p for _, ps in _F for p in ps], dtype=np.float32) * 0.5
CUBE_N = np.array([n for n, ps in _F for _ in ps], dtype=np.float32)


def _lin(c):
    return tuple((v / 255.0) ** 2.2 for v in c)


PALETTE = {
    "dust": [(255, 236, 200)],
    "ember": [(255, 170, 60), (255, 120, 40), (255, 210, 120)],
    "steam": [(240, 236, 230)],
    "firefly": [(220, 255, 140), (255, 240, 150)],
    "petal_spring": [(250, 200, 215), (255, 230, 240), (240, 170, 190)],
    "petal_summer": [(255, 230, 120), (250, 250, 240)],
    "leaf_autumn": [(214, 120, 50), (190, 80, 40), (230, 170, 60), (160, 90, 40)],
    "rain": [(170, 190, 220)],
    "snow": [(250, 250, 255)],
    "gold": [(255, 214, 110), (255, 240, 170), (255, 180, 70)],
    "heart": [(255, 120, 150)],
}


class P3:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "life", "ttl", "size", "col", "emit", "kind", "soft", "ph")

    def __init__(self, kind, x, y, z, vx, vy, vz, ttl, size, col, emit, soft=False):
        self.kind, self.x, self.y, self.z = kind, x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.life, self.ttl, self.size, self.col, self.emit, self.soft = 0.0, ttl, size, col, emit, soft
        self.ph = random.uniform(0, 6.28)


class Particles3D:
    MAX = 700

    def __init__(self) -> None:
        self.ps: list[P3] = []
        self.emitters: list[dict] = []
        self.bounds = ((0, 0, 0), (100, 50, 100))
        self.ground = 4.0
        self.interior = True
        self.weather = "Clear"
        self.season = "Spring"
        self.night = 0.0
        self.pot_warmth = 1.0
        self.acc: dict[int, float] = {}
        self.rng = random.Random(3)

    def configure(self, emitters: list[dict], bounds, ground: float, interior: bool) -> None:
        self.ps = []
        self.emitters = list(emitters)
        self.bounds = bounds
        self.ground = ground
        self.interior = interior
        self.acc = {}

    # ------------------------------------------------------------ spawning
    def _spawn(self, kind: str, x, y, z, vx=0.0, vy=0.0, vz=0.0, ttl=2.0, size=0.5, emit=0.0, soft=False, pal=None) -> None:
        if len(self.ps) >= self.MAX:
            return
        col = _lin(self.rng.choice(PALETTE[pal or kind]))
        self.ps.append(P3(kind, x, y, z, vx, vy, vz, ttl, size, col, emit, soft))

    def burst(self, kind: str, x: float, y: float, z: float, n: int = 20) -> None:
        r = self.rng
        for _ in range(n):
            a = r.uniform(0, math.tau)
            sp = r.uniform(4, 12)
            self._spawn(kind, x, y, z, math.cos(a) * sp * 0.6, r.uniform(6, 16), math.sin(a) * sp * 0.6,
                        r.uniform(0.8, 1.6), r.uniform(0.4, 0.8), emit=1.0)

    def _emit(self, e: dict, dt: float, i: int) -> None:
        r = self.rng
        k = e["kind"]
        (x0, y0, z0), (x1, y1, z1) = self.bounds
        rate = {"dust": 6, "embers": 5, "steam": 9, "sparkle": 0.0, "fireflies": 3, "petals": 3, "leaves": 3}.get(k, 2)
        if "rate" in e:
            rate = e["rate"]
        if k == "fireflies" and self.night < 0.3:
            return
        if k == "petals" and self.season not in ("Spring", "Summer"):
            return
        if k == "leaves" and self.season != "Autumn":
            return
        self.acc[i] = self.acc.get(i, 0.0) + rate * dt
        while self.acc[i] >= 1.0:
            self.acc[i] -= 1.0
            if k == "dust":
                bx = e.get("box", [x0, y0 + 4, z0, x1, y1 * 0.7, z1])
                self._spawn("dust", r.uniform(bx[0], bx[3]), r.uniform(bx[1], bx[4]), r.uniform(bx[2], bx[5]),
                            r.uniform(-0.3, 0.3), r.uniform(-0.15, 0.15), r.uniform(-0.3, 0.3), r.uniform(4, 8), 0.22,
                            emit=0.35)
            elif k == "embers":
                self._spawn("ember", e["x"] + r.uniform(-3, 3), e["y"], e["z"] + r.uniform(-1, 1), r.uniform(-0.6, 0.6),
                            r.uniform(3, 6), r.uniform(0.2, 1.2), r.uniform(1.0, 2.2), r.uniform(0.25, 0.45), emit=1.0)
            elif k == "steam":
                w = self.pot_warmth
                self._spawn("steam", e["x"] + r.uniform(-2, 2), e["y"], e["z"] + r.uniform(-2, 2), r.uniform(-0.4, 0.4),
                            r.uniform(3, 5), r.uniform(-0.4, 0.4), r.uniform(1.6, 2.6), r.uniform(0.6, 1.0),
                            emit=0.15 + 0.2 * w, soft=True)
            elif k == "sparkle":
                self._spawn("gold", e["x"] + r.uniform(-3, 3), e["y"] + r.uniform(0, 2), e["z"] + r.uniform(-3, 3),
                            0, r.uniform(2, 4), 0, r.uniform(0.8, 1.4), 0.3, emit=1.0)
            elif k == "fireflies":
                bx = e.get("box", [x0 + 4, self.ground + 2, z0 + 4, x1 - 4, self.ground + 22, z1 - 4])
                self._spawn("firefly", r.uniform(bx[0], bx[3]), r.uniform(bx[1], bx[4]), r.uniform(bx[2], bx[5]),
                            0, 0, 0, r.uniform(3, 6), 0.35, emit=1.0 * self.night)
            elif k in ("petals", "leaves"):
                pal = ("petal_" + ("spring" if self.season == "Spring" else "summer")) if k == "petals" else "leaf_autumn"
                self._spawn("petal", r.uniform(x0, x1 * 0.7), self.ground + 40, r.uniform(z0, z1 * 0.7), r.uniform(1.0, 2.5),
                            r.uniform(-3, -2), r.uniform(1.0, 2.5), 16, 0.45, emit=0.0, pal=pal)

    def update(self, dt: float) -> None:
        for i, e in enumerate(self.emitters):
            self._emit(e, dt, i)
        r = self.rng
        (x0, y0, z0), (x1, y1, z1) = self.bounds
        if not self.interior:
            if self.weather in ("Rain", "Storm"):
                n = int((90 if self.weather == "Rain" else 150) * dt + r.random())
                for _ in range(n):
                    self._spawn("rain", r.uniform(x0, x1 + 20), y1 + 10, r.uniform(z0, z1 + 20), -2.0, -70, -2.0, 1.2, 0.18)
            elif self.weather == "Snow":
                n = int(30 * dt + r.random())
                for _ in range(n):
                    self._spawn("snow", r.uniform(x0, x1 + 10), y1 + 6, r.uniform(z0, z1 + 10), 0.5, -4, 0.5, 14, 0.4, emit=0.1)
        g = self.ground
        alive = []
        for p in self.ps:
            p.life += dt
            if p.life >= p.ttl:
                continue
            k = p.kind
            if k == "firefly":
                p.vx = math.sin(p.life * 1.3 + p.ph) * 2.0
                p.vy = math.sin(p.life * 0.9 + p.ph * 2) * 1.0
                p.vz = math.cos(p.life * 1.1 + p.ph) * 2.0
            elif k == "petal":
                p.vx += math.sin(p.life * 2 + p.ph) * dt * 2
            elif k == "dust":
                p.vx += math.sin(p.life + p.ph) * dt * 0.1
            elif k == "gold":
                p.vy -= dt * 14
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.z += p.vz * dt
            if not (x0 - 2 <= p.x <= x1 + 2 and z0 - 2 <= p.z <= z1 + 2):
                continue
            if p.y < g and k in ("rain", "snow", "petal", "gold"):
                if k == "rain" and r.random() < 0.3:
                    self._spawn("rain", p.x, g + 0.2, p.z, r.uniform(-3, 3), r.uniform(3, 6), r.uniform(-3, 3), 0.15, 0.15)
                if k in ("snow", "petal") and p.ttl - p.life > 2:
                    p.ttl = p.life + 2.0
                    p.vx = p.vy = p.vz = 0.0
                    p.y = g + 0.1
                    alive.append(p)
                continue
            alive.append(p)
        self.ps = alive

    # ------------------------------------------------------------ geometry
    def mesh(self, soft: bool) -> np.ndarray:
        ps = [p for p in self.ps if p.soft == soft]
        if not ps:
            return np.zeros((0, 11), dtype=np.float32)
        n = len(ps)
        pos = np.array([(p.x, p.y, p.z) for p in ps], dtype=np.float32)
        size = np.empty((n, 3), dtype=np.float32)
        col = np.array([p.col for p in ps], dtype=np.float32)
        emit = np.empty(n, dtype=np.float32)
        for i, p in enumerate(ps):
            t = p.life / p.ttl
            s = p.size
            if p.kind == "steam":
                s *= 0.6 + t * 1.6
                s *= 1.0 - max(0.0, t - 0.7) / 0.3
            elif p.kind in ("ember", "gold", "firefly"):
                s *= 1.0 - t * 0.6
            fade = min(1.0, (1 - t) * 3, p.life * 4 + 0.2)
            if p.kind == "rain":
                size[i] = (s, s * 9, s)
            else:
                size[i] = (s, s, s)
            e = p.emit * fade
            if p.kind == "firefly":
                e *= 0.5 + 0.5 * math.sin(p.life * 4 + p.ph)
            emit[i] = min(1.0, max(0.0, e))
        out = np.zeros((n, 36, 11), dtype=np.float32)
        out[:, :, 0:3] = CUBE_P[None] * size[:, None, :] + pos[:, None, :]
        out[:, :, 3:6] = CUBE_N[None]
        out[:, :, 6:9] = col[:, None, :]
        out[:, :, 9] = 1.0
        out[:, :, 10] = emit[:, None]
        return out.reshape(-1, 11)
