import os


def pytest_configure() -> None:
    # 测试环境固定使用本地桩，避免依赖外部 RFEM MCP Server。
    os.environ["RFEM_MCP_MODE"] = "stub"
