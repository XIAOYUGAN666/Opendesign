"""Invoked by API integration tests in this unit's independent Python environment."""
import asyncio
import json
import os
from uuid import UUID
from src.agent.attachments.client import AttachmentClient
from src.agent.attachments.contracts_generated import AttachmentScope, ClaimRequest
from src.agent.workspace.environment import ApiServerEnvironment
from src.agent.attachments.backend import AttachmentBackend
from deepagents.backends import CompositeBackend, StateBackend
from deepagents.middleware.filesystem import FilesystemMiddleware
from langchain.tools import ToolRuntime


async def main():
    payload = json.loads(os.environ["ATTACHMENT_HTTP_FIXTURE"])
    client = AttachmentClient(ApiServerEnvironment(api_server_url=payload["url"], api_server_agent_token=payload["token"]))
    scope = AttachmentScope.model_validate(payload["scope"])
    identifier = UUID(payload["id"])
    claimed = await client.claim(scope, ClaimRequest(message_id="cross-unit-http", attachment_ids=[identifier]))
    assert claimed.attachments[0].status == "referenced"
    view = await client.metadata(scope, identifier)
    assert await client.verified_download(scope, view) == b"cross-unit attachment evidence"
    backend = AttachmentBackend(client, scope)
    middleware = FilesystemMiddleware(backend=CompositeBackend(default=StateBackend(), routes={"/attachments/": backend}), tools=["read_file"])
    tool = middleware.tools[0]
    runtime = ToolRuntime(state={"messages": []}, context=None, config={}, stream_writer=lambda _: None, tool_call_id="attachment-read", store=None)
    result = await tool.coroutine(file_path=view.path, runtime=runtime)
    assert "cross-unit attachment evidence" in str(result)
    print("Real API HTTP -> generated Agent client -> official read_file: passed")


asyncio.run(main())
