"""Operator-only Qdrant health probe; never proxy or log endpoint bodies."""

from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(frozen=True, slots=True)
class QdrantProbe:
    healthz: int
    livez: int
    readyz: int
    metrics: int
    metrics_shape_ok: bool


async def probe_qdrant_status(url: str) -> QdrantProbe:
    async with httpx.AsyncClient(base_url=url, timeout=5.0, trust_env=False) as client:
        responses = {
            path: await client.get(f"/{path}") for path in ("healthz", "livez", "readyz", "metrics")
        }
    return QdrantProbe(
        healthz=responses["healthz"].status_code,
        livez=responses["livez"].status_code,
        readyz=responses["readyz"].status_code,
        metrics=responses["metrics"].status_code,
        metrics_shape_ok=(
            "# HELP" in responses["metrics"].text or "# TYPE" in responses["metrics"].text
        ),
    )
