from __future__ import annotations

from pathlib import Path
import urllib.request

from bs4 import BeautifulSoup
from langchain_core.documents import Document

from app.modules.knowledge.ingestion.parsers.base import merge_metadata


class UrlParser:
    def parse(self, source: str | Path, *, metadata: dict[str, object]) -> list[Document]:
        url = str(source)
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "OpenDesign-KnowledgeBot/1.0"},
        )
        with urllib.request.urlopen(request, timeout=15) as response:
            html = response.read()
        soup = BeautifulSoup(html, "html.parser")
        for element in soup(["script", "style", "noscript"]):
            element.decompose()
        title = soup.title.get_text(" ", strip=True) if soup.title else url
        body = soup.body or soup
        text = body.get_text("\n", strip=True)
        merged = merge_metadata(metadata, source=url, title=title)
        merged["url"] = url
        return [Document(page_content=text, metadata=merged)]
