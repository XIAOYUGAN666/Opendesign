from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.infrastructure.app_factory import create_app
from src.modules.knowledge.composition import KnowledgeIntegrations
from tests.unit.infrastructure.test_settings import make_settings


def test_knowledge_defaults_and_secret_redaction() -> None:
    settings = make_settings(
        mineru_token="mineru-private",
        openai_api_key="openai-private",
        openrouter_api_key="openrouter-private",
        qdrant_api_key="qdrant-private",
    )
    assert str(settings.qdrant_url) == "http://127.0.0.1:6333/"
    assert settings.knowledge_max_source_bytes == 2_147_483_648
    assert settings.knowledge_mineru_proxy_url is None
    assert settings.knowledge_mineru_cdn_addresses == ()
    assert (
        settings.knowledge_worker_concurrency,
        settings.knowledge_mineru_concurrency,
        settings.knowledge_openai_concurrency,
        settings.knowledge_openrouter_concurrency,
        settings.knowledge_qdrant_write_concurrency,
    ) == (2, 2, 4, 1, 2)
    rendered = repr(settings) + str(settings.model_dump(mode="json"))
    for secret in ("mineru-private", "openai-private", "openrouter-private", "qdrant-private"):
        assert secret not in rendered


def test_explicit_mineru_proxy_accepts_only_unambiguous_loopback_http() -> None:
    settings = make_settings(knowledge_mineru_proxy_url="http://127.0.0.1:7897")
    assert settings.knowledge_mineru_proxy_url is not None
    assert settings.knowledge_mineru_proxy_url.get_secret_value() == "http://127.0.0.1:7897"

    for url in (
        "https://127.0.0.1:7897",
        "http://example.com:7897",
        "http://user@127.0.0.1:7897",
        "http://127.0.0.1:7897/path",
        "http://127.0.0.1:7897?mode=1",
    ):
        with pytest.raises(ValidationError, match="MinerU proxy"):
            make_settings(knowledge_mineru_proxy_url=url)


def test_mineru_cdn_addresses_accept_only_unique_public_ip_literals() -> None:
    settings = make_settings(knowledge_mineru_cdn_addresses="47.251.5.11,47.251.51.149")
    assert settings.knowledge_mineru_cdn_addresses == (
        "47.251.5.11",
        "47.251.51.149",
    )

    for addresses in (
        "127.0.0.1",
        "198.18.0.70",
        "47.251.5.11,47.251.5.11",
        "cdn-mineru.openxlab.org.cn",
    ):
        with pytest.raises(ValidationError, match="MinerU CDN"):
            make_settings(knowledge_mineru_cdn_addresses=addresses)


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:6333",
        "http://example.com:6333",
        "http://user@127.0.0.1:6333",
        "http://127.0.0.1:6333/path",
        "http://127.0.0.1:6333?query=1",
        "http://127.0.0.1:6333#fragment",
    ],
)
def test_qdrant_url_rejects_non_loopback_or_ambiguous_origins(url: str) -> None:
    with pytest.raises(ValidationError, match="Qdrant"):
        make_settings(qdrant_url=url)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("knowledge_max_source_bytes", 0),
        ("knowledge_worker_concurrency", 0),
        ("knowledge_mineru_concurrency", 9),
        ("knowledge_openai_concurrency", 17),
        ("knowledge_openrouter_concurrency", 9),
        ("knowledge_qdrant_write_concurrency", 9),
    ],
)
def test_knowledge_resource_bounds_fail_closed(field: str, value: int) -> None:
    with pytest.raises(ValidationError):
        make_settings(**{field: value})


def test_empty_qdrant_key_normalizes_and_catalog_starts_without_cloud_keys(tmp_path) -> None:
    settings = make_settings(api_server_data_dir=str(tmp_path), qdrant_api_key="")
    assert settings.qdrant_api_key is None
    app = create_app(settings)

    async def skip_database_health() -> None:
        return None

    app.state.database_health_check = skip_database_health
    with TestClient(app) as client:
        body = client.get("/ok").json()
    assert body == {
        "ok": True,
        "service": "api-server",
        "schemaVersion": 1,
        "capabilities": {
            "knowledgeCatalog": "ready",
            "knowledgeIngestion": "configurationRequired",
            "knowledgeRetrieval": "configurationRequired",
        },
    }
    assert all("token" not in key.lower() for key in body)


def test_configured_health_reports_only_stable_capability_category(tmp_path) -> None:
    settings = make_settings(
        api_server_data_dir=str(tmp_path),
        mineru_token="private-mineru",
        openai_api_key="private-openai",
        openrouter_api_key="private-openrouter",
    )
    integrations = KnowledgeIntegrations(object(), object(), object(), object(), object())
    app = create_app(settings, knowledge_integrations=integrations)

    async def skip_database_health() -> None:
        return None

    app.state.database_health_check = skip_database_health
    with TestClient(app) as client:
        rendered = str(client.get("/ok").json())
    assert "'knowledgeIngestion': 'ready'" in rendered
    assert "private-" not in rendered


def test_configured_lifespan_builds_server_owned_integrations_once(tmp_path) -> None:
    settings = make_settings(
        api_server_data_dir=str(tmp_path),
        mineru_token="private-mineru",
        openai_api_key="private-openai",
        openrouter_api_key="private-openrouter",
    )
    integrations = KnowledgeIntegrations(object(), object(), object(), object(), object())
    calls = []

    def factory(received_settings, store):
        calls.append((received_settings, store.root))
        return integrations

    class _Worker:
        async def start(self):
            pass

        async def recover_nonterminal(self):
            return 0

        async def stop(self):
            pass

    app = create_app(
        settings,
        knowledge_integration_factory=factory,
        knowledge_worker=_Worker(),
    )

    async def skip_database_health() -> None:
        return None

    app.state.database_health_check = skip_database_health
    with TestClient(app):
        assert app.state.knowledge_integrations is integrations
    assert calls == [(settings, tmp_path / "knowledge")]
