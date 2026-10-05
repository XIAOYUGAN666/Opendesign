from __future__ import annotations

import httpx
import pytest
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import TestAgentServer


PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"


def _headers(server: TestAgentServer, token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def _profile(server: TestAgentServer) -> dict[str, object]:
    client = get_sync_client(
        url=server.url, headers=_headers(server, server.internal_token)
    )
    item = client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)
    if item is None:
        return {"profile": "ask_user", "revision": 0}
    return item["value"] if isinstance(item, dict) else item.value


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        (
            "PUT",
            "/store/items",
            {
                "namespace": ["application", "permission-profile"],
                "key": "current",
                "value": {"profile": "full_access"},
            },
        ),
        (
            "DELETE",
            "/store/items",
            {"namespace": ["application", "permission-profile"], "key": "current"},
        ),
        ("POST", "/threads/fixture/state", {"values": {"grants": [{}]}}),
        ("PATCH", "/threads/fixture", {"metadata": {"workspace_id": "changed"}}),
        (
            "POST",
            "/threads/fixture/runs/wait",
            {
                "assistant_id": "phase0_contract",
                "command": {"update": {"grants": [{}]}},
            },
        ),
        (
            "POST",
            "/threads/fixture/runs/wait",
            {"assistant_id": "phase0_contract", "input": {"permission_profile": "full_access"}},
        ),
        (
            "PUT",
            "/application/compatibility/permission-profile",
            {"profile": "full_access", "expected_revision": 0},
        ),
    ],
)
def test_ui_cannot_bypass_boundary(
    phase0_server: TestAgentServer, method: str, path: str, body: dict[str, object]
) -> None:
    with httpx.Client(base_url=phase0_server.url) as client:
        response = client.request(
            method,
            path,
            json=body,
            headers=_headers(phase0_server, phase0_server.ui_token),
        )
    assert response.status_code == 403
    assert _profile(phase0_server) == {"profile": "ask_user", "revision": 0}


def test_boundary_rejects_missing_token_forged_host_and_invalid_profile_payload(
    phase0_server: TestAgentServer,
) -> None:
    url = "/application/compatibility/permission-profile"
    with httpx.Client(base_url=phase0_server.url) as client:
        assert client.get(url).status_code == 401
        forged = client.get(
            url,
            headers={
                **_headers(phase0_server, phase0_server.control_token),
                "host": "example.test",
            },
        )
        assert forged.status_code == 400
        invalid = client.put(
            url,
            json={"profile": "full_access", "expected_revision": True, "extra": "no"},
            headers=_headers(phase0_server, phase0_server.control_token),
        )
        assert invalid.status_code == 400
    assert _profile(phase0_server) == {"profile": "ask_user", "revision": 0}


def test_control_and_internal_roles_are_separate_and_preflight_is_narrow(
    phase0_server: TestAgentServer,
) -> None:
    url = "/application/compatibility/permission-profile"
    with httpx.Client(base_url=phase0_server.url) as client:
        control = client.put(
            url,
            json={"profile": "auto_review", "expected_revision": 0},
            headers=_headers(phase0_server, phase0_server.control_token),
        )
        assert control.status_code == 200
        assert client.get(
            "/store/items",
            headers=_headers(phase0_server, phase0_server.control_token),
        ).status_code == 403
        preflight = client.options(
            url,
            headers={
                "origin": "http://127.0.0.1:3001",
                "access-control-request-method": "GET",
                "access-control-request-headers": "authorization, content-type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:3001"
        denied = client.options(
            url,
            headers={
                "origin": "https://example.test",
                "access-control-request-method": "GET",
            },
        )
        # Starlette's outer CORS middleware rejects an untrusted origin before
        # the compatibility boundary sees the preflight.  Its documented
        # rejection status is 400; the important contract is that no CORS
        # permission is granted.
        assert denied.status_code == 400
        assert "access-control-allow-origin" not in denied.headers
    assert _profile(phase0_server) == {"profile": "auto_review", "revision": 1}
