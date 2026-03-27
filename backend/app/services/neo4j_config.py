"""Neo4j 驱动初始化与生命周期管理。"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import Driver, GraphDatabase

logger = logging.getLogger(__name__)

# backend/.env
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(_ENV_PATH)

_driver: Driver | None = None


def initialize_neo4j_driver(required: bool = False) -> Driver | None:
    """初始化全局 Neo4j Driver，并在可用时执行连通性检查。"""
    global _driver

    if _driver is not None:
        return _driver

    uri = os.getenv("NEO4J_URI")
    username = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")

    if not uri or not username or not password:
        message = (
            "Neo4j 配置缺失，请设置 NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD"
        )
        if required:
            raise RuntimeError(message)
        logger.warning(message)
        return None

    _driver = GraphDatabase.driver(uri, auth=(username, password))

    try:
        _driver.verify_connectivity()
        logger.info("Neo4j driver 初始化成功: %s", uri)
    except Exception:
        logger.exception("Neo4j 连通性检查失败")
        _driver.close()
        _driver = None
        if required:
            raise
        return None

    return _driver


def get_neo4j_driver(required: bool = True) -> Driver | None:
    """获取 Neo4j Driver，必要时触发初始化。"""
    if _driver is None:
        return initialize_neo4j_driver(required=required)
    return _driver


def close_neo4j_driver() -> None:
    """关闭全局 Neo4j Driver。"""
    global _driver

    if _driver is None:
        return

    _driver.close()
    _driver = None
    logger.info("Neo4j driver 已关闭")
