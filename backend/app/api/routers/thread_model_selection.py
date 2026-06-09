from __future__ import annotations

from fastapi import APIRouter, HTTPException
from langgraph_sdk.errors import NotFoundError

import app.api.deps as deps
from app.api.schemas import ModelSelectionRequest
from app.runtime.model_registry import is_model_available, normalize_model_selection

router = APIRouter()


@router.post("/api/threads/{thread_id}/model-selection")
async def set_thread_model_selection(thread_id: str, request: ModelSelectionRequest):
    selection = normalize_model_selection(request.model_dump())
    if selection["mode"] == "manual" and not is_model_available(selection["model_id"]):
        raise HTTPException(status_code=400, detail="所选模型当前不可用")

    client = deps.langgraph_client()
    try:
        await client.threads.update_state(
            thread_id,
            {"model_selection": selection},
            as_node="agent",
        )
    except NotFoundError:
        # In v2 streaming, the UI can learn the thread id before the command has
        # created the thread record. The run input already carries this selection.
        pass
    return {"thread_id": thread_id, "model_selection": selection}
