"""Offline DeepSeek transport for test assembly; never contacts a provider."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
import json
from pathlib import Path
from uuid import NAMESPACE_OID, uuid5

import httpx
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


FIXTURE_URL = "https://example.com/official-reference"
FIXTURE_CONTENT = (
    "前言\n# 官方文档\n```python\nprint('safe example')\n```\n"
    "[source](https://example.com/reference)\n"
    "![untrusted](https://untrusted.example/tracker.png)\n"
    + "long content 测试。" * 200
)
FIXTURE_KEY = "synthetic-shared-deepseek-key"
_MODEL_ASSEMBLY = ContextVar("web_fixture_model_assembly", default={"role": "unscoped"})


@contextmanager
def model_assembly_scope(role, config=None):
    configurable = (config or {}).get("configurable", {})
    marker = _MODEL_ASSEMBLY.set({"role": role, **{
        name: str(configurable[name]) for name in ("thread_id", "run_id", "plugin_scope_ref")
        if configurable.get(name) is not None
    }})
    try:
        yield
    finally:
        _MODEL_ASSEMBLY.reset(marker)


class _SlowStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        await asyncio.sleep(60)
        yield b"{}"


class WebToolProbe:
    """Record only synthetic operation/payload, with no secret or raw headers."""

    def __init__(self, *, response: str = "success", log_path: Path | None = None):
        self.calls: list[dict[str, object]] = []
        self.response = response
        self.log_path = log_path
        self.responses = {
            "search": {"results": [{
                "title": "Official fixture reference", "url": FIXTURE_URL,
                "summary": "Synthetic official reference", "date": "2025-01-02T03:04:05Z",
                "snippet": "Synthetic excerpt", "content": "", "rerank_score": 2.4,
                "authority": 3, "site_name": "Fixture", "site_icon": None,
            }]},
            "fetch": {"title": "Official fixture page", "content": FIXTURE_CONTENT},
        }

    async def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != "api.deepseek.com" or request.method != "POST":
            raise AssertionError("unexpected fixture transport destination")
        operation = request.url.path.removeprefix("/v1/tools/")
        if operation not in self.responses or request.url.path != f"/v1/tools/{operation}":
            raise AssertionError("unexpected fixture operation")
        if request.headers.get("authorization") != f"Bearer {FIXTURE_KEY}":
            raise AssertionError("fixture credential did not match")
        call = {"operation": operation, "args": json.loads(request.content)}
        self.calls.append(call)
        if self.log_path is not None:
            with self.log_path.open("a", encoding="utf-8") as output:
                output.write(json.dumps(call, ensure_ascii=False) + "\n")
        scenario = self.response
        payload = str(call["args"])
        for marker, value in (("web:rate-limit", "rate_limit"), ("fixture=rate-limit", "rate_limit"),
                              ("web:disconnect", "disconnect"), ("fixture=disconnect", "disconnect"),
                              ("web:slow", "slow"), ("fixture=slow", "slow")):
            if marker in payload:
                scenario = value
        if scenario == "rate_limit":
            return httpx.Response(429)
        if scenario == "disconnect":
            raise httpx.ReadError("synthetic disconnect", request=request)
        if scenario == "slow":
            return httpx.Response(200, stream=_SlowStream())
        if scenario != "success":
            raise AssertionError("unknown fixture response")
        return httpx.Response(200, json=self.responses[operation])

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.MockTransport(self.handle), trust_env=False, follow_redirects=False
        )


class WebFixtureModel(FakeMessagesListChatModel):
    """Deterministic model response, leaving the actual tool/gate path intact."""

    evidence_path: Path | None = Field(default=None, exclude=True, repr=False)
    fixture_model_id: str = "fixture"
    fixture_shared_key: bool = False
    fixture_inspection_credentials: bool = False
    fixture_assembly_role: str = "unscoped"

    def bind_tools(self, tools, **kwargs):
        return self

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.evidence_path is not None:
            from langgraph.config import get_config

            configurable = get_config().get("configurable", {})
            with self.evidence_path.open("a", encoding="utf-8") as output:
                output.write(json.dumps({"event": "invocation", "model": self.fixture_model_id,
                    "shared_deepseek_key": self.fixture_shared_key,
                    "inspection_credentials": self.fixture_inspection_credentials,
                    "assembly_role": self.fixture_assembly_role,
                    **{name: str(configurable[name]) for name in ("thread_id", "run_id", "plugin_scope_ref")
                       if configurable.get(name) is not None}}) + "\n")
        last_user = max(i for i, message in enumerate(messages) if isinstance(message, HumanMessage))
        prompt = str(messages[last_user].content)
        # Real providers identify distinct calls uniquely. Retain the same ID
        # for a deliberate replay within this user turn, without colliding
        # with a later turn in the official UI's invocation tracker.
        turn_id = uuid5(NAMESPACE_OID, str(messages[last_user].id or prompt)).hex
        results = [m for m in messages[last_user + 1:] if isinstance(m, ToolMessage)]
        repeat = "web:replay" in prompt
        single = "web:search" in prompt or "web:fetch" in prompt
        if results and not repeat and (results[-1].status == "error" or "DENIED" in str(results[-1].content)):
            message = AIMessage(content=("Fixture browser rate-limit complete."
                if "web:rate-limit browser" in prompt
                else "Fixture run finished after denial or error."))
        elif len(results) >= (1 if single else 2):
            message = AIMessage(content=("Fixture browser edit complete."
                if "browser edit" in prompt else "Fixture web reading complete."))
        else:
            names = (["web_search", "web_search"] if "web:parallel" in prompt
                     else ["web_fetch"] if "web:fetch" in prompt
                     else ["web_search"] if not results or repeat else ["web_fetch"])
            calls = []
            for index, name in enumerate(names):
                suffix = next((value for value in ("rate-limit", "disconnect", "slow")
                               if f"web:{value}" in prompt), None)
                url = FIXTURE_URL + (f"?fixture={suffix}" if suffix else "")
                args = {"query": prompt} if name == "web_search" else {
                    "url": url,
                }
                if "web:invalid" in prompt:
                    args = {"query": "invalid", "count": True}
                if "web:private" in prompt:
                    args = {"url": "http://127.0.0.1/private"}
                calls.append({"id": f"fixture-{turn_id}-{name}-{index}", "name": name,
                              "args": args, "type": "tool_call"})
            message = AIMessage(content="", tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=message)])


class WebFixtureReviewer:
    async def ainvoke(self, messages):
        from app.agent.params.middleware.approval.reviewer import ReviewerDecision

        prompt = json.loads(messages[-1].content)["userIntent"]
        if "review:timeout" in prompt:
            await asyncio.sleep(60)
        if "review:failure" in prompt:
            raise RuntimeError("synthetic reviewer failure")
        denied = "review:deny" in prompt
        return {"parsed": ReviewerDecision(
            decision="deny" if denied else "allow", risk_codes=["SCOPE_MISMATCH" if denied else "NONE"],
            reason="Synthetic automatic review decision.",
        )}


def install_probe(log_path: Path) -> WebToolProbe:
    """Install only at the isolated test assembly point before app startup."""
    from app.agent.params.model import factory
    from app.agent.params.middleware.runtime import model as runtime_model
    from app.agent.params.middleware.approval import reviewer
    from app.agent.params.tools import client as web_client
    from app.agent import inspection

    probe = WebToolProbe(log_path=log_path)
    def create_model(model_id, environment):
        with log_path.with_suffix(".models.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps({"event": "construction", "model": model_id,
                "shared_deepseek_key": environment.deepseek_api_key == FIXTURE_KEY,
                "inspection_credentials": environment.deepseek_api_key == "inspection-only",
                "assembly": _MODEL_ASSEMBLY.get()}) + "\n")
        return WebFixtureModel(responses=[], evidence_path=log_path.with_suffix(".models.jsonl"),
            fixture_model_id=model_id, fixture_shared_key=environment.deepseek_api_key == FIXTURE_KEY,
            fixture_inspection_credentials=environment.deepseek_api_key == "inspection-only",
            fixture_assembly_role=_MODEL_ASSEMBLY.get()["role"])

    original_inspection_build = inspection.build_agent_graph

    def inspection_build(**kwargs):
        with model_assembly_scope("inspection"):
            return original_inspection_build(**kwargs)

    def create_runtime_model(model_id, environment):
        from langgraph.config import get_config

        config = get_config()
        if not all(config.get("configurable", {}).get(name)
                   for name in ("thread_id", "run_id", "plugin_scope_ref")):
            raise AssertionError("runtime model has no admitted server identity")
        with model_assembly_scope("execution", config):
            return create_model(model_id, environment)

    inspection.build_agent_graph = inspection_build
    factory.create_model = create_model
    runtime_model.create_model = create_runtime_model
    reviewer.create_reviewer = lambda _environment: WebFixtureReviewer()
    web_client._new_web_http_client = probe.client
    return probe
