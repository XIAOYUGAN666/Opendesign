"""Canonical format facts shared by MinerU intake, normalization and capability export."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import BinaryIO, Literal
from zipfile import BadZipFile, ZipFile

import olefile  # type: ignore[import-untyped]
from pydantic import JsonValue

from src.modules.knowledge.retrieval.contracts import SourceLocation

FormatFamily = Literal["pdf", "image", "word", "slides", "spreadsheet", "html"]
ParserRoute = Literal["vlm", "MinerU-HTML"]
NativeLocationKind = Literal["page", "image", "document", "slide", "sheet", "web", "unknown"]
VisualCapability = Literal["page_and_region", "source_image", "provider_assets"]
Signature = Callable[[BinaryIO, bytes], bool]


@dataclass(frozen=True, slots=True)
class NativeItem:
    source_pointer: str
    location: SourceLocation
    kind: Literal["text", "table", "formula"]
    text: str
    details: dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class NativeSource:
    items: tuple[NativeItem, ...]
    gaps: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FormatCapability:
    extension: str
    mime_type: str
    family: FormatFamily
    signature: Signature

    @property
    def parser_route(self) -> ParserRoute:
        return "MinerU-HTML" if self.family == "html" else "vlm"

    @property
    def location_kind(self) -> NativeLocationKind:
        if self.extension in {".doc", ".ppt", ".xls"}:
            return "unknown"
        return _LOCATION_KINDS[self.family]

    @property
    def visual_capability(self) -> VisualCapability:
        if self.family == "pdf":
            return "page_and_region"
        return "source_image" if self.family == "image" else "provider_assets"


_LOCATION_KINDS: dict[FormatFamily, NativeLocationKind] = {
    "pdf": "page",
    "image": "image",
    "word": "document",
    "slides": "slide",
    "spreadsheet": "sheet",
    "html": "web",
}


def _prefix(*magic: bytes) -> Signature:
    return lambda _path, data: data.startswith(magic)


def _webp(_source: BinaryIO, data: bytes) -> bool:
    return data.startswith(b"RIFF") and data[8:12] == b"WEBP"


def _compound(*streams: str) -> Signature:
    def matches(source: BinaryIO, data: bytes) -> bool:
        if not data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
            return False
        try:
            with olefile.OleFileIO(source) as document:
                return any(document.exists(stream) for stream in streams)
        except (OSError, ValueError, IndexError):
            return False

    return matches


def _package(main_part: str) -> Signature:
    def matches(source: BinaryIO, data: bytes) -> bool:
        if not data.startswith(b"PK"):
            return False
        try:
            with ZipFile(source) as package:
                names = package.namelist()
                return (
                    len(names) <= 4096
                    and len(set(names)) == len(names)
                    and "[Content_Types].xml" in names
                    and main_part in names
                )
        except (OSError, BadZipFile):
            return False

    return matches


_HTML_MARKUP = re.compile(
    rb"<(?:!doctype\s+html|html|head|body|title|main|article|section|div|p|h[1-6]|table)"
    rb"(?:\s|/?>)",
    re.IGNORECASE,
)


def _html(_source: BinaryIO, data: bytes) -> bool:
    return b"\0" not in data and _HTML_MARKUP.search(data) is not None


_JPEG = _prefix(b"\xff\xd8\xff")
FORMATS = (
    FormatCapability(".pdf", "application/pdf", "pdf", _prefix(b"%PDF-")),
    FormatCapability(".png", "image/png", "image", _prefix(b"\x89PNG\r\n\x1a\n")),
    FormatCapability(".jpg", "image/jpeg", "image", _JPEG),
    FormatCapability(".jpeg", "image/jpeg", "image", _JPEG),
    FormatCapability(".jp2", "image/jp2", "image", _prefix(b"\0\0\0\x0cjP  \r\n\x87\n")),
    FormatCapability(".webp", "image/webp", "image", _webp),
    FormatCapability(".gif", "image/gif", "image", _prefix(b"GIF87a", b"GIF89a")),
    FormatCapability(".bmp", "image/bmp", "image", _prefix(b"BM")),
    FormatCapability(".doc", "application/msword", "word", _compound("WordDocument")),
    FormatCapability(
        ".docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "word",
        _package("word/document.xml"),
    ),
    FormatCapability(
        ".ppt",
        "application/vnd.ms-powerpoint",
        "slides",
        _compound("PowerPoint Document"),
    ),
    FormatCapability(
        ".pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "slides",
        _package("ppt/presentation.xml"),
    ),
    FormatCapability(
        ".xls", "application/vnd.ms-excel", "spreadsheet", _compound("Workbook", "Book")
    ),
    FormatCapability(
        ".xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "spreadsheet",
        _package("xl/workbook.xml"),
    ),
    FormatCapability(".html", "text/html", "html", _html),
    FormatCapability(".htm", "text/html", "html", _html),
)
_BY_EXTENSION = {capability.extension: capability for capability in FORMATS}
_BY_MIME = {capability.mime_type: capability for capability in reversed(FORMATS)}


def format_for_name(name: str) -> FormatCapability | None:
    return _BY_EXTENSION.get(PurePath(name).suffix.lower())


def format_for_mime(media_type: str) -> FormatCapability | None:
    return _BY_MIME.get(media_type)


def resolve_format(path: Path) -> FormatCapability | None:
    capability = format_for_name(path.name)
    if capability is None:
        return None
    with path.open("rb") as stream:
        prefix = stream.read(65_536)
        stream.seek(0)
        return capability if capability.signature(stream, prefix) else None
