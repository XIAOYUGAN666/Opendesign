from app.runtime.agent_runtime import (
    AgentCitation,
    AgentRuntime,
    AgentStructuredResponse,
    _extract_citations_from_payload,
    _extract_tool_calls,
    build_mcp_client_servers,
)


def test_build_mcp_client_servers_strips_runtime_control_fields():
    servers = build_mcp_client_servers(
        {
            "web_research": {
                "enabled": True,
                "transport": "http",
                "url": "https://mcp.tavily.com/mcp/?tavilyApiKey=test",
                "tool": "tavily_search",
                "tool_args": {"max_results": 3},
                "retries": 2,
            },
            "disabled": {
                "enabled": False,
                "transport": "http",
                "url": "https://example.com/mcp",
            },
        }
    )

    assert set(servers) == {"web_research"}
    assert servers["web_research"] == {
        "transport": "http",
        "url": "https://mcp.tavily.com/mcp/?tavilyApiKey=test",
    }


def test_extract_citations_from_mcp_text_content_blocks():
    payload = {
        "content": (
            "[{'type': 'text', 'text': "
            '\'{"results":[{"title":"Tavily MCP","url":"https://hub.docker.com/mcp/server/tavily",'
            '"content":"Remote MCP server"}]}\'}]'
        )
    }

    citations = _extract_citations_from_payload(
        tool_name="tavily_search",
        tool_call_id="tc_1",
        payload=payload,
    )

    assert citations == [
        {
            "citation_id": "ct_tc_1_1",
            "source_type": "tavily_search",
            "source_ref": "https://hub.docker.com/mcp/server/tavily",
            "snippet": "Remote MCP server",
            "confidence": 0.8,
        }
    ]


def test_agent_runtime_reads_structured_response(monkeypatch):
    class _FakeAgent:
        async def ainvoke(self, payload, config):
            del payload, config
            return {
                "messages": [],
                "structured_response": AgentStructuredResponse(
                    final_answer="structured answer",
                    citations=[
                        AgentCitation(
                            citation_id="ct_1",
                            source_type="tool",
                            source_ref="mock://source",
                            snippet="snippet",
                            confidence=0.9,
                        )
                    ],
                ),
            }

    captured = {}

    def fake_create_agent(**kwargs):
        captured.update(kwargs)
        return _FakeAgent()

    monkeypatch.setattr("app.runtime.agent_runtime.create_agent", fake_create_agent)
    monkeypatch.setattr("app.runtime.agent_runtime.build_chat_model", lambda model, policy: model)
    monkeypatch.setattr("app.runtime.agent_runtime.build_model_middleware", lambda **kwargs: ["mw"])

    import asyncio

    result = asyncio.run(
        AgentRuntime().execute(
            model="deepseek:deepseek-chat",
            mcp_servers={},
            messages=[{"role": "user", "content": "hello"}],
            thread_id="thread-1",
        )
    )

    assert result.final_answer == "structured answer"
    assert result.citations[0]["source_ref"] == "mock://source"
    assert captured["response_format"] is AgentStructuredResponse
    assert captured["middleware"] == ["mw"]


def test_agent_runtime_answers_model_identity_without_agent(monkeypatch):
    def fail_create_agent(**kwargs):
        del kwargs
        raise AssertionError("identity question should not create an agent")

    monkeypatch.setattr("app.runtime.agent_runtime.create_agent", fail_create_agent)

    import asyncio

    result = asyncio.run(
        AgentRuntime().execute(
            model="deepseek:deepseek-chat",
            mcp_servers={"web_research": {"transport": "http", "url": "https://example.com/mcp"}},
            messages=[{"role": "user", "content": "你是什么模型？"}],
            thread_id="thread-identity",
        )
    )

    assert "deepseek:deepseek-chat" in result.final_answer
    assert result.tool_calls == []


def test_structured_output_tool_call_is_not_reported_as_business_tool():
    class _AiMessage:
        tool_calls = [
            {
                "id": "tc_structured",
                "name": "AgentStructuredResponse",
                "args": {"final_answer": "hello", "citations": []},
            }
        ]

    class _ToolMessage:
        type = "tool"
        tool_call_id = "tc_structured"
        name = "AgentStructuredResponse"
        status = "success"
        content = "Returning structured response"

    assert _extract_tool_calls([_AiMessage(), _ToolMessage()]) == []
