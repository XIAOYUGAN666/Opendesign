from __future__ import annotations

import operator
from typing import Annotated, NotRequired, TypedDict


class AppGraphState(TypedDict):
    input_text: str
    messages: Annotated[list[dict[str, str]], operator.add]
    intent: NotRequired[str]
    planned_tool_calls: NotRequired[list[dict[str, object]]]
    tool_results: Annotated[list[dict[str, object]], operator.add]
    errors: Annotated[list[str], operator.add]
    status: NotRequired[str]
    final_response: NotRequired[str]
