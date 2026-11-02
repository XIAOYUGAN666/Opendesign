from __future__ import annotations

import importlib.util


def test_html_preview_removes_execution_and_external_requests():
    assert importlib.util.find_spec("src.modules.knowledge.previews") is not None, (
        "full-source preview owner is missing"
    )
    from src.modules.knowledge.previews import sanitize_preview_html

    html = sanitize_preview_html(
        '<h1>Title</h1><script>alert(1)</script><img src="https://external.invalid/a.png" onerror="alert(2)"><table><tr><td colspan="2">Full content</td></tr></table>',
        {},
    )
    assert "Title" in html and "Full content" in html and 'colspan="2"' in html
    assert "script" not in html and "onerror" not in html and "https:" not in html


def test_html_numeric_attributes_cannot_crash_on_unicode_or_unbounded_digits():
    from src.modules.knowledge.previews import sanitize_preview_html

    html = sanitize_preview_html(
        '<table><tr><td rowspan="²">one</td><td colspan="' + "9" * 5000 + '">two</td></tr></table>',
        {},
    )
    assert "one" in html and "two" in html
    assert "rowspan" not in html and "colspan" not in html
