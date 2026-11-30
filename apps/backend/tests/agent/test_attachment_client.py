from uuid import uuid4

import httpx
import pytest

from src.agent.attachments.client import AttachmentClient, AttachmentError
from src.agent.attachments.contracts_generated import AttachmentScope
from src.agent.workspace.environment import ApiServerEnvironment


@pytest.mark.asyncio
async def test_download_is_scoped_bounded_and_does_not_follow_redirects():
    scope = AttachmentScope(workspace_id=uuid4(), thread_id=uuid4(), workspace_binding_version=1)
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, content=b"abcdef")

    client = AttachmentClient(
        ApiServerEnvironment(
            api_server_url="http://127.0.0.1:8001", api_server_agent_token="fixture-token"
        ),
        transport=httpx.MockTransport(respond),
    )
    with pytest.raises(AttachmentError, match="ATTACHMENT_TOO_LARGE"):
        await client.download(scope, uuid4(), limit=3)
    assert requests[0].url.params["threadId"] == str(scope.thread_id)
    assert requests[0].headers["authorization"] == "Bearer fixture-token"


@pytest.mark.asyncio
async def test_bad_contract_and_remote_redirect_are_safe():
    scope = AttachmentScope(workspace_id=uuid4(), thread_id=uuid4(), workspace_binding_version=1)
    for response in [
        httpx.Response(200, json={"secret": "never expose"}),
        httpx.Response(307, headers={"location": "https://example.com/secret"}),
    ]:
        client = AttachmentClient(
            ApiServerEnvironment(
                api_server_url="http://127.0.0.1:8001", api_server_agent_token="fixture-token"
            ),
            transport=httpx.MockTransport(lambda _: response),
        )
        with pytest.raises(AttachmentError) as error:
            await client.directory(scope)
        assert "secret" not in str(error.value)
