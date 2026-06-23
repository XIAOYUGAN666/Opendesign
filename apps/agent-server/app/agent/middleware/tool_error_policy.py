from __future__ import annotations


def classify_tool_error(error: BaseException) -> str:
    text = str(error).lower()
    if "ssl" in text or "connection" in text or "network" in text:
        return "network_error"
    if "missing" in text or "settings" in text:
        return "missing_settings"
    if "validation" in text:
        return "validation_error"
    return "unexpected_error"
