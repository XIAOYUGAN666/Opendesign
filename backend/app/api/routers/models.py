from __future__ import annotations

from fastapi import APIRouter

from app.runtime.model_registry import available_model_catalog

router = APIRouter()


@router.get("/api/models")
async def get_models():
    return available_model_catalog()
