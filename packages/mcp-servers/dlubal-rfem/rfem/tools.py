from __future__ import annotations

from rfem.client import MockRfemClient
from rfem.schemas import ActiveModelInfo, CalculationResult


def get_active_model_info(client: MockRfemClient | None = None) -> ActiveModelInfo:
    rfem = client or MockRfemClient()
    return rfem.get_active_model_info()


def run_calculation(client: MockRfemClient | None = None) -> CalculationResult:
    rfem = client or MockRfemClient()
    return rfem.run_calculation()
