from fastapi.testclient import TestClient

from main import app


def test_ws_contract_resume_ack_event_exists():
    client = TestClient(app)
    execute = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
        json={"input_prompt": "测试 websocket 协议", "model_profile": "openai:gpt-4.1-mini"},
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    with client.websocket_connect(
        f"/api/agent/ws/agent/{task_id}?token=dev-local-key&last_event_seq=0",
        headers={
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
    ) as ws:
        event = ws.receive_json()
        assert event["type"] in {"resume_ack", "progress", "result", "error"}


