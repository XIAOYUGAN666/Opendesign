from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import (
    attachments,
    health,
    knowledge_admin,
    mcp_runtime_connectors,
    models,
    thread_capabilities,
    thread_mcp,
    thread_model_selection,
)

app = FastAPI(title="OpenDesign Auxiliary API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://127.0.0.1:1420"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(attachments.router)
app.include_router(health.router)
app.include_router(knowledge_admin.router)
app.include_router(mcp_runtime_connectors.router)
app.include_router(models.router)
app.include_router(thread_capabilities.router)
app.include_router(thread_mcp.router)
app.include_router(thread_model_selection.router)
