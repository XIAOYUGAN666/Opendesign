from __future__ import annotations

from lxml import etree, html  # type: ignore[import-untyped]


def _html_table(value: str) -> html.HtmlElement | None:
    try:
        tree = html.fragment_fromstring(
            value,
            create_parent=True,
            parser=html.HTMLParser(no_network=True, recover=False, huge_tree=False),
        )
    except (ValueError, etree.ParserError, etree.XMLSyntaxError):
        return None
    return next(tree.iterdescendants("table"), None)


def html_row_fragments(value: str) -> tuple[str, ...]:
    table = _html_table(value)
    if table is None:
        return ()
    headers = table.xpath("./thead/tr")
    rows = table.xpath("./tr | ./tbody/tr")
    if not headers and rows:
        headers, rows = rows[:1], rows[1:]
    if not rows:
        return ()

    def render(nodes: list[html.HtmlElement]) -> str:
        return "".join(html.tostring(node, encoding="unicode", with_tail=False) for node in nodes)

    header = render(headers)
    caption = render(table.xpath("./caption"))
    footer = render(table.xpath("./tfoot"))
    return tuple(
        f"<table>{caption}<thead>{header}</thead><tbody>{render([row])}</tbody>{footer}</table>"
        for row in rows
    )


def html_question_answer_rows(value: str) -> tuple[tuple[str, str], ...]:
    table = _html_table(value)
    if table is None:
        return ()
    headers = table.xpath("./thead/tr")
    rows = table.xpath("./tr | ./tbody/tr")
    if not headers:
        rows = rows[1:]
    pairs = []
    for row in rows:
        cells = [cell.text_content().strip() for cell in row.xpath("./th | ./td")]
        if len(cells) == 2 and all(cells):
            pairs.append((cells[0], cells[1]))
    return tuple(pairs)
