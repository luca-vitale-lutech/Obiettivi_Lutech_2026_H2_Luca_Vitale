"""Parser CSS minimale (sufficiente per HTML email): regole, at-rule e dichiarazioni."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

BLOCK_AT_RULES = {"media", "supports", "keyframes", "-webkit-keyframes", "layer", "container"}


@dataclass
class Decl:
    prop: str
    value: str
    important: bool = False


@dataclass
class Rule:
    prelude: str                       # selettore oppure "@media ..." / "@font-face"
    decls: list = field(default_factory=list)
    children: list = field(default_factory=list)
    block: bool = True                 # False per at-rule su una riga (@import ...;)

    @property
    def at_name(self) -> str:
        if not self.prelude.startswith("@"):
            return ""
        return re.match(r"@([\w-]+)", self.prelude).group(1).lower()


_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def strip_comments(text: str) -> str:
    return _COMMENT.sub("", text)


def _scan(text: str, start: int, stops: str):
    """Avanza da start fino al primo carattere in stops fuori da stringhe e parentesi."""
    depth, quote, i = 0, "", start
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and c in stops:
            return i
        i += 1
    return -1


def parse_decls(body: str) -> list:
    decls, pos = [], 0
    body = strip_comments(body)
    while pos < len(body):
        end = _scan(body, pos, ";")
        chunk = body[pos:] if end == -1 else body[pos:end]
        pos = len(body) if end == -1 else end + 1
        if ":" not in chunk:
            continue
        prop, value = chunk.split(":", 1)
        prop, value = prop.strip().lower(), value.strip()
        if not prop:
            continue
        important = bool(re.search(r"!\s*important\s*$", value, re.I))
        if important:
            value = re.sub(r"\s*!\s*important\s*$", "", value, flags=re.I)
        decls.append(Decl(prop, value, important))
    return decls


def parse_css(text: str) -> list:
    text = strip_comments(text)
    rules, pos = [], 0
    while pos < len(text):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            break
        end = _scan(text, pos, "{;")
        if end == -1:
            break
        prelude = text[pos:end].strip()
        if text[end] == ";":
            if prelude:
                rules.append(Rule(prelude, block=False))
            pos = end + 1
            continue
        close = _scan_block_end(text, end)
        body = text[end + 1:close]
        pos = close + 1
        rule = Rule(prelude)
        name = rule.at_name
        if name in BLOCK_AT_RULES:
            rule.children = parse_css(body)
        else:
            rule.decls = parse_decls(body)
        rules.append(rule)
    return rules


def _scan_block_end(text: str, open_idx: int) -> int:
    depth, quote, i = 0, "", open_idx
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(text) - 1


def walk_rules(rules, parent_at: str = ""):
    """Genera (regola, at-rule contenitore) per tutte le regole, anche annidate."""
    for rule in rules:
        yield rule, parent_at
        if rule.children:
            yield from walk_rules(rule.children, rule.prelude)


def serialize_decls(decls) -> str:
    return ";".join(f"{d.prop}:{d.value}{' !important' if d.important else ''}" for d in decls)


def serialize(rules) -> str:
    out = []
    for r in rules:
        if not r.block:
            out.append(f"{r.prelude};")
        elif r.children:
            out.append(f"{r.prelude}{{{serialize(r.children)}}}")
        else:
            out.append(f"{r.prelude}{{{serialize_decls(r.decls)}}}")
    return "\n".join(out)
