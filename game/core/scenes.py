"""Scene scripts: a tiny interpreter for dialogue, choices and consequences.

A scene is a dict: {"id", "title", "location", "focus", "kind", "nodes"}.
Nodes are dicts:
    {"say": cid|"you", "expr": str, "text": str}
    {"narrate": str}
    {"choice": [option, ...], "prompt": str?}
        option: {"text", "tone"?, "if"?, "req"?, "effects"?, "then"?: [nodes]}
    {"effects": {...}}
    {"if": cond, "then": [nodes], "else": [nodes]}
    {"pick": [[nodes], [nodes], ...]}     -- one branch at random
The Game applies effects and evaluates conditions; this module only walks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional


# ---------------------------------------------------------------- authoring helpers

def S(who: str, expr: str, text: str, **kw: Any) -> dict:
    node = {"say": who, "expr": expr, "text": text}
    node.update(kw)
    return node


def N(text: str, **kw: Any) -> dict:
    node = {"narrate": text}
    node.update(kw)
    return node


def C(*options: dict, prompt: str = "") -> dict:
    return {"choice": list(options), "prompt": prompt}


def O(text: str, tone: str = "", then: Optional[list] = None, effects: Optional[dict] = None,
      cond: Optional[dict] = None, req: Optional[dict] = None, hint: str = "") -> dict:
    opt: dict[str, Any] = {"text": text, "then": then or []}
    if tone:
        opt["tone"] = tone
    if effects:
        opt["effects"] = effects
    if cond:
        opt["if"] = cond
    if req:
        opt["req"] = req
    if hint:
        opt["hint"] = hint
    return opt


def FX(**effects: Any) -> dict:
    return {"effects": effects}


def IF(cond: dict, then: list, otherwise: Optional[list] = None) -> dict:
    return {"if": cond, "then": then, "else": otherwise or []}


def PICK(*branches: list) -> dict:
    return {"pick": list(branches)}


def scene(sid: str, nodes: list, title: str = "", location: str = "", focus: str = "",
          kind: str = "event", music: str = "", **kw: Any) -> dict:
    sc = {"id": sid, "title": title, "location": location, "focus": focus, "kind": kind,
          "nodes": nodes, "music": music}
    sc.update(kw)
    return sc


# ---------------------------------------------------------------- runtime

@dataclass
class ChoiceView:
    text: str
    tone: str
    enabled: bool
    reason: str
    index: int
    hint: str = ""


@dataclass
class Beat:
    """One displayable step of a scene."""
    kind: str  # "say", "narrate", "choice"
    speaker: str = ""
    expr: str = "neutral"
    text: str = ""
    choices: list[ChoiceView] = field(default_factory=list)
    prompt: str = ""
    raw: Optional[dict] = None


class ScenePlayer:
    """Walks a scene. `host` must provide:
        check(cond: dict) -> bool
        explain(cond: dict) -> str
        apply_effects(effects: dict, focus: str) -> list[str]
        render_text(text: str) -> str
        apply_tone(focus: str, tone: str) -> list[str]
        rng (random.Random)
    """

    def __init__(self, host: Any, sc: dict) -> None:
        self.host = host
        self.scene = sc
        self.focus = sc.get("focus", "")
        self._stack: list[list[dict]] = [list(sc.get("nodes", []))]
        self._pending_choice: Optional[dict] = None
        self.log: list[str] = []
        self.finished = False
        self.on_effects: Optional[Callable[[list[str]], None]] = None
        self.last_effects: list[str] = []

    def _pop(self) -> Optional[dict]:
        while self._stack:
            frame = self._stack[-1]
            if frame:
                return frame.pop(0)
            self._stack.pop()
        return None

    def next(self) -> Optional[Beat]:
        if self._pending_choice is not None:
            raise RuntimeError("A choice is waiting; call choose() first.")
        while True:
            node = self._pop()
            if node is None:
                self.finished = True
                return None
            if "effects" in node and len(node) == 1:
                self._apply(node["effects"])
                continue
            if "if" in node and "then" in node and "say" not in node and "choice" not in node:
                branch = node["then"] if self.host.check(node["if"]) else node.get("else", [])
                self._stack.append(list(branch))
                continue
            if "pick" in node:
                branch = self.host.rng.choice(node["pick"])
                self._stack.append(list(branch))
                continue
            if "if" in node and not self.host.check(node["if"]):
                continue
            if "say" in node:
                text = self.host.render_text(node["text"])
                self.log.append(f"{node['say']}: {text}")
                if node.get("effects"):
                    self._apply(node["effects"])
                return Beat(kind="say", speaker=node["say"], expr=node.get("expr", "neutral"), text=text, raw=node)
            if "narrate" in node:
                text = self.host.render_text(node["narrate"])
                self.log.append(text)
                if node.get("effects"):
                    self._apply(node["effects"])
                return Beat(kind="narrate", text=text, raw=node)
            if "choice" in node:
                views = []
                for i, opt in enumerate(node["choice"]):
                    if "if" in opt and not self.host.check(opt["if"]):
                        continue
                    enabled, reason = True, ""
                    if "req" in opt and not self.host.check(opt["req"]):
                        enabled, reason = False, self.host.explain(opt["req"])
                    views.append(ChoiceView(text=self.host.render_text(opt["text"]), tone=opt.get("tone", ""),
                                            enabled=enabled, reason=reason, index=i, hint=opt.get("hint", "")))
                if not views:
                    continue
                if not any(v.enabled for v in views):
                    # Never soft-lock: enable the last option.
                    views[-1].enabled = True
                    views[-1].reason = ""
                self._pending_choice = node
                return Beat(kind="choice", choices=views, prompt=self.host.render_text(node.get("prompt", "")), raw=node)

    def choose(self, index: int) -> list[str]:
        node = self._pending_choice
        if node is None:
            raise RuntimeError("No choice pending.")
        opt = node["choice"][index]
        self._pending_choice = None
        self.log.append(f"> {opt['text']}")
        summary: list[str] = []
        if opt.get("tone") and self.focus:
            summary += self.host.apply_tone(self.focus, opt["tone"])
        if opt.get("effects"):
            summary += self.host.apply_effects(opt["effects"], self.focus)
        self.last_effects = summary
        if self.on_effects and summary:
            self.on_effects(summary)
        self._stack.append(list(opt.get("then", [])))
        return summary

    def _apply(self, effects: dict) -> None:
        summary = self.host.apply_effects(effects, self.focus)
        self.last_effects = summary
        if self.on_effects and summary:
            self.on_effects(summary)

    @property
    def waiting_for_choice(self) -> bool:
        return self._pending_choice is not None

    def auto_play(self, picker: Optional[Callable[[Beat], int]] = None, max_steps: int = 500) -> list[str]:
        """Runs to completion (for tests and bots). `picker` returns a ChoiceView index."""
        steps = 0
        while steps < max_steps:
            steps += 1
            beat = self.next()
            if beat is None:
                break
            if beat.kind == "choice":
                enabled = [c for c in beat.choices if c.enabled]
                pick = picker(beat) if picker else enabled[0].index
                self.choose(pick)
        return self.log
