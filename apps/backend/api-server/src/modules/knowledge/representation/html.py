"""Inventory source HTML anchors using a parser that cannot fetch external content."""

from __future__ import annotations

from collections import Counter

from lxml import etree, html  # type: ignore[import-untyped]

from src.modules.knowledge.representation.formats import NativeItem, NativeSource
from src.modules.knowledge.retrieval.contracts import WebLocation

_BLOCKS = frozenset(
    {
        "article",
        "aside",
        "blockquote",
        "body",
        "caption",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "head",
        "header",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "title",
        "tr",
        "ul",
    }
)
_ACTIVE = frozenset({"embed", "iframe", "noscript", "object", "script", "style", "template"})
_MAX_ITEMS = 80_000


def read_html_source(data: bytes) -> NativeSource:
    # Declared non-UTF encodings are handled by libxml. Undeclared valid UTF-8
    # must not use its legacy single-byte default.
    try:
        data.decode("utf-8-sig")
        encoding = "utf-8"
    except UnicodeDecodeError:
        encoding = None
    parser = html.HTMLParser(encoding=encoding, no_network=True, recover=True, huge_tree=False)
    try:
        document = html.document_fromstring(data, parser=parser)
    except (ValueError, etree.ParserError, etree.XMLSyntaxError):
        return NativeSource((), ("html_source_unreadable",))
    gaps: set[str] = set()
    identifiers = Counter(node.get("id") for node in document.iter() if node.get("id"))
    for node in tuple(document.iterdescendants()):
        if node.tag == "img":
            gaps.add("html_unresolved_image")
        if isinstance(node.tag, str) and (
            node.tag in _ACTIVE
            or node.get("hidden") is not None
            or node.get("aria-hidden", "").lower() == "true"
        ):
            node.drop_tree()
    if any(error.level_name in {"ERROR", "FATAL"} for error in parser.error_log):
        gaps.add("html_recovered_markup")

    items: list[NativeItem] = []

    def emit(parts: list[str], anchor: str | None, tag: str) -> None:
        value = "".join(parts).strip()
        parts.clear()
        if not value:
            return
        if len(items) >= _MAX_ITEMS:
            gaps.add("native_object_limit")
            return
        items.append(
            NativeItem(
                f"html/text/{len(items) + 1}",
                WebLocation(kind="web", fragment=anchor),
                "text",
                value,
                {"element": tag},
            )
        )

    def visit(node: html.HtmlElement, anchor: str | None) -> None:
        tag = str(node.tag)
        identifier = node.get("id")
        if identifier:
            anchor = (
                identifier
                if identifiers[identifier] == 1
                and len(identifier) <= 255
                and not any(char.isspace() or ord(char) < 32 for char in identifier)
                else None
            )
        parts = [node.text or ""]
        for child in node.iterchildren():
            if child.tag in _BLOCKS or child.get("id"):
                emit(parts, anchor, tag)
                visit(child, anchor)
            elif isinstance(child.tag, str):
                parts.append("\n" if child.tag == "br" else child.text_content())
            parts.append(child.tail or "")
        emit(parts, anchor, tag)

    visit(document, None)
    return NativeSource(tuple(items), tuple(sorted(gaps)))
