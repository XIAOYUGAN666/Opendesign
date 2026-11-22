"""Run numerical calculations in an isolated V8 context using verified inputs."""

import asyncio
import hashlib
import json
import math
import re
import unicodedata
from decimal import Decimal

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


def contains_value(text: str, value: int | float, unit: str | None) -> bool:
    normalized = unicodedata.normalize("NFKC", text).replace("−", "-")
    number = Decimal(str(value))
    for match in re.finditer(r"(?<![\d.])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?![\d.])", normalized):
        if Decimal(match.group().replace(",", "")) != number:
            continue
        if unit is None or normalized[match.end():].lstrip().startswith(unicodedata.normalize("NFKC", unit)):
            return True
    return False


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
