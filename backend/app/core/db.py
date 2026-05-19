import os
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

# 以 backend 目录为锚点，避免因启动 cwd 不同写入到不同位置。
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEFAULT_DB_PATH = (_BACKEND_DIR / "opendesign.sqlite").as_posix()
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{_DEFAULT_DB_PATH}")

# 创建全异步的引擎
engine = create_async_engine(DATABASE_URL, echo=True)

# 创建异步 Session 工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

# SQLAlchemy 声明式基类，我们的模型都会继承它
class Base(DeclarativeBase):
    pass

# FastAPI 依赖项，用于供路由注入数据库 Session
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
