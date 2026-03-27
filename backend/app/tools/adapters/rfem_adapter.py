from __future__ import annotations

from typing import Any


async def analyze_beam(args: dict[str, Any]) -> dict[str, Any]:
    span_m = float(args.get("span_m", 6.0))
    load_kn_per_m = float(args.get("load_kn_per_m", 8.0))
    width = float(args.get("section_width_mm", 120.0))
    height = float(args.get("section_height_mm", 280.0))

    if span_m <= 0 or load_kn_per_m <= 0 or width <= 0 or height <= 0:
        raise ValueError("梁分析参数必须为正数")

    max_moment = load_kn_per_m * (span_m**2) / 8.0
    stiffness_factor = (width * (height**3)) / 1_000_000.0
    max_deflection = (load_kn_per_m * (span_m**4) * 10.0) / max(stiffness_factor, 1.0)

    return {
        "max_bending_moment_kn_m": round(max_moment, 6),
        "max_deflection_mm": round(max_deflection, 6),
        "inputs": {
            "span_m": span_m,
            "load_kn_per_m": load_kn_per_m,
            "section_width_mm": width,
            "section_height_mm": height,
        },
    }
