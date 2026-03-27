from __future__ import annotations

from typing import Any


async def query_code(args: dict[str, Any]) -> dict[str, Any]:
    parameter = str(args.get("parameter", "")).strip()
    conditions = args.get("conditions", {})
    if not parameter:
        raise ValueError("parameter 不能为空")

    material_grade = "TC13"
    if isinstance(conditions, dict):
        material_grade = str(conditions.get("material_grade", "TC13"))

    value_map = {
        "bending_strength_design_value": {"TC13": 13.0, "TC11": 11.0},
        "deflection_limit": {"default": "L/250"},
    }

    if parameter == "bending_strength_design_value":
        value = value_map[parameter].get(material_grade, 10.0)
        return {
            "parameter_name": parameter,
            "value": value,
            "unit": "MPa",
            "reference_code": "GB50005-2017",
            "clause_number": "5.2.2",
            "confidence_score": 0.9,
        }

    if parameter == "deflection_limit":
        return {
            "parameter_name": parameter,
            "value": "L/250",
            "unit": "",
            "reference_code": "GB50005-2017",
            "clause_number": "5.3.2",
            "confidence_score": 0.9,
        }

    return {
        "parameter_name": parameter,
        "value": "未知参数",
        "unit": "",
        "reference_code": "GB50005-2017",
        "clause_number": "",
        "confidence_score": 0.2,
    }
