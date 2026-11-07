"""Read source-native Office evidence without rendering or executing documents."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from datetime import date, datetime, time, timedelta
from io import BytesIO
from math import isfinite
from typing import Literal
from zipfile import ZipFile

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook  # type: ignore[import-untyped]
from openpyxl.workbook import Workbook  # type: ignore[import-untyped]
from pptx import Presentation
from pptx.shapes.autoshape import Shape
from pptx.shapes.base import BaseShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.group import GroupShape
from pydantic import JsonValue

from src.modules.knowledge.provider_policy import ARCHIVE_POLICY
from src.modules.knowledge.representation.formats import NativeItem, NativeSource
from src.modules.knowledge.retrieval.contracts import (
    DocumentLocation,
    SheetLocation,
    SlideLocation,
    SourceLocation,
    UnknownLocation,
)

OfficeFamily = Literal["word", "slides", "spreadsheet"]
_MAX_OBJECTS = 80_000
_MAX_WORKSHEET_POSITIONS = 2_000_000
_MAX_NATIVE_PART_BYTES = 64_000_000


def _validate_package(data: bytes) -> tuple[str, ...]:
    with ZipFile(BytesIO(data)) as package:
        entries = package.infolist()
        names = tuple(entry.filename for entry in entries)
        if (
            len(entries) > ARCHIVE_POLICY.max_entries
            or len(set(names)) != len(entries)
            or sum(entry.file_size for entry in entries) > ARCHIVE_POLICY.max_total_expanded_bytes
            or any(
                entry.flag_bits & 1
                or entry.file_size > _MAX_NATIVE_PART_BYTES
                or entry.file_size
                > ARCHIVE_POLICY.max_compression_ratio * max(1, entry.compress_size)
                for entry in entries
            )
        ):
            raise ValueError("Office package exceeds safe decoding limits")
        return names


def read_office_source(data: bytes, *, family: OfficeFamily) -> NativeSource:
    names = _validate_package(data)
    if family == "word":
        return _word(data, names)
    if family == "slides":
        return _slides(data)
    return _spreadsheet(data)


def _table_item(
    pointer: str,
    location: SourceLocation,
    rows: Sequence[Sequence[str]],
    **details: JsonValue,
) -> NativeItem:
    details["rows"] = [list(row) for row in rows]
    return NativeItem(
        pointer, location, "table", "\n".join("\t".join(row) for row in rows), details
    )


def _word(data: bytes, names: tuple[str, ...]) -> NativeSource:
    document = Document(BytesIO(data))
    items: list[NativeItem] = []
    gaps: set[str] = set()
    paragraphs = tables = 0
    if any(
        name.startswith(("word/header", "word/footer", "word/footnotes", "word/endnotes"))
        for name in names
    ):
        gaps.add("word_secondary_parts")
    for element in document.iter_inner_content():
        if len(items) >= _MAX_OBJECTS:
            gaps.add("native_object_limit")
            break
        if isinstance(element, Paragraph):
            paragraphs += 1
            if element.text.strip():
                items.append(
                    NativeItem(
                        f"word/document.xml#paragraph/{paragraphs}",
                        DocumentLocation(kind="document", paragraph=paragraphs),
                        "text",
                        element.text,
                        {},
                    )
                )
        elif isinstance(element, Table):
            tables += 1
            if any(cell.tables for row in element.rows for cell in row.cells):
                gaps.add("word_nested_tables")
            rows = [
                [""] * row.grid_cols_before
                + [cell.text for cell in row.cells]
                + [""] * row.grid_cols_after
                for row in element.rows
            ]
            items.append(
                _table_item(
                    f"word/document.xml#table/{tables}",
                    UnknownLocation(kind="unknown"),
                    rows,
                    table_number=tables,
                )
            )
    return NativeSource(tuple(items), tuple(sorted(gaps)))


def _shapes(shapes: Iterable[BaseShape]) -> Iterator[BaseShape]:
    for shape in shapes:
        if isinstance(shape, GroupShape):
            yield from _shapes(shape.shapes)
        else:
            yield shape


def _slides(data: bytes) -> NativeSource:
    presentation = Presentation(BytesIO(data))
    items: list[NativeItem] = []
    gaps: set[str] = set()
    for number, slide in enumerate(presentation.slides, 1):
        for shape in _shapes(slide.shapes):
            if len(items) >= _MAX_OBJECTS:
                return NativeSource(tuple(items), (*sorted(gaps), "native_object_limit"))
            pointer = f"slide/{number}/object/{shape.shape_id}"
            location = SlideLocation(
                kind="slide", slide_number=number, object_id=str(shape.shape_id)
            )
            if isinstance(shape, GraphicFrame) and shape.has_table:
                rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
                items.append(_table_item(pointer, location, rows))
            elif isinstance(shape, Shape) and shape.has_text_frame:
                if shape.text.strip():
                    items.append(NativeItem(pointer, location, "text", shape.text, {}))
            else:
                gaps.add("slide_non_text_objects")
        if slide.has_notes_slide:
            notes = slide.notes_slide
            frame, placeholder = notes.notes_text_frame, notes.notes_placeholder
            if frame is not None and placeholder is not None and frame.text.strip():
                object_id = f"notes:{placeholder.shape_id}"
                items.append(
                    NativeItem(
                        f"slide/{number}/{object_id}",
                        SlideLocation(kind="slide", slide_number=number, object_id=object_id),
                        "text",
                        frame.text,
                        {"role": "speaker_notes"},
                    )
                )
    return NativeSource(tuple(items), tuple(sorted(gaps)))


def _spreadsheet(data: bytes) -> NativeSource:
    workbook = load_workbook(BytesIO(data), read_only=True, keep_links=False)
    try:
        cached = load_workbook(BytesIO(data), read_only=True, keep_links=False, data_only=True)
        try:
            return _spreadsheet_cells(workbook, cached)
        finally:
            cached.close()
    finally:
        workbook.close()


def _cell_value(value: object) -> JsonValue:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if isfinite(value) else None
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    return str(value) if isinstance(value, timedelta) else None


def _spreadsheet_cells(workbook: Workbook, cached: Workbook) -> NativeSource:
    items: list[NativeItem] = []
    gaps: set[str] = set()
    remaining = _MAX_WORKSHEET_POSITIONS
    for sheet in workbook.worksheets:
        if remaining <= 0 or len(items) >= _MAX_OBJECTS:
            gaps.add("native_object_limit")
            break
        columns = min(sheet.max_column or 1024, 1024, remaining)
        rows = min(sheet.max_row or 100_000, remaining // columns)
        if (
            sheet.max_column is None
            or sheet.max_column > columns
            or sheet.max_row is None
            or sheet.max_row > rows
        ):
            gaps.add("spreadsheet_range_limit")
        remaining -= rows * columns
        source_rows = sheet.iter_rows(max_row=rows, max_col=columns)
        cached_rows = cached[sheet.title].iter_rows(max_row=rows, max_col=columns, values_only=True)
        for source_row, cached_row in zip(source_rows, cached_rows, strict=True):
            for cell, saved in zip(source_row, cached_row, strict=True):
                if len(items) >= _MAX_OBJECTS:
                    return NativeSource(tuple(items), (*sorted(gaps), "native_object_limit"))
                if cell.value is None:
                    continue
                formula = cell.data_type == "f"
                value = _cell_value(cell.value)
                if value is None:
                    gaps.add("spreadsheet_unsupported_cell")
                    continue
                details: dict[str, JsonValue] = (
                    {"cached_value": _cell_value(saved)} if formula else {"value": value}
                )
                if formula and saved is None:
                    gaps.add("spreadsheet_formula_cache_unavailable")
                items.append(
                    NativeItem(
                        f"sheet/{sheet.title}/{cell.coordinate}",
                        SheetLocation(
                            kind="sheet", sheet_name=sheet.title, cell_range=cell.coordinate
                        ),
                        "formula" if formula else "text",
                        str(value),
                        details,
                    )
                )
    return NativeSource(tuple(items), tuple(sorted(gaps)))
