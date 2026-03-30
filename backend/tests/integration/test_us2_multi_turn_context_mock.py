from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us2",
        "X-User-Id": "user-us2",
        "X-Role": "user",
    }


def test_us2_multi_turn_context_mock(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [
                {
                    "title": "Context Aware Result",
                    "source_ref": "mock://us2/context-aware",
                    "snippet": query,
                }
            ],
            "raw": {"query": query},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US2 multi-turn"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    turns = [
        "第一轮：请给出钢结构初步建议",
        "第二轮：结合上一轮，补充荷载校核思路",
        "第三轮：在前两轮基础上给出执行顺序",
    ]
    run_ids: list[str] = []

    for index, message in enumerate(turns, start=1):
        run_create = client.post(
            f"/api/v1/chat/sessions/{thread_id}/runs",
            headers=_headers(),
            json={"message": message, "idempotency_key": f"idem-us2-{index}"},
        )
        assert run_create.status_code == 202
        run_ids.append(run_create.json()["run_id"])

    status_2 = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_ids[1]}", headers=_headers())
    assert status_2.status_code == 200
    answer_2 = status_2.json()["final_answer"]
    assert "第一轮" in answer_2
    assert "第二轮" in answer_2

    status_3 = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_ids[2]}", headers=_headers())
    assert status_3.status_code == 200
    payload_3 = status_3.json()
    assert payload_3["status"] == "completed"
    assert payload_3["current_step_seq"] >= 3
    assert "第三轮" in payload_3["final_answer"]

    # reproducibility check: repeated status query should keep same answer
    status_3_again = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_ids[2]}", headers=_headers())
    assert status_3_again.status_code == 200
    assert status_3_again.json()["final_answer"] == payload_3["final_answer"]
