from __future__ import annotations

from pathlib import Path

from app.modules.knowledge.sources import (
    collect_provided_sources,
    parse_url_file,
    scan_knowledge_sources,
)


def test_parse_url_file_keeps_only_http_links(tmp_path: Path):
    url_file = tmp_path / "links.txt"
    url_file.write_text(
        "\n".join(
            [
                "https://mp.weixin.qq.com/s/example-a",
                "not a link",
                "http://example.com/page",
                "",
            ]
        ),
        encoding="utf-8",
    )

    links = parse_url_file(url_file)

    assert links == [
        "https://mp.weixin.qq.com/s/example-a",
        "http://example.com/page",
    ]


def test_scan_knowledge_sources_discovers_pdfs_and_registered_urls(tmp_path: Path):
    manual_dir = tmp_path / "软件使用手册"
    link_dir = tmp_path / "公众号文章等网页链接"
    manual_dir.mkdir()
    link_dir.mkdir()
    pdf_path = manual_dir / "RFEM6用户手册.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")
    (link_dir / "Dlubal软件公众号文章链接汇总.txt").write_text(
        "https://mp.weixin.qq.com/s/example-a\n",
        encoding="utf-8",
    )

    sources = scan_knowledge_sources(tmp_path)

    assert [source.type for source in sources] == ["pdf", "url"]
    assert sources[0].path_or_url == str(pdf_path)
    assert sources[0].category == "软件使用手册"
    assert sources[1].path_or_url == "https://mp.weixin.qq.com/s/example-a"
    assert sources[1].status == "registered"


def test_collect_provided_sources_accepts_user_pdf_paths_and_urls(tmp_path: Path):
    pdf_path = tmp_path / "用户上传-RFEM案例.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")

    sources = collect_provided_sources(
        [str(pdf_path), "https://docs.dlubal.com/example"],
        default_category="用户提供",
    )

    assert [source.type for source in sources] == ["pdf", "url"]
    assert sources[0].path_or_url == str(pdf_path)
    assert sources[0].category == "用户提供"
    assert sources[0].status == "provided"
    assert sources[1].title == "docs.dlubal.com/example"
    assert sources[1].status == "provided"
