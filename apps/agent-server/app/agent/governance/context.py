from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app.agent.models import AgentRuntimeContext


def normalize_runtime_context(raw: object | None) -> AgentRuntimeContext:
    data = raw if isinstance(raw, dict) else {}
    context = AgentRuntimeContext.model_validate(data)
    if context.currentDate:
        return context
    today = datetime.now(ZoneInfo(context.timezone)).date().isoformat()
    return context.model_copy(update={"currentDate": today})
