"""Calendar, seasons, festivals, weather and daylight."""
from __future__ import annotations

import random
from typing import Optional

from . import config
from .state import SEASONS, WEEKDAYS


def weekday(day: int) -> str:
    return WEEKDAYS[(day - 1) % 7]


def season(day: int) -> str:
    per = config.section("clock")["days_per_season"]
    return SEASONS[((day - 1) // per) % 4]


def day_of_season(day: int) -> int:
    per = config.section("clock")["days_per_season"]
    return (day - 1) % per + 1


def week(day: int) -> int:
    return (day - 1) // 7 + 1


def festival(day: int) -> Optional[dict]:
    for f in config.section("festivals"):
        if f["start"] <= day < f["start"] + f["length"]:
            return f
    return None


def upcoming_festival(day: int, within: int = 7) -> Optional[dict]:
    for f in config.section("festivals"):
        if 0 < f["start"] - day <= within:
            return f
    return None


def fmt_time(minute: int) -> str:
    m = int(minute) % 1440
    h, mm = divmod(m, 60)
    return f"{h:02d}:{mm:02d}"


def fmt_hour(hour: float) -> str:
    return fmt_time(int(round(hour * 60)))


def date_label(day: int) -> str:
    return f"{weekday(day)}, {season(day)} {day_of_season(day)}"


def roll_weather(rng: random.Random, day: int) -> str:
    s = season(day)
    table = config.section("weather")
    names = [n for n in table if table[n]["weights"][s] > 0]
    weights = [table[n]["weights"][s] for n in names]
    return rng.choices(names, weights=weights)[0]


def weather_ambience(w: str) -> float:
    return float(config.section("weather")[w]["ambience"])


def roll_climate(rng: random.Random) -> str:
    table = config.section("climates")
    names = list(table)
    return rng.choices(names, weights=[table[n]["weight"] for n in names])[0]


def daylight(minute: float, day: int) -> float:
    """0 = deep night, 1 = full day. Seasonal day length."""
    s = season(day)
    sunrise, sunset = {"Spring": (6.0, 19.5), "Summer": (5.25, 21.0),
                       "Autumn": (6.5, 18.75), "Winter": (7.5, 17.0)}[s]
    h = (minute / 60.0) % 24
    if sunrise + 1 <= h <= sunset - 1:
        return 1.0
    if h < sunrise - 1 or h > sunset + 1:
        return 0.0
    if h < sunrise + 1:
        return (h - (sunrise - 1)) / 2.0
    return ((sunset + 1) - h) / 2.0


def sun_times(day: int) -> tuple[float, float]:
    return {"Spring": (6.0, 19.5), "Summer": (5.25, 21.0),
            "Autumn": (6.5, 18.75), "Winter": (7.5, 17.0)}[season(day)]
