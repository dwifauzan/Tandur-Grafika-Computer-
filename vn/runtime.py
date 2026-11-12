"""VNRuntime: executes a parsed Script. Pure logic - no graphics, no input, no GL.

The presenter (vn.scene.VNScene) reads this object's public state each frame and calls
advance() / choose() in response to the player. Another presenter (tests, a backlog, an
auto-play bot) could drive the very same runtime.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from vn.script import evaluate

_INTERP = re.compile(r"\{(\w+)\}")
MAX_STEPS = 5000   # guards against `goto` loops that never reach a say/menu


@dataclass
class Actor:
    slot: str
    expr: str = "neutral"


@dataclass
class Choice:
    text: str
    label: str


class VNRuntime:
    def __init__(self, script, state, loader=None, emit=None):
        self.script = script
        self.state = state
        self.loader = loader      # name -> Script, for `run`
        self._emit = emit or (lambda name, *args: None)

        self.mode = "idle"        # idle | say | choice | wait | done
        self.speaker = None
        self.expr = None
        self.text = ""
        self.line_id = 0          # increments on every new line (presenters reset typewriters on change)
        self.choices: list[Choice] = []
        self.actors: dict[str, Actor] = {}
        self.bg = None
        self.history: list[tuple] = []   # (speaker, text) - ready for a backlog UI
        self._pc = 0
        self._timer = 0.0

    # -- control -----------------------------------------------------------------
    def start(self, label="start"):
        self._pc = self.script.labels.get(label, 0) if self.script.labels else 0
        if label != "start" and label not in self.script.labels:
            raise KeyError(f"{self.script.name}: unknown label {label!r}")
        self._run()

    @property
    def finished(self) -> bool:
        return self.mode == "done"

    def advance(self):
        if self.mode == "say":
            self._run()

    def choose(self, index: int):
        if self.mode == "choice" and 0 <= index < len(self.choices):
            self._pc = self.script.labels[self.choices[index].label]
            self._run()

    def update(self, dt: float):
        if self.mode == "wait":
            self._timer -= dt
            if self._timer <= 0:
                self._run()

    # -- interpreter ---------------------------------------------------------------
    def _truthy(self, cond) -> bool:
        return cond is None or evaluate(cond, self.state.get)

    def _interpolate(self, text: str) -> str:
        return _INTERP.sub(lambda m: str(self.state.get(m.group(1), m.group(0))), text)

    def _run(self):
        nodes, labels = self.script.nodes, self.script.labels
        for _ in range(MAX_STEPS):
            if self._pc >= len(nodes):
                self.mode = "done"
                return
            node = nodes[self._pc]
            self._pc += 1
            a, op = node.args, node.op

            if op == "say":
                self.speaker, self.expr = a["speaker"], a["expr"]
                self.text = self._interpolate(a["text"])
                if self.speaker in self.actors and self.expr:
                    self.actors[self.speaker].expr = self.expr
                self.line_id += 1
                self.history.append((self.speaker, self.text))
                self.mode = "say"
                return
            if op == "show":
                self.actors[a["char"]] = Actor(a["slot"], a["expr"])
            elif op == "hide":
                self.actors.pop(a["char"], None)
            elif op == "bg":
                self.bg = a["name"]
            elif op == "goto":
                self._pc = labels[a["label"]]
            elif op == "set":
                current = self.state.get(a["name"], 0)
                if a["op"] == "=":
                    self.state.set(a["name"], a["value"])
                elif a["op"] == "+=":
                    self.state.set(a["name"], (current or 0) + a["value"])
                else:
                    self.state.set(a["name"], (current or 0) - a["value"])
            elif op == "if":
                if evaluate(a["cond"], self.state.get):
                    self._pc = labels[a["label"]]
            elif op == "menu":
                self.choices = [Choice(self._interpolate(o["text"]), o["label"])
                                for o in a["options"] if self._truthy(o["cond"])]
                if self.choices:
                    self.mode = "choice"
                    return
            elif op == "emit":
                self._emit(a["name"], *a["args"])
            elif op == "wait":
                self._timer = a["seconds"]
                self.mode = "wait"
                return
            elif op == "end":
                self.mode = "done"
                return
            elif op == "run":
                if self.loader is None:
                    raise RuntimeError("`run` needs a script loader")
                self.script = self.loader(a["script"])
                nodes, labels = self.script.nodes, self.script.labels
                self._pc = labels[a["label"]] if a["label"] in labels else 0
        raise RuntimeError(f"{self.script.name}: more than {MAX_STEPS} steps without a say/menu (infinite loop?)")
