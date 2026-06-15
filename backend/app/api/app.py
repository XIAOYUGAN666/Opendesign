from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.modules.attachments.api import router as attachments_router
from app.modules.connectors.api import router as connectors_router
from app.modules.conversations.api import router as conversations_router
from app.modules.knowledge.api import router as knowledge_router

app = FastAPI(title="OpenDesign Auxiliary API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://127.0.0.1:1420"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(attachments_router)
app.include_router(knowledge_router)
app.include_router(connectors_router)
app.include_router(conversations_router)
