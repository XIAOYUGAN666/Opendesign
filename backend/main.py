"""
OpenDesign 后端入口文件

启动方式（在 backend/ 目录下执行）：
  .venv\\Scripts\\uvicorn main:app --reload --host 127.0.0.1 --port 8000
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.db import engine, Base
from app.api.agent import router as agent_router
from app.api.chat import router as chat_router
from app.api.session import router as session_router
from app.api.admin import router as admin_router
from app.api.websocket import router as chat_ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动时自动创建所有数据库表"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="OpenDesign API", version="0.1.0", lifespan=lifespan)

# 允许本地 Tauri 前端跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册 Agent 路由（当前生产链路以 Agent Runtime 为主）
app.include_router(agent_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(session_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(chat_ws_router)

@app.get("/health")
async def health():
    return {"status": "ok"}
