import os

import pytest

from app.security.api_key_auth import reset_api_key_rate_limits_for_tests


def pytest_configure() -> None:
    # 测试环境固定使用本地桩，避免依赖外部 RFEM MCP Server。
    os.environ["RFEM_MCP_MODE"] = "stub"


@pytest.fixture(autouse=True)
def _reset_rate_limits() -> None:
    reset_api_key_rate_limits_for_tests()
