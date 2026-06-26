from __future__ import annotations

import re
from typing import Any

from langchain_core.messages import BaseMessage


CREATE_TERMS = ("新建", "创建", "建立", "建造", "生成")
RFEM_TERMS = ("rfem", "dlubal", "瑞风")
I_BEAM_TERMS = ("工字钢", "工字钢梁", "i型钢", "i 型钢", "h型钢", "h 型钢")


def normalize_intent(messages: list[BaseMessage]) -> dict[str, Any]:
    text = _last_user_text(messages)
    lower = text.lower()
    if _is_rfem_i_beam_create(text, lower):
        length = _length_meters(text)
        return {
            "operation": "create",
            "domain": "structural_design",
            "targetSystem": "rfem",
            "targetArtifact": "structural_model",
            "targetObject": "steel_i_beam",
            "taskDepth": "execute_initial_action",
            "sideEffectExpected": True,
            "confidence": 0.95 if length is not None else 0.86,
            "parameters": {"lengthMeters": length or 1.0},
            "reasons": [
                "User mentioned RFEM",
                "User requested create/new model action",
                "User mentioned steel I/H beam object",
            ],
        }
    return {
        "operation": "answer",
        "taskDepth": "direct_answer",
        "sideEffectExpected": False,
        "confidence": 0.5,
        "parameters": {},
        "reasons": ["No governed RFEM side-effect intent matched."],
    }


def _last_user_text(messages: list[BaseMessage]) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return str(message.content)
    return ""


def _is_rfem_i_beam_create(original: str, lower: str) -> bool:
    return (
        any(term in lower for term in RFEM_TERMS)
        and any(term in original for term in CREATE_TERMS)
        and any(term in lower for term in I_BEAM_TERMS)
    )


def _length_meters(text: str) -> float | None:
    match = re.search(r"(?P<value>\d+(?:\.\d+)?)\s*(?:m|米|公尺)", text, re.IGNORECASE)
    if match:
        return float(match.group("value"))
    if "一米" in text or "1米" in text:
        return 1.0
    return None
