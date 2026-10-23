"""Synthesised ambience loops and sound effects (numpy -> 16-bit WAV)."""
from __future__ import annotations

import os
import wave

import numpy as np

SR = 22050


def _write(path: str, x: np.ndarray, stereo: np.ndarray | None = None) -> None:
    x = np.asarray(x, dtype=np.float32)
    if stereo is None:
        stereo = np.stack([x, x], 1)
    peak = np.max(np.abs(stereo)) + 1e-9
    stereo = stereo / peak * 0.85
    data = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def _lowpass(x: np.ndarray, a: float) -> np.ndarray:
    """One-pole low-pass (a in 0..1, smaller = darker)."""
    y = np.empty_like(x)
    acc = 0.0
    # Vectorised via cumulative filter in chunks for speed.
    from itertools import accumulate
    y = np.fromiter(accumulate(x, lambda s, v: s + a * (v - s)), dtype=np.float32, count=len(x))
    return y


def _bandpass(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = (f >= lo) & (f <= hi)
    soft = np.exp(-((np.log(np.maximum(f, 1) / np.sqrt(lo * hi))) ** 2) / 0.9)
    return np.fft.irfft(X * np.where(m, 1.0, soft * 0.15), len(x)).astype(np.float32)


def _loopify(x: np.ndarray, fade: float = 0.6) -> np.ndarray:
    n = int(fade * SR)
    head, tail = x[:n].copy(), x[-n:].copy()
    t = np.linspace(0, 1, n, dtype=np.float32)
    x = x[n:].copy()
    x[-n:] = tail * (1 - t) + head * t
    return x


def _env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-4))


def fire(sec: float = 10.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(1)
    n = int(sec * SR)
    rumble = _bandpass(rng.standard_normal(n).astype(np.float32), 40, 400) * 0.4
    hiss = _bandpass(rng.standard_normal(n).astype(np.float32), 2000, 8000) * 0.05
    out = rumble + hiss
    for _ in range(int(sec * 22)):
        i = rng.integers(0, n - 4000)
        k = int(rng.integers(200, 2500))
        pop = rng.standard_normal(k) * _env(k, 0.0005, rng.uniform(0.002, 0.02))
        out[i:i + k] += pop.astype(np.float32) * rng.uniform(0.2, 1.0)
    return _loopify(out)


def rain(sec: float = 10.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(2)
    n = int(sec * SR)
    base = _bandpass(rng.standard_normal(n).astype(np.float32), 500, 9000) * 0.5
    out = base
    for _ in range(int(sec * 60)):
        i = rng.integers(0, n - 1000)
        k = int(rng.integers(100, 600))
        f = rng.uniform(2000, 6000)
        t = np.arange(k) / SR
        out[i:i + k] += (np.sin(2 * np.pi * f * t) * _env(k, 0.0003, 0.004)).astype(np.float32) * 0.3
    return _loopify(out)


def crowd(sec: float = 12.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(3)
    n = int(sec * SR)
    out = np.zeros(n, dtype=np.float32)
    t = np.arange(n) / SR
    for v in range(8):
        voice = _bandpass(rng.standard_normal(n).astype(np.float32), 180 + v * 30, 900 + v * 80)
        syll = np.clip(np.sin(2 * np.pi * rng.uniform(2.5, 5.5) * t + rng.uniform(0, 6)), 0, 1) ** 2
        phrase = np.clip(np.sin(2 * np.pi * rng.uniform(0.08, 0.2) * t + rng.uniform(0, 6)) * 1.5, 0, 1)
        out += voice * syll * phrase * 0.35
    for _ in range(int(sec * 1.2)):
        i = rng.integers(0, n - 8000)
        k = 6000
        f = rng.uniform(2200, 3400)
        tt = np.arange(k) / SR
        out[i:i + k] += (np.sin(2 * np.pi * f * tt) * _env(k, 0.001, 0.08)).astype(np.float32) * 0.15
    return _loopify(out)


def night(sec: float = 10.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(4)
    n = int(sec * SR)
    t = np.arange(n) / SR
    out = _bandpass(rng.standard_normal(n).astype(np.float32), 100, 600) * 0.08
    for c in range(4):
        f = rng.uniform(4200, 5200)
        rate = rng.uniform(1.4, 2.2)
        gate = (np.sin(2 * np.pi * rate * t + rng.uniform(0, 6)) > 0.6).astype(np.float32)
        trill = (np.sin(2 * np.pi * 38 * t) > 0).astype(np.float32)
        pan = rng.uniform(0.2, 1.0)
        out += np.sin(2 * np.pi * f * t).astype(np.float32) * gate * trill * 0.06 * pan
    return _loopify(out)


def birds(sec: float = 12.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(5)
    n = int(sec * SR)
    out = _bandpass(rng.standard_normal(n).astype(np.float32), 200, 1500) * 0.03
    for _ in range(int(sec * 1.6)):
        i = int(rng.integers(0, n - 30000))
        notes = int(rng.integers(2, 6))
        pos = i
        for k in range(notes):
            d = int(rng.uniform(0.05, 0.14) * SR)
            tt = np.arange(d) / SR
            f0, f1 = rng.uniform(2500, 4000), rng.uniform(3000, 5500)
            f = f0 + (f1 - f0) * (tt / tt[-1])
            ph = 2 * np.pi * np.cumsum(f) / SR
            out[pos:pos + d] += (np.sin(ph) * np.sin(np.pi * tt / tt[-1])).astype(np.float32) * 0.18
            pos += d + int(rng.uniform(0.02, 0.08) * SR)
            if pos > n - 8000:
                break
    return _loopify(out)


def river(sec: float = 10.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(6)
    n = int(sec * SR)
    t = np.arange(n) / SR
    base = _bandpass(rng.standard_normal(n).astype(np.float32), 150, 2500)
    mod = 0.7 + 0.3 * np.sin(2 * np.pi * 0.3 * t) * np.sin(2 * np.pi * 0.11 * t)
    out = base * mod * 0.5
    for _ in range(int(sec * 8)):
        i = rng.integers(0, n - 3000)
        k = 2500
        f = rng.uniform(500, 1400)
        tt = np.arange(k) / SR
        glug = np.sin(2 * np.pi * (f + 600 * tt / tt[-1]) * tt) * _env(k, 0.002, 0.02)
        out[i:i + k] += glug.astype(np.float32) * 0.08
    return _loopify(out)


def wind(sec: float = 12.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(7)
    n = int(sec * SR)
    t = np.arange(n) / SR
    base = _bandpass(rng.standard_normal(n).astype(np.float32), 80, 900)
    swell = 0.4 + 0.6 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.19 * t + 1))
    return _loopify(base * swell * 0.5)


def kitchen(sec: float = 10.0, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(8)
    n = int(sec * SR)
    out = _bandpass(rng.standard_normal(n).astype(np.float32), 1500, 7000) * 0.04
    for _ in range(int(sec * 14)):
        i = rng.integers(0, n - 3000)
        k = int(rng.integers(800, 2400))
        f = rng.uniform(180, 420)
        tt = np.arange(k) / SR
        bub = np.sin(2 * np.pi * (f + 300 * tt / tt[-1]) * tt) * _env(k, 0.002, 0.015)
        out[i:i + k] += bub.astype(np.float32) * rng.uniform(0.1, 0.3)
    return _loopify(out)


# ---------------------------------------------------------------- one-shots
def chime() -> np.ndarray:
    d = int(1.6 * SR)
    t = np.arange(d) / SR
    out = np.zeros(d, dtype=np.float32)
    for i, (f, a) in enumerate(((880, 1.0), (1320, 0.5), (1760, 0.35), (2640, 0.2))):
        out += (np.sin(2 * np.pi * f * t) * a * np.exp(-t * (2.2 + i))).astype(np.float32)
    second = np.zeros(d, dtype=np.float32)
    off = int(0.12 * SR)
    for i, (f, a) in enumerate(((1175, 0.8), (1760, 0.4), (2350, 0.25))):
        second[off:] += (np.sin(2 * np.pi * f * t[:-off]) * a * np.exp(-t[:-off] * (2.5 + i))).astype(np.float32)
    return out + second * 0.8


def sparkle() -> np.ndarray:
    d = int(1.4 * SR)
    t = np.arange(d) / SR
    out = np.zeros(d, dtype=np.float32)
    rng = np.random.default_rng(9)
    for k in range(9):
        off = int(k * 0.07 * SR)
        f = 1600 * 2 ** (k / 7) * rng.uniform(0.99, 1.01)
        tt = t[:d - off]
        out[off:] += (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 6) * 0.4).astype(np.float32)
    return out


def page() -> np.ndarray:
    d = int(0.35 * SR)
    rng = np.random.default_rng(10)
    x = _bandpass(rng.standard_normal(d).astype(np.float32), 1500, 9000)
    t = np.arange(d) / SR
    env = np.sin(np.pi * np.clip(t / 0.3, 0, 1)) ** 2
    return x * env


def door() -> np.ndarray:
    d = int(0.8 * SR)
    rng = np.random.default_rng(11)
    t = np.arange(d) / SR
    creak = np.sin(2 * np.pi * (300 + 200 * np.sin(t * 9)) * t) * np.exp(-t * 3) * 0.3
    thump = _bandpass(rng.standard_normal(d).astype(np.float32), 50, 300) * np.exp(-(t - 0.5).clip(0) * 18) * (t > 0.5)
    return (creak + thump * 2).astype(np.float32)


def heart() -> np.ndarray:
    d = int(1.0 * SR)
    t = np.arange(d) / SR
    out = np.zeros(d, dtype=np.float32)
    for off in (0.0, 0.22):
        tt = np.clip(t - off, 0, None)
        out += (np.sin(2 * np.pi * 60 * tt) * np.exp(-tt * 18) * (t >= off)).astype(np.float32)
    return out


def pour() -> np.ndarray:
    d = int(1.1 * SR)
    rng = np.random.default_rng(12)
    t = np.arange(d) / SR
    x = _bandpass(rng.standard_normal(d).astype(np.float32), 600, 3000)
    tone = np.sin(2 * np.pi * (400 + 600 * t) * t) * 0.2
    env = np.sin(np.pi * np.clip(t / 1.05, 0, 1))
    return (x * 0.6 + tone) * env


def thud() -> np.ndarray:
    d = int(0.5 * SR)
    t = np.arange(d) / SR
    return (np.sin(2 * np.pi * 70 * t) * np.exp(-t * 10)).astype(np.float32)


def bell() -> np.ndarray:
    d = int(1.2 * SR)
    t = np.arange(d) / SR
    out = np.zeros(d, dtype=np.float32)
    for f, a in ((1568, 1.0), (2093, 0.6), (3136, 0.3)):
        out += (np.sin(2 * np.pi * f * t) * a * np.exp(-t * 4)).astype(np.float32)
    return out


def build_audio(out: str) -> None:
    os.makedirs(out, exist_ok=True)
    loops = {"fire": fire, "rain": rain, "crowd": crowd, "night": night, "birds": birds, "river": river,
             "wind": wind, "kitchen": kitchen}
    for name, fn in loops.items():
        x = fn()
        rng = np.random.default_rng(len(name))
        # Gentle stereo width: a slightly delayed copy on the right.
        dl = int(0.011 * SR)
        right = np.concatenate([x[-dl:], x[:-dl]])
        _write(os.path.join(out, f"amb_{name}.wav"), x, np.stack([x, right * 0.9 + x * 0.1], 1))
    for name, fn in (("chime", chime), ("sparkle", sparkle), ("page", page), ("door", door), ("heart", heart),
                     ("pour", pour), ("thud", thud), ("bell", bell)):
        _write(os.path.join(out, f"{name}.wav"), fn())
    print(f"  audio: {len(loops)} ambience loops, 8 effects")
