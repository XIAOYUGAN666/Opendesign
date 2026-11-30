from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from fastapi import Request

from src.interfaces.api.dependencies import get_attachment_service
from tests.integration.attachments.test_attachment_api import attachment_client, upload
from tests.integration.workspaces.test_workspace_runtime_binding import PUBLIC_TOKEN, _headers

__all__ = ["attachment_client"]


def test_seal_remove_race_never_loses_sealed_original(attachment_client):
    client, scope = attachment_client
    attachment_id = upload(client, scope)
    base = f"/api/v1/attachments/{attachment_id}"
    with ThreadPoolExecutor(max_workers=2) as executor:
        sealed = executor.submit(client.post, base + "/seal", headers=_headers(PUBLIC_TOKEN))
        removed = executor.submit(client.delete, base, headers=_headers(PUBLIC_TOKEN))
    pair = (sealed.result().status_code, removed.result().status_code)
    assert pair in {(200, 409), (409, 204)}
    if pair[0] == 200:
        assert (
            client.get(base + "/content", headers=_headers(PUBLIC_TOKEN)).content
            == b"attachment known text"
        )


def test_uncertain_sealed_upload_survives_cleanup(attachment_client):
    client, scope = attachment_client
    sealed = upload(client, scope)
    reclaimable = upload(client, scope)
    client.post(f"/api/v1/attachments/{sealed}/seal", headers=_headers(PUBLIC_TOKEN))
    service = get_attachment_service(Request({"type": "http", "app": client.app}))
    count = client.portal.call(service.cleanup_unsealed, datetime.now(UTC) + timedelta(hours=25))
    assert count == 1
    assert (
        client.get(
            f"/api/v1/attachments/{sealed}/content", headers=_headers(PUBLIC_TOKEN)
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/attachments/{reclaimable}/content", headers=_headers(PUBLIC_TOKEN)
        ).status_code
        == 409
    )
