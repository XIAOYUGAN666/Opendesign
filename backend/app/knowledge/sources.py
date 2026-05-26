from __future__ import annotations

import hashlib
from pathlib import Path

from app.knowledge.models import KnowledgeSource


def _stable_id(kind: str, value: str) -> str:
    digest = hashlib.sha256(f"{kind}:{value}".encode("utf-8")).hexdigest()
    return digest[:24]


def _file_content_hash(path: Path) -> str:
    stat = path.stat()
    raw = f"{path.resolve()}:{stat.st_size}:{stat.st_mtime_ns}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _category_for(root: Path, path: Path) -> str:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return "root"
    return relative.parts[0] if len(relative.parts) > 1 else "root"


def parse_url_file(path: Path) -> list[str]:
    links: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith(("http://", "https://")):
            links.append(line)
    return links


def scan_knowledge_sources(root: str | Path) -> list[KnowledgeSource]:
    root_path = Path(root)
    if not root_path.exists():
        return []

    sources: list[KnowledgeSource] = []
    for pdf_path in sorted(root_path.rglob("*.pdf"), key=lambda item: str(item).lower()):
        resolved = str(pdf_path)
        sources.append(
            KnowledgeSource(
                id=_stable_id("pdf", resolved),
                type="pdf",
                path_or_url=resolved,
                title=pdf_path.stem,
                category=_category_for(root_path, pdf_path),
                status="discovered",
                content_hash=_file_content_hash(pdf_path),
            )
        )

    for txt_path in sorted(root_path.rglob("*.txt"), key=lambda item: str(item).lower()):
        for index, url in enumerate(parse_url_file(txt_path)):
            sources.append(
                KnowledgeSource(
                    id=_stable_id("url", url),
                    type="url",
                    path_or_url=url,
                    title=f"{txt_path.stem} #{index + 1}",
                    category=_category_for(root_path, txt_path),
                    status="registered",
                    content_hash=_stable_id("url-content", url),
                )
            )

    return sources
