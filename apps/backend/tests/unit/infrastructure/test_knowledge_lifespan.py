from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.interfaces.api import app_factory as factory
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.service import KnowledgeService
from tests.unit.infrastructure.test_beijing_configuration import configured


async def noop(*args, **kwargs):
    pass


@pytest.mark.asyncio
async def test_cleanup_failure_is_safe_and_other_owners_still_close():
    events = []

    async def close(name):
        events.append(name)
        if name == "broken":
            raise RuntimeError("private-synthetic-credential")

    with pytest.raises(RuntimeError) as captured:
        async with AsyncExitStack() as stack:
            for name in ("engine", "broken", "provider"):
                stack.push_async_callback(factory._complete_cleanup, lambda name=name: close(name))
    assert events == ["provider", "broken", "engine"]
    assert str(captured.value) == "api_server_cleanup_failed"


@pytest.mark.asyncio
async def test_repeated_cancellation_drains_owned_cleanup_before_engine():
    entered, release = asyncio.Event(), asyncio.Event()
    events = []

    async def provider():
        entered.set()
        await release.wait()
        events.append("provider")

    async def engine():
        events.append("engine")

    async def shutdown():
        async with AsyncExitStack() as stack:
            stack.push_async_callback(factory._complete_cleanup, engine)
            stack.push_async_callback(factory._complete_cleanup, provider)

    task = asyncio.create_task(shutdown())
    await entered.wait()
    task.cancel()
    await asyncio.sleep(0)
    task.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert events == ["provider", "engine"]


def isolated_app(monkeypatch, tmp_path, *, settings=None, **kwargs):
    events = []

    async def dispose():
        events.append("engine")

    sessions = async_sessionmaker()
    sessions.kw["bind"] = SimpleNamespace(dispose=dispose)
    monkeypatch.setattr(factory, "create_session_factory", lambda _: sessions)
    app = factory.create_app(settings or configured(api_server_data_dir=str(tmp_path)), **kwargs)
    app.state.database_health_check = noop
    return app, events


@pytest.mark.asyncio
async def test_partial_default_provider_construction_closes_mineru_then_engine(
    monkeypatch, tmp_path
):
    closed = []

    class MinerU:
        def __init__(self, *args, **kwargs):
            pass

        async def close(self):
            closed.append("mineru")

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic-private-provider-url-and-key")

    monkeypatch.setattr(factory, "MinerUClient", MinerU)
    monkeypatch.setattr(factory, "BailianProvider", fail)
    app, events = isolated_app(
        monkeypatch,
        tmp_path,
        settings=configured(
            api_server_data_dir=str(tmp_path),
            mineru_token="synthetic",
            dashscope_api_key="synthetic",
        ),
    )
    with pytest.raises(RuntimeError) as captured:
        async with app.router.lifespan_context(app):
            pytest.fail("partial startup must not yield")
    assert str(captured.value) == "api_server_startup_failed"
    assert closed == ["mineru"]
    assert events == ["engine"]


@pytest.mark.asyncio
async def test_injected_clients_remain_caller_owned_and_one_service_is_shared(
    monkeypatch, tmp_path
):
    closed, worker_events = [], []

    class Owner:
        async def close(self):
            closed.append("unexpected")

    class Worker:
        async def start(self):
            worker_events.append("start")

        async def recover_nonterminal(self):
            worker_events.append("recover")
            return 0

        async def stop(self):
            worker_events.append("stop")

        enqueue = staticmethod(noop)

    class Extraction:
        def __init__(self, *args, **kwargs):
            pass

        start = staticmethod(noop)
        stop = staticmethod(noop)

    monkeypatch.setattr(KnowledgeService, "recover_stale_local_staging", noop)
    monkeypatch.setattr(factory, "ExtractionService", Extraction)
    monkeypatch.setattr(factory, "get_attachment_service", lambda _: object())
    store_class = factory.ArtifactStore
    stores = []

    def make_store(*args, **kwargs):
        store = store_class(*args, **kwargs)
        stores.append(store)
        return store

    monkeypatch.setattr(factory, "ArtifactStore", make_store)
    integrations = KnowledgeIntegrations(Owner(), Owner(), Owner())
    app, events = isolated_app(
        monkeypatch, tmp_path, knowledge_integrations=integrations, knowledge_worker=Worker()
    )
    async with app.router.lifespan_context(app):
        assert len(stores) == 1
        assert app.state.knowledge_service.store is stores[0]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            result = await client.get("/ok")
            assert result.status_code == 200
            assert result.json()["capabilities"]["knowledgeIngestion"] == "ready"
            assert result.json()["capabilities"]["knowledgeRetrieval"] == "unavailable"
    assert closed == []
    assert events == ["engine"]
    assert worker_events == ["start", "recover", "stop"]
