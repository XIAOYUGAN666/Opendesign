"""Run numerical calculations in an isolated V8 context using verified inputs."""

import asyncio
import hashlib
import json
import math
import re
import unicodedata
from collections.abc import Iterator
from decimal import Decimal
from html import unescape

from langchain.tools import ToolRuntime, tool
from py_mini_racer import JSEvalException, MiniRacer
from pydantic import Field, FiniteFloat

from app.agent.params.subagents.knowledge_researcher.schemas import (
    EvidenceContract, EvidenceId, Identifier,
)
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun


class CalculatedInput(EvidenceContract):
    name: Identifier
    value: FiniteFloat
    unit: str = Field(max_length=40)
    evidence_id: EvidenceId


_NUMBER = re.compile(r"(?<![\d.])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?![\d.])")
_TABLE = re.compile(r"<table\b[^>]*>(.*?)</table\s*>", re.I | re.S)
_ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr\s*>", re.I | re.S)
_CELL = re.compile(r"<(td|th)\b([^>]*)>(.*?)</\1\s*>", re.I | re.S)
_SPAN = re.compile(r"\b(rowspan|colspan)\s*=\s*(?:\"(\d+)\"|'(\d+)'|(\d+))", re.I)
_CAPTION = re.compile(r"<caption\b[^>]*>(.*?)</caption\s*>", re.I | re.S)


def _unit_text(text: str) -> str:
    return re.sub(r"\\[a-zA-Z]+|[{}$^\s]", "", unicodedata.normalize("NFKC", text))


def _unit_label(text: str, unit: str) -> bool:
    label = _unit_text(text)
    return label == unit or f"({unit})" in label or f"[{unit}]" in label


def _cell_number(text: str) -> Decimal | None:
    value = unicodedata.normalize("NFKC", text).lstrip("≤≥<>=≦≧").strip()
    return Decimal(value.replace(",", "")) if _NUMBER.fullmatch(value) else None


def _table_grid(table: str) -> list[list[str]]:
    raw_rows = _ROW.findall(table)
    grid: list[dict[int, str]] = [{} for _ in raw_rows]
    for index, raw_row in enumerate(raw_rows):
        column = 0
        for _, attrs, html in _CELL.findall(raw_row):
            while column in grid[index]:
                column += 1
            spans = {name.lower(): digits for name, a, b, c in _SPAN.findall(attrs) if (digits := a or b or c)}
            if any(len(value) > 3 for value in spans.values()):
                return []
            height, width = int(spans.get("rowspan", "1")), int(spans.get("colspan", "1"))
            if not (0 < height <= len(grid) - index and 0 < width <= 64 and column + width <= 128):
                return []
            value = unescape(re.sub(r"<[^>]+>", "", html)).strip()
            for row in grid[index:index + height]:
                for position in range(column, column + width):
                    if position in row:
                        return []
                    row[position] = value
            column += width
    columns = range(len(grid[0])) if grid else range(0)
    expected = set(columns)
    if not expected or any(row.keys() != expected for row in grid):
        return []
    return [[row[index] for index in columns] for row in grid]


def table_value_rows(text: str, value: int | float, unit: str | None) -> Iterator[tuple[int, int]]:
    """Yield verbatim spans for rows whose cells and units support the value."""
    number = Decimal(str(value))
    unit = _unit_text(unit) if unit else None
    for match in _TABLE.finditer(text):
        table = match[1]
        if re.search(r"<table\b", table, re.I):
            continue
        rows = _table_grid(table)
        if not rows:
            continue
        caption = text[:match.start()].rstrip().rsplit("\n", 1)[-1].strip()
        captions = _CAPTION.findall(table)
        if re.match(r"^(?:表\s*\d|table\b|单位\s*[:：])", caption, re.I):
            captions.append(caption)
        table_unit = bool(unit and any(_unit_label(label, unit) for label in captions))
        headers = []
        data_started = False
        for row, raw_row in zip(rows, _ROW.finditer(table), strict=True):
            numbers = [_cell_number(cell) for cell in row]
            if not any(value is not None for value in numbers):
                if not data_started:
                    headers.append(row)
                continue
            data_started = True
            for column, candidate in enumerate(numbers):
                if candidate == number and (
                    unit is None or table_unit
                    or any(_unit_label(row_cell, unit) for row_cell in row[:column])
                    or any(_unit_label(header[column], unit) for header in headers)
                ):
                    yield (match.start(1) + raw_row.start(), match.start(1) + raw_row.end())
                    break


def contains_value(text: str, value: int | float, unit: str | None) -> bool:
    normalized = unicodedata.normalize("NFKC", text).replace("−", "-")
    normalized_unit = unicodedata.normalize("NFKC", unit) if unit is not None else None
    number = Decimal(str(value))
    for match in _NUMBER.finditer(normalized):
        if Decimal(match.group().replace(",", "")) != number:
            continue
        if normalized_unit is None or normalized[match.end():].lstrip().startswith(normalized_unit):
            return True
    return next(table_value_rows(text, value, normalized_unit), None) is not None


def calculate(program: str, values: dict[str, dict]) -> int | float:
    with MiniRacer() as engine:
        result = engine.call(
            "(function(inputs) { 'use strict';\n" + program + "\n})",
            values,
            timeout_sec=1,
            max_memory=12 * 1024 * 1024,
        )
    if type(result) not in (int, float) or not math.isfinite(result):
        raise ValueError("calculation must return a finite number")
    return result


@tool
async def analyze_evidence(
    program: str,
    inputs: list[CalculatedInput],
    output_unit: str,
    runtime: ToolRuntime[ResearchRun],
) -> dict:
    """计算已核验的数值。用 inputs.名称.value 和 .unit 读取输入，返回一个数值。"""
    run = runtime.context
    if not isinstance(run, ResearchRun):
        return {"status": "unavailable"}
    if not 1 <= len(inputs) <= 16 or not 1 <= len(program) <= 6000 or len(output_unit) > 40:
        return {"status": "invalid_calculation"}
    evidence_ids = tuple(dict.fromkeys(item.evidence_id for item in inputs))
    valid = {item.evidence_id: item for item in await run.evidence.validate(evidence_ids)}
    if any(
        item.evidence_id not in valid
        or not contains_value(valid[item.evidence_id].statement.text, item.value, item.unit)
        for item in inputs
    ):
        return {"status": "input_evidence_unavailable"}
    values = {item.name: {"value": item.value, "unit": item.unit} for item in inputs}
    if len(values) != len(inputs):
        return {"status": "duplicate_input"}
    try:
        result = await asyncio.to_thread(calculate, program, values)
    except (JSEvalException, ValueError, OverflowError, TypeError):
        return {"status": "calculation_failed"}
    record = {
        "program": program, "inputs": [item.model_dump() for item in inputs],
        "value": result, "unit": output_unit, "evidence_ids": evidence_ids,
    }
    identifier = hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    run.calculations[identifier] = record
    return {"status": "ok", "calculation_id": identifier, **record}
