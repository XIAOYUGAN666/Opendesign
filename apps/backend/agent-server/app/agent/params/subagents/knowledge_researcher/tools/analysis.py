"""Run numerical calculations in an isolated V8 context using verified inputs."""

import asyncio
import hashlib
import json
import math
import re
import unicodedata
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
_CELL = re.compile(r"<(td|th)\b[^>]*>(.*?)</\1\s*>", re.I | re.S)


def _tabulated_value(text: str, number: Decimal, unit: str) -> bool:
    unit_suffixes = ("(" + unit + ")", "[" + unit + "]")
    for table in _TABLE.findall(text):
        if re.search(r"<table\b|\b(?:rowspan|colspan)\s*=", table, re.I):
            continue
        rows = [
            [unescape(re.sub(r"<[^>]+>", "", cell)).strip() for _, cell in _CELL.findall(row)]
            for row in _ROW.findall(table)
        ]
        if not rows or any(len(row) != len(rows[0]) for row in rows):
            continue
        for column, header in enumerate(rows[0]):
            if header != unit and not header.endswith(unit_suffixes):
                continue
            for row in rows[1:]:
                cell = row[column]
                if _NUMBER.fullmatch(cell) and Decimal(cell.replace(",", "")) == number:
                    return True
    return False


def contains_value(text: str, value: int | float, unit: str | None) -> bool:
    normalized = unicodedata.normalize("NFKC", text).replace("−", "-")
    normalized_unit = unicodedata.normalize("NFKC", unit) if unit is not None else None
    number = Decimal(str(value))
    for match in _NUMBER.finditer(normalized):
        if Decimal(match.group().replace(",", "")) != number:
            continue
        if normalized_unit is None or normalized[match.end():].lstrip().startswith(normalized_unit):
            return True
    return bool(normalized_unit and _tabulated_value(normalized, number, normalized_unit))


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
