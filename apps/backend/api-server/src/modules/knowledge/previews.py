"""Complete-source previews prepared before immutable publication."""

from __future__ import annotations

import html
import posixpath
from html.parser import HTMLParser
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit
from uuid import UUID

from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.modules.knowledge.artifacts.manifest import (
    ArtifactRecord,
    CanonicalManifest,
    _read_manifest,
)
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.management import asset_uuid
from src.modules.knowledge.schemas import KnowledgePreviewView

_ALLOWED = frozenset(
    [
        "html",
        "body",
        "div",
        "span",
        "p",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "br",
        "hr",
        "table",
        "thead",
        "tbody",
        "tfoot",
        "tr",
        "td",
        "th",
        "caption",
        "colgroup",
        "col",
        "ul",
        "ol",
        "li",
        "pre",
        "code",
        "blockquote",
        "strong",
        "em",
        "b",
        "i",
        "u",
        "s",
        "sub",
        "sup",
        "figure",
        "figcaption",
        "a",
        "dl",
        "dt",
        "dd",
    ]
)
_BLOCKED = frozenset(
    {"script", "style", "iframe", "object", "embed", "svg", "math", "template", "noscript"}
)
_VOID = frozenset({"br", "hr", "col"})


class _SafeHTML(HTMLParser):
    def __init__(self, assets: dict[str, UUID], parent: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.assets = assets
        self.parent = parent
        self.parts: list[str] = []
        self.blocked = 0
        self.missing_asset = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCKED:
            self.blocked += 1
            return
        if self.blocked:
            return
        values = dict(attrs)
        if tag == "img":
            source = values.get("src") or ""
            parsed = urlsplit(source)
            path = posixpath.normpath(posixpath.join(self.parent, unquote(parsed.path)))
            asset = (
                self.assets.get(path)
                if not parsed.scheme and not parsed.netloc and not parsed.query
                else None
            )
            if asset is None:
                self.missing_asset = True
                return
            self.parts.append(
                f'<img data-asset-id="{asset}" alt="{html.escape(values.get("alt") or "", quote=True)}">'
            )
        elif tag in _ALLOWED:
            safe = []
            for name in ("rowspan", "colspan", "start"):
                value = values.get(name)
                if (
                    value is not None
                    and value.isascii()
                    and value.isdecimal()
                    and len(value) <= 5
                    and 0 < int(value) <= 10000
                ):
                    safe.append(f' {name}="{value}"')
            self.parts.append(f"<{tag}{''.join(safe)}>")

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCKED:
            self.blocked = max(0, self.blocked - 1)
        elif not self.blocked and tag in _ALLOWED and tag not in _VOID:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.blocked:
            self.parts.append(html.escape(data))


def sanitize_preview_html(value: str, assets: dict[str, UUID], parent: str = "") -> str:
    parser = _SafeHTML(assets, parent)
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)


def prepare_preview_artifacts(
    store: ArtifactStore,
    ids: ArtifactIds,
    source_manifest_sha256: str,
    parsed_records: tuple[ArtifactRecord, ...],
) -> tuple[ArtifactRecord, ...]:
    sources = _read_manifest(store, ids, "artifacts.json", source_manifest_sha256)
    original = next(
        (record for record in sources if str(record.relative_path).startswith("source/original.")),
        None,
    )
    view = KnowledgePreviewView(
        status="unavailable", kind="none", reason="complete_preview_unavailable"
    )
    records: list[ArtifactRecord] = []
    if original is not None and original.media_type == "application/pdf":
        try:
            with store.open_verified(store.reference(ids, original)) as source:
                pages = len(PdfReader(source).pages)
            view = KnowledgePreviewView(
                status="ready",
                kind="pdf",
                asset_id=asset_uuid(ids.document_id, str(original.relative_path)),
                page_count=pages,
            )
        except (PdfReadError, ValueError):
            pass
    elif original is not None and original.media_type.startswith("image/"):
        if original.media_type in {
            "image/png",
            "image/jpeg",
            "image/gif",
            "image/bmp",
            "image/webp",
        }:
            view = KnowledgePreviewView(
                status="ready",
                kind="image",
                asset_id=asset_uuid(ids.document_id, str(original.relative_path)),
                page_count=1,
            )
        else:
            try:
                with (
                    store.open_verified(store.reference(ids, original)) as source,
                    Image.open(source) as image,
                ):
                    output = BytesIO()
                    image.save(output, format="PNG")
                    output.seek(0)
                    record = store.write_immutable(
                        ids, PurePosixPath("derived/source-preview.png"), output
                    )
                records.append(record)
                view = KnowledgePreviewView(
                    status="ready",
                    kind="image",
                    asset_id=asset_uuid(ids.document_id, str(record.relative_path)),
                    page_count=1,
                )
            except (UnidentifiedImageError, ValueError, Image.DecompressionBombError):
                pass
    else:
        complete = [record for record in parsed_records if record.relative_path.name == "main.html"]
        if len(complete) == 1:
            main = complete[0]
            assets = {
                str(record.relative_path): asset_uuid(ids.document_id, str(record.relative_path))
                for record in (*sources, *parsed_records)
                if record.media_type.startswith("image/")
            }
            try:
                with store.open_verified(store.reference(ids, main)) as source:
                    body = source.read().decode("utf-8-sig")
                parser = _SafeHTML(assets, str(main.relative_path.parent))
                parser.feed(body)
                parser.close()
                if not parser.missing_asset:
                    record = store.write_immutable(
                        ids,
                        PurePosixPath("derived/source-preview.html"),
                        BytesIO("".join(parser.parts).encode()),
                    )
                    records.append(record)
                    view = KnowledgePreviewView(
                        status="ready",
                        kind="html",
                        asset_id=asset_uuid(ids.document_id, str(record.relative_path)),
                    )
            except UnicodeError:
                pass
    records.append(
        store.write_immutable(
            ids, PurePosixPath("manifests/preview.json"), BytesIO(view.model_dump_json().encode())
        )
    )
    return tuple(records)


def prepare_preview(
    store: ArtifactStore, manifest: CanonicalManifest, source_mime_type: str
) -> KnowledgePreviewView:
    """Prepare a preview from the verified manifest and its scoped source reference."""
    from src.modules.knowledge.representation.canonical import _reference

    original = manifest.source
    if source_mime_type == "application/pdf":
        try:
            with store.open_verified(_reference(original)) as source:
                pages = len(PdfReader(source).pages)
            return KnowledgePreviewView(
                status="ready",
                kind="pdf",
                asset_id=asset_uuid(original.document_id, original.relative_path),
                page_count=pages,
            )
        except (PdfReadError, ValueError):
            pass
    elif source_mime_type in {"image/png", "image/jpeg", "image/gif", "image/bmp", "image/webp"}:
        return KnowledgePreviewView(
            status="ready",
            kind="image",
            asset_id=asset_uuid(original.document_id, original.relative_path),
            page_count=1,
        )
    return KnowledgePreviewView(
        status="unavailable", kind="none", reason="complete_preview_unavailable"
    )
