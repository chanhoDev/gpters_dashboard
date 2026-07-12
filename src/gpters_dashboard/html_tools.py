from __future__ import annotations

from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from typing import Any, Iterable


@dataclass(slots=True)
class HtmlNode:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    parent: HtmlNode | None = None
    children: list[HtmlNode] = field(default_factory=list)
    text_parts: list[str] = field(default_factory=list)

    def add_child(self, child: HtmlNode) -> None:
        self.children.append(child)
        child.parent = self

    def text_content(self) -> str:
        parts: list[str] = []
        parts.extend(self.text_parts)
        for child in self.children:
            parts.append(child.text_content())
        return " ".join(part for part in (segment.strip() for segment in parts) if part)

    def class_list(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def get(self, name: str, default: str | None = None) -> str | None:
        return self.attrs.get(name, default)


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode("__root__")
        self.stack: list[HtmlNode] = [self.root]

    @property
    def current(self) -> HtmlNode:
        return self.stack[-1]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = HtmlNode(tag, {name: value or "" for name, value in attrs})
        self.current.add_child(node)
        self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = HtmlNode(tag, {name: value or "" for name, value in attrs})
        self.current.add_child(node)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        text = unescape(data)
        if text:
            self.current.text_parts.append(text)


def parse_html(html: str) -> HtmlNode:
    parser = _TreeBuilder()
    parser.feed(html)
    parser.close()
    return parser.root


def _split_selector(selector: str) -> list[str]:
    parts: list[str] = []
    buffer: list[str] = []
    depth = 0
    for char in selector.strip():
        if char == "[":
            depth += 1
        elif char == "]":
            depth = max(depth - 1, 0)
        if char.isspace() and depth == 0:
            if buffer:
                parts.append("".join(buffer))
                buffer = []
            continue
        buffer.append(char)
    if buffer:
        parts.append("".join(buffer))
    return parts


def _parse_token(token: str) -> tuple[str | None, list[str], dict[str, str]]:
    tag: str | None = None
    classes: list[str] = []
    attrs: dict[str, str] = {}
    i = 0
    current = []
    while i < len(token):
        char = token[i]
        if char == ".":
            if current and tag is None:
                tag = "".join(current)
            elif current:
                classes.append("".join(current))
            current = []
            i += 1
            while i < len(token) and token[i] not in ".[":
                current.append(token[i])
                i += 1
            classes.append("".join(current))
            current = []
            continue
        if char == "[":
            if current and tag is None:
                tag = "".join(current)
            current = []
            end = token.find("]", i)
            if end == -1:
                break
            content = token[i + 1:end]
            if "=" in content:
                name, value = content.split("=", 1)
                attrs[name.strip()] = value.strip().strip('"\'')
            else:
                attrs[content.strip()] = ""
            i = end + 1
            continue
        current.append(char)
        i += 1
    if current and tag is None:
        tag = "".join(current)
    return tag, [cls for cls in classes if cls], attrs


def _match_token(node: HtmlNode, token: str) -> bool:
    tag, classes, attrs = _parse_token(token)
    if tag and node.tag != tag:
        return False
    if classes and not set(classes).issubset(node.class_list()):
        return False
    for key, expected in attrs.items():
        actual = node.get(key)
        if expected == "":
            if actual is None:
                return False
        elif actual != expected:
            return False
    return True


def _descendants(node: HtmlNode) -> Iterable[HtmlNode]:
    for child in node.children:
        yield child
        yield from _descendants(child)


def find_all(root: HtmlNode, selector: str) -> list[HtmlNode]:
    tokens = _split_selector(selector)
    if not tokens:
        return []
    current = [root]
    for token in tokens:
        next_nodes: list[HtmlNode] = []
        for node in current:
            for candidate in _descendants(node):
                if _match_token(candidate, token):
                    next_nodes.append(candidate)
        current = next_nodes
        if not current:
            break
    return current


def first(root: HtmlNode, selector: str) -> HtmlNode | None:
    matches = find_all(root, selector)
    return matches[0] if matches else None


def node_text(node: HtmlNode | None) -> str:
    return node.text_content().strip() if node else ""


def attr(node: HtmlNode | None, name: str) -> str | None:
    return node.get(name) if node else None


def normalize_whitespace(text: str) -> str:
    return " ".join(text.split())
