"""
OpenDesign 后端入口文件

启动方式（在 backend/ 目录下执行）：
  .venv\\Scripts\\uvicorn main:app --reload --host 127.0.0.1 --port 8000
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.db import engine, Base
from app.api.chat import router as chat_router
from app.services.neo4j_config import close_neo4j_driver, initialize_neo4j_driver


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动时自动创建所有数据库表"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    initialize_neo4j_driver(required=False)

    try:
        yield
    finally:
        close_neo4j_driver()


app = FastAPI(title="OpenDesign API", version="0.1.0", lifespan=lifespan)

# 允许本地 Tauri 前端跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册对话路由（HTTP 前缀 /api，WS 路径无前缀）
app.include_router(chat_router, prefix="/api")
# WebSocket 路由已在 chat_router 中以 /ws/chat/{session_id} 注册

@app.get("/health")
async def health():
    return {"status": "ok"}
