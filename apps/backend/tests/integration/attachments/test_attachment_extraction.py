import time
from concurrent.futures import ThreadPoolExecutor

from tests.integration.attachments.test_attachment_api import attachment_client, upload
from tests.integration.workspaces.test_workspace_runtime_binding import AGENT_TOKEN, PUBLIC_TOKEN, _headers

__all__ = ["attachment_client"]


def test_duplicate_ensure_shares_durable_job_and_preserves_original(attachment_client):
    client, scope = attachment_client
    attachment_id = upload(client, scope, b"<h1>known derived value</h1>", "known.html")
    client.post(f"/api/v1/attachments/{attachment_id}/seal", headers=_headers(PUBLIC_TOKEN))
    client.post(
        "/api/internal/v1/attachments/claims",
        headers=_headers(AGENT_TOKEN),
        json={
            "scope": scope,
            "claim": {"messageId": "extract-1", "attachmentIds": [attachment_id]},
        },
    )
    url = f"/api/internal/v1/attachments/{attachment_id}/extractions"
    with ThreadPoolExecutor(max_workers=2) as executor:
        calls = [
            executor.submit(client.post, url, params=scope, headers=_headers(AGENT_TOKEN))
            for _ in range(2)
        ]
    first, second = [call.result() for call in calls]
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["extractionId"] == second.json()["extractionId"]
    result_url = url + "/" + first.json()["extractionId"]
    deadline = time.monotonic() + 75
    while time.monotonic() < deadline:
        result = client.get(result_url, params=scope, headers=_headers(AGENT_TOKEN))
        assert result.status_code == 200, result.text
        if result.json()["status"] not in {"pending", "running"}:
            break
        time.sleep(0.2)
    assert result.json()["status"] == "ready", result.text
    content = client.get(result_url + "/content", params=scope, headers=_headers(AGENT_TOKEN))
    assert "known derived value" in content.text
    original = client.get(
        f"/api/v1/attachments/{attachment_id}/content", headers=_headers(PUBLIC_TOKEN)
    )
    assert original.content == b"<h1>known derived value</h1>"
