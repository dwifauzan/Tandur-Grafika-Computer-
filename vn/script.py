"""Parser for the .vn dialogue script format.

    # comment
    label start
    bg dawn                         # backdrop sprite "bg_dawn" ("bg none" clears it)
    show wira at=right expr=happy   # slots: left | center | right
    wira: Halo, {player_name}!      # speaker: text      ({var} interpolates game state)
    wira(worried): Hmm...           # speaker(expression): text
    : Narration without a speaker.  # (or "narrator: ...")
    set met_wira = true             # =, +=, -=
    if met_wira goto again          # conditions: flag | not flag | var >= 3 | a and b | a or b
    menu
    * Ask about the farm -> farm
    * Leave -> bye if met_wira
    emit give_item turnip_seed 5    # forwarded to the game's EventBus
    wait 0.5
    run other_script [label]        # continue in another script (no return)
    goto label
    hide wira
    end

The parser only builds data; nothing here touches graphics, so it is easy to test.
"""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field


class VNSyntaxError(Exception):
    pass


@dataclass
class Node:
    op: str
    line: int
    args: dict = field(default_factory=dict)


@dataclass
class Script:
    name: str
    nodes: list
    labels: dict


KEYWORDS = {"label", "show", "hide", "bg", "goto", "set", "if", "menu", "emit", "wait", "end", "run"}
_SAY = re.compile(r"^([A-Za-z_]\w*)?(?:\((\w+)\))?\s*:\s*(.*)$")
_SET = re.compile(r"^(\w+)\s*(=|\+=|-=)\s*(.+)$")
_CLAUSE = re.compile(r"^(not\s+)?(\w+)(?:\s*(==|!=|>=|<=|>|<)\s*(.+))?$")


def parse_value(token: str):
    token = token.strip()
    low = token.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        return token[1:-1]
    try:
        return int(token)
    except ValueError:
        pass
    try:
        return float(token)
    except ValueError:
        return token


def parse_condition(expr: str):
    """-> list of OR-groups, each a list of AND-clauses (negated, name, op, value)."""
    groups = []
    for or_part in re.split(r"\s+or\s+", expr.strip()):
        clauses = []
        for and_part in re.split(r"\s+and\s+", or_part):
            m = _CLAUSE.match(and_part.strip())
            if not m:
                raise VNSyntaxError(f"bad condition: {expr!r}")
            neg, name, op, value = m.groups()
            clauses.append((bool(neg), name, op, parse_value(value) if value is not None else None))
        groups.append(clauses)
    return groups


def evaluate(condition, get) -> bool:
    """Evaluate a parsed condition. `get(name)` returns the current value (False if unset)."""
    def clause_true(neg, name, op, value):
        current = get(name)
        if op is None:
            result = bool(current)
        else:
            try:
                result = {"==": current == value, "!=": current != value, ">=": current >= value,
                          "<=": current <= value, ">": current > value, "<": current < value}[op]
            except TypeError:
                result = False
        return result != neg

    return any(all(clause_true(*c) for c in group) for group in condition)


def parse(text: str, name: str = "<script>") -> Script:
    nodes: list[Node] = []
    labels: dict[str, int] = {}
    lines = text.splitlines()
    i = 0

    def err(lineno, msg):
        return VNSyntaxError(f"{name}:{lineno}: {msg}")

    while i < len(lines):
        lineno = i + 1
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        head, _, rest = line.partition(" ")
        rest = rest.strip()

        if head in KEYWORDS:
            if head == "label":
                if not rest:
                    raise err(lineno, "label needs a name")
                if rest in labels:
                    raise err(lineno, f"duplicate label {rest!r}")
                labels[rest] = len(nodes)
            elif head == "show":
                parts = rest.split()
                if not parts:
                    raise err(lineno, "show needs a character id")
                kv = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
                nodes.append(Node("show", lineno, {"char": parts[0], "slot": kv.get("at", "center"),
                                                   "expr": kv.get("expr", "neutral")}))
            elif head == "hide":
                nodes.append(Node("hide", lineno, {"char": rest}))
            elif head == "bg":
                nodes.append(Node("bg", lineno, {"name": None if rest in ("none", "") else rest}))
            elif head == "goto":
                nodes.append(Node("goto", lineno, {"label": rest}))
            elif head == "set":
                m = _SET.match(rest)
                if not m:
                    raise err(lineno, "expected: set name = value")
                nodes.append(Node("set", lineno, {"name": m.group(1), "op": m.group(2), "value": parse_value(m.group(3))}))
            elif head == "if":
                cond_text, sep, label = rest.rpartition(" goto ")
                if not sep:
                    raise err(lineno, "expected: if <condition> goto <label>")
                nodes.append(Node("if", lineno, {"cond": parse_condition(cond_text), "label": label.strip()}))
            elif head == "menu":
                options = []
                while i < len(lines):
                    nxt = lines[i].strip()
                    if not nxt or nxt.startswith("#"):
                        i += 1
                        continue
                    if not nxt.startswith("*"):
                        break
                    opt_line = i + 1
                    i += 1
                    body = nxt[1:].strip()
                    text_part, sep, target = body.rpartition(" -> ")
                    if not sep:
                        raise err(opt_line, "menu option must look like: * text -> label [if cond]")
                    cond = None
                    label = target.strip()
                    if " if " in target:
                        label, _, cond_text = target.partition(" if ")
                        label, cond = label.strip(), parse_condition(cond_text)
                    options.append({"text": text_part.strip(), "label": label, "cond": cond, "line": opt_line})
                if not options:
                    raise err(lineno, "menu has no options")
                nodes.append(Node("menu", lineno, {"options": options}))
            elif head == "emit":
                try:
                    tokens = shlex.split(rest)
                except ValueError as exc:
                    raise err(lineno, str(exc)) from None
                if not tokens:
                    raise err(lineno, "emit needs an event name")
                nodes.append(Node("emit", lineno, {"name": tokens[0], "args": [parse_value(t) for t in tokens[1:]]}))
            elif head == "wait":
                try:
                    nodes.append(Node("wait", lineno, {"seconds": float(rest)}))
                except ValueError:
                    raise err(lineno, "wait needs a number of seconds") from None
            elif head == "end":
                nodes.append(Node("end", lineno))
            elif head == "run":
                parts = rest.split()
                if not parts:
                    raise err(lineno, "run needs a script name")
                nodes.append(Node("run", lineno, {"script": parts[0], "label": parts[1] if len(parts) > 1 else "start"}))
            continue

        m = _SAY.match(line)
        if not m:
            raise err(lineno, f"cannot understand: {line!r}")
        speaker, expr, text_part = m.groups()
        if speaker == "narrator":
            speaker = None
        nodes.append(Node("say", lineno, {"speaker": speaker, "expr": expr, "text": text_part.replace("\\n", "\n")}))

    script = Script(name, nodes, labels)
    _check_labels(script)
    return script


def _check_labels(script: Script) -> None:
    for node in script.nodes:
        targets = []
        if node.op in ("goto", "if"):
            targets = [node.args["label"]]
        elif node.op == "menu":
            targets = [o["label"] for o in node.args["options"]]
        for t in targets:
            if t not in script.labels:
                raise VNSyntaxError(f"{script.name}:{node.line}: unknown label {t!r}")
