from __future__ import annotations

from uuid import uuid4

from rfem.schemas import ActiveModelInfo, CalculationResult


class MockRfemClient:
    def get_active_model_info(self) -> ActiveModelInfo:
        return {
            "model_name": "demo.rf6",
            "status": "ready",
            "nodes": 12,
            "members": 18,
        }

    def run_calculation(self) -> CalculationResult:
        return {
            "status": "ok",
            "calculation_id": f"calc_{uuid4().hex[:8]}",
            "warnings": [],
            "summary": "Mock RFEM calculation completed.",
        }
