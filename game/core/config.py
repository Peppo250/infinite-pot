"""Loads game/data/balance.json and offers typed lookups."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


@lru_cache(maxsize=1)
def balance() -> dict[str, Any]:
    with open(os.path.join(DATA_DIR, "balance.json"), "r", encoding="utf-8") as fh:
        return json.load(fh)


def section(name: str) -> Any:
    return balance()[name]


def tier(level: int) -> dict[str, Any]:
    tiers = balance()["tiers"]
    return tiers[max(0, min(level, len(tiers) - 1))]


def max_tier() -> int:
    return len(balance()["tiers"]) - 1


@lru_cache(maxsize=None)
def _index(section_name: str) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in balance()[section_name]}


def upgrade(uid: str) -> dict[str, Any]:
    return _index("upgrades")[uid]


def furniture(fid: str) -> dict[str, Any]:
    return _index("furniture")[fid]


def gift(gid: str) -> dict[str, Any]:
    return _index("gifts")[gid]


def decor(did: str) -> dict[str, Any]:
    return _index("decor")[did]


def decor_list() -> list[dict[str, Any]]:
    return balance()["decor"]


def upgrades() -> list[dict[str, Any]]:
    return balance()["upgrades"]


def furniture_list() -> list[dict[str, Any]]:
    return balance()["furniture"]


def gifts() -> list[dict[str, Any]]:
    return balance()["gifts"]
