"""People in a diorama: walking floor paths, sitting, eating, emoting.

Positions are floor coordinates: `x` (east) and `y` (= world z, south).
Facing is an angle in degrees about the vertical: 0 faces +z, 90 faces +x;
45 faces the camera.
"""
from __future__ import annotations

import math
import random
from typing import Callable, Optional

FACES = {"front": 45.0, "back": 225.0, "left": 315.0, "right": 135.0,
         "+z": 0.0, "+x": 90.0, "-z": 180.0, "-x": 270.0}


def face_angle(f) -> float:
    if isinstance(f, (int, float)):
        return float(f)
    return FACES.get(str(f), 45.0)


class Actor:
    def __init__(self, key: str, x: float, y: float, aid: str = "", name: str = "", facing=45.0,
                 speed: float = 11.0, role: str = "", clickable: bool = False, expr: str = "neutral") -> None:
        self.key = key
        self.x, self.y = float(x), float(y)
        self.aid = aid
        self.name = name
        self._facing = face_angle(facing)
        self.turn_to = self._facing
        self.state = "idle"          # idle | walk | sit
        self.speed = speed
        self.path: list = []
        self.on_arrive: Optional[Callable[["Actor"], None]] = None
        self.anim_t = random.uniform(0, 10)
        self.walk_phase = 0.0
        self.emote = ""
        self.emote_t = 0.0
        self.eat_t = 0.0
        self.timer = 0.0
        self.role = role
        self.data: dict = {}
        self.clickable = clickable
        self.glow = 0.0
        self.alpha = 1.0
        self.fading = 0.0
        self.hidden = False
        self.expr = expr
        self.expr_t = 0.0
        self.seat_y = 0.0           # extra height when seated on something raised
        self.wave = 0.0
        self.cook = 0.0

    # ------------------------------------------------------------ facing
    @property
    def facing(self) -> float:
        return self._facing

    @facing.setter
    def facing(self, f) -> None:
        self._facing = self.turn_to = face_angle(f)

    def look(self, f) -> None:
        """Turn smoothly toward an angle or a named direction."""
        self.turn_to = face_angle(f)

    def look_at(self, x: float, y: float) -> None:
        self.turn_to = math.degrees(math.atan2(x - self.x, y - self.y)) % 360

    # ------------------------------------------------------------ verbs
    def go(self, pts: list, on_arrive: Optional[Callable[["Actor"], None]] = None) -> None:
        self.path = [tuple(p[:2]) for p in pts]
        self.on_arrive = on_arrive
        if self.path:
            self.state = "walk"

    def sit(self, face=None) -> None:
        self.state = "sit"
        if face is not None:
            self.facing = face
        self.path = []

    def stand(self) -> None:
        if self.state == "sit":
            self.state = "idle"

    def say(self, emote: str, t: float = 1.6) -> None:
        self.emote, self.emote_t = emote, t

    def feel(self, expr: str, t: float = 3.0) -> None:
        self.expr, self.expr_t = expr, t

    # ------------------------------------------------------------ update
    def update(self, dt: float) -> None:
        self.anim_t += dt
        if self.emote_t > 0:
            self.emote_t -= dt
            if self.emote_t <= 0:
                self.emote = ""
        if self.expr_t > 0:
            self.expr_t -= dt
            if self.expr_t <= 0:
                self.expr = "neutral"
        if self.fading:
            self.alpha = max(0.0, min(1.0, self.alpha - dt * self.fading))
            if self.fading < 0 and self.alpha >= 1.0:
                self.fading = 0.0
        if self.state == "walk" and self.path:
            tx, ty = self.path[0]
            dx, dy = tx - self.x, ty - self.y
            dist = math.hypot(dx, dy)
            step = self.speed * dt
            if dist > 1e-3:
                self.turn_to = math.degrees(math.atan2(dx, dy)) % 360
            self.walk_phase += dt * self.speed * 0.55
            if dist <= step:
                self.x, self.y = tx, ty
                self.path.pop(0)
                if not self.path:
                    self.state = "idle"
                    cb, self.on_arrive = self.on_arrive, None
                    if cb:
                        cb(self)
            else:
                self.x += dx / dist * step
                self.y += dy / dist * step
        if self.state == "sit":
            self.eat_t += dt
        # Smooth turning (shortest way round).
        d = (self.turn_to - self._facing + 540) % 360 - 180
        k = min(1.0, dt * 10)
        self._facing = (self._facing + d * k) % 360
        self.wave = max(0.0, self.wave - dt * 0.6)

    @property
    def moving(self) -> bool:
        return self.state == "walk" and bool(self.path)

    def eating(self) -> float:
        if self.state != "sit" or self.role != "customer":
            return 0.0
        ph = self.eat_t % 3.0
        return max(0.0, math.sin(min(1.0, ph / 0.9) * math.pi)) if ph < 0.9 else 0.0
