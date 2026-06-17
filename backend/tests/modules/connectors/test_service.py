from app.modules.connectors.service import McpRuntimeService, default_runtime_root
from app.platform.config import REPO_DIR


def test_default_runtime_root_is_stable_across_package_moves() -> None:
    assert default_runtime_root() == REPO_DIR / ".run" / "mcp-runtime"


def test_connected_mcp_server_records_build_langchain_config(tmp_path):
    service = McpRuntimeService(runtime_root=tmp_path)
    service.save_mcp_storage(
        thread_id="thread-a",
        servers=[
            {
                "id": "rfem",
                "name": "RFEM",
                "transport": "http",
                "url": "http://127.0.0.1:8100/mcp",
                "auth": {"type": "bearer", "token_ref": "rfem.internal_token"},
                "profile": "read_only",
                "connected": True,
            },
            {
                "id": "remote-disabled",
                "name": "Disabled",
                "transport": "http",
                "url": "https://example.com/mcp",
                "auth": {"type": "none"},
                "profile": "read_only",
                "connected": False,
            },
        ],
    )

    config = service.langchain_mcp_client_config("thread-a")

    assert list(config.keys()) == ["rfem"]
    assert config["rfem"]["transport"] == "streamable_http"
    assert config["rfem"]["url"] == "http://127.0.0.1:8100/mcp"
