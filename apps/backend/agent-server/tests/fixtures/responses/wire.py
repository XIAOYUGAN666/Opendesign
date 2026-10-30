"""Deterministic official Responses wire events, shared by integration fixtures."""

import json

import httpx


def response_for_request(request: httpx.Request, response: dict) -> httpx.Response:
    if not json.loads(request.content).get("stream"):
        return httpx.Response(200, json=response, request=request)
    events = []

    def emit(kind, **kwargs):
        events.append({"type": kind, "sequence_number": len(events), **kwargs})

    emit(
        "response.created", response={**response, "status": "in_progress", "output": []}
    )
    for index, item in enumerate(response.get("output", [])):
        initial = {**item}
        if item["type"] == "function_call":
            initial["arguments"] = ""
        if item["type"] in {"reasoning", "message"}:
            initial["content"] = []
            if item["type"] == "reasoning":
                initial["summary"] = []
        emit("response.output_item.added", output_index=index, item=initial)
        if item["type"] == "function_call":
            for delta in [item["arguments"][:1], item["arguments"][1:]]:
                emit(
                    "response.function_call_arguments.delta",
                    item_id=item["id"],
                    output_index=index,
                    delta=delta,
                )
        elif item["type"] == "reasoning":
            for content_index, part in enumerate(item.get("content", [])):
                emit(
                    "response.content_part.added",
                    item_id=item["id"],
                    output_index=index,
                    content_index=content_index,
                    part={"type": "reasoning_text", "text": ""},
                )
                text = part["text"]
                for delta in [text[: len(text) // 2], text[len(text) // 2 :]]:
                    emit(
                        "response.reasoning_text.delta",
                        item_id=item["id"],
                        output_index=index,
                        content_index=content_index,
                        delta=delta,
                    )
                emit(
                    "response.reasoning_text.done",
                    item_id=item["id"],
                    output_index=index,
                    content_index=content_index,
                    text=text,
                )
        elif item["type"] == "message":
            for content_index, part in enumerate(item["content"]):
                emit(
                    "response.content_part.added",
                    item_id=item["id"],
                    output_index=index,
                    content_index=content_index,
                    part={**part, "text": ""},
                )
                emit(
                    "response.output_text.delta",
                    item_id=item["id"],
                    output_index=index,
                    content_index=content_index,
                    delta=part["text"],
                )
        emit("response.output_item.done", output_index=index, item=item)
    emit(
        "response.failed" if response.get("error") else "response.completed",
        response=response,
    )
    wire = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
    return httpx.Response(
        200,
        content=wire,
        headers={"content-type": "text/event-stream"},
        request=request,
    )
