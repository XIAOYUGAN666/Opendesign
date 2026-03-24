import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

# 获取数据库连接地址，默认存放在 backend/ 目录下
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./opendb.sqlite")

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
