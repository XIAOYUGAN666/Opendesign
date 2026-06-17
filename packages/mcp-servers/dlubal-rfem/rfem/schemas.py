from __future__ import annotations

from typing import TypedDict


class ActiveModelInfo(TypedDict):
    model_name: str
    status: str
    nodes: int
    members: int


class CalculationResult(TypedDict):
    status: str
    calculation_id: str
    warnings: list[str]
    summary: str
