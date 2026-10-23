"""Music, sound effects and layered ambience (pygame mixer).

Ambience loops (fire, rain, crowd, crickets, birds, river, wind) play on
their own channels and fade toward target volumes chosen by the scene,
weather and time of day. Everything degrades silently without a device.
"""
from __future__ import annotations

import os
import random
from typing import Optional

from .render import assets

try:
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame
    _HAVE = True
except Exception:  # pragma: no cover
    _HAVE = False

SFX_FILES = {
    "click": ("songs", "UI sounds", "SFX_Button_004.wav"),
    "hover": ("songs", "UI sounds", "SFX_Item_Select_001.wav"),
    "coin": ("songs", "UI sounds", "SFX_Coin_Particle_004.wav"),
    "good": ("songs", "UI sounds", "SFX_Positive_Feedback_008.wav"),
    "notify": ("songs", "UI sounds", "SFX_Notification_008.wav"),
    "select": ("songs", "UI sounds", "SFX_Button_018.wav"),
    "voice_a": ("songs", "UI sounds", "SFX_Dialogue_VO_Agathe_003.wav"),
    "voice_f": ("songs", "UI sounds", "SFX_Dialogue_VO_Frank_004.wav"),
    "voice_f2": ("songs", "UI sounds", "SFX_Dialogue_VO_Frank_006.wav"),
    "voice_j": ("songs", "UI sounds", "SFX_Dialogue_VO_Jacob_002.wav"),
    "chime": ("assets", "audio", "chime.wav"),
    "page": ("assets", "audio", "page.wav"),
    "door": ("assets", "audio", "door.wav"),
    "sparkle": ("assets", "audio", "sparkle.wav"),
    "heart": ("assets", "audio", "heart.wav"),
    "pour": ("assets", "audio", "pour.wav"),
    "thud": ("assets", "audio", "thud.wav"),
    "bell": ("assets", "audio", "bell.wav"),
}
VOICES = {"agathe": ["voice_a"], "frank": ["voice_f", "voice_f2"], "jacob": ["voice_j"]}
MUSIC = {"home": "home.mp3", "hotel": "hotel.mp3", "bar": "bar.mp3", "romance": "romance.mp3"}
AMBIENCE = ("fire", "rain", "crowd", "night", "birds", "river", "wind", "kitchen")


class Audio:
    def __init__(self) -> None:
        self.ok = False
        self.music_vol = 0.55
        self.sfx_vol = 0.7
        self.amb_vol = 0.6
        self.track = ""
        self.sounds: dict = {}
        self.amb_channels: dict = {}
        self.amb_target: dict[str, float] = {k: 0.0 for k in AMBIENCE}
        self.amb_level: dict[str, float] = {k: 0.0 for k in AMBIENCE}
        self.muted = False

    def init(self) -> None:
        if not _HAVE or self.ok:
            return
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(32)
            self.ok = True
        except Exception:
            self.ok = False
            return
        for k, parts in SFX_FILES.items():
            p = os.path.join(assets.ROOT, *parts)
            if os.path.exists(p):
                try:
                    self.sounds[k] = pygame.mixer.Sound(p)
                except Exception:
                    pass
        for i, name in enumerate(AMBIENCE):
            p = os.path.join(assets.AUDIO, f"amb_{name}.wav")
            if os.path.exists(p):
                try:
                    snd = pygame.mixer.Sound(p)
                    ch = pygame.mixer.Channel(20 + i)
                    ch.play(snd, loops=-1)
                    ch.set_volume(0.0)
                    self.amb_channels[name] = ch
                except Exception:
                    pass

    # -------------------------------------------------------------- sfx
    def sfx(self, name: str, vol: float = 1.0) -> None:
        if not self.ok or self.muted:
            return
        s = self.sounds.get(name)
        if s:
            s.set_volume(self.sfx_vol * vol * (0.35 if name == "hover" else 1.0))
            s.play()

    def voice(self, kind: str) -> None:
        opts = VOICES.get(kind)
        if opts:
            self.sfx(random.choice(opts), 0.55)

    # -------------------------------------------------------------- music
    def music(self, track: str, fade_ms: int = 1400) -> None:
        if not self.ok or track == self.track:
            return
        self.track = track
        try:
            pygame.mixer.music.fadeout(fade_ms // 2)
            if not track:
                return
            p = os.path.join(assets.SONGS, MUSIC.get(track, track))
            if os.path.exists(p):
                pygame.mixer.music.load(p)
                pygame.mixer.music.set_volume(0.0 if self.muted else self.music_vol)
                pygame.mixer.music.play(loops=-1, fade_ms=fade_ms)
        except Exception:
            pass

    def set_volumes(self, music: float, sfx: float, amb: float) -> None:
        self.music_vol, self.sfx_vol, self.amb_vol = music, sfx, amb
        if self.ok:
            try:
                pygame.mixer.music.set_volume(0.0 if self.muted else music)
            except Exception:
                pass

    # -------------------------------------------------------------- ambience
    def ambience(self, levels: dict[str, float]) -> None:
        for k in AMBIENCE:
            self.amb_target[k] = levels.get(k, 0.0)

    def tick(self, dt: float) -> None:
        if not self.ok:
            return
        for k, ch in self.amb_channels.items():
            cur = self.amb_level[k]
            tgt = self.amb_target[k] * (0.0 if self.muted else self.amb_vol)
            cur += (tgt - cur) * min(1.0, dt * 1.5)
            self.amb_level[k] = cur
            ch.set_volume(max(0.0, min(1.0, cur)))


AUDIO = Audio()


def sfx(name: str, vol: float = 1.0) -> None:
    AUDIO.sfx(name, vol)


def music(track: str, fade_ms: int = 1400) -> None:
    AUDIO.music(track, fade_ms)
