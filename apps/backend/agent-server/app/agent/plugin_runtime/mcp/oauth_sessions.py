"""Use the standard MCP OAuth client from the local plugin manager."""

import asyncio
import os
import webbrowser
from contextlib import asynccontextmanager
from urllib.parse import parse_qs, urlsplit

import httpx2

from .oauth import InstallationAuthorization, LoopbackCallback, public_client
from .transport import connect_https


class OAuthSessions:
    def __init__(self):
        self.tasks: dict[tuple[str, str, str], asyncio.Task] = {}
        self.states: dict[tuple[str, str, str], str] = {}

    def start(self, identity, declaration, auth, changed):
        if identity in self.tasks:
            return
        self.states[identity] = "authorizing"
        task = asyncio.create_task(self._authorize(identity, declaration, auth, changed))
        self.tasks[identity] = task
        task.add_done_callback(lambda _: self.tasks.pop(identity, None))

    async def _authorize(self, identity, declaration, auth, changed):
        resource = declaration["url"]
        try:
            async with LoopbackCallback("/mcp/oauth/callback") as callback:
                expected_state = ""

                async def open_browser(url):
                    nonlocal expected_state
                    parsed = urlsplit(url)
                    if parsed.scheme != "https" or parsed.username is not None:
                        raise ValueError("invalidOAuthAuthorizationUrl")
                    expected_state = parse_qs(parsed.query)["state"][0]
                    callback.expected_state = lambda: expected_state
                    if not await asyncio.to_thread(webbrowser.open, url):
                        raise ValueError("oauthBrowserUnavailable")

                storage = InstallationAuthorization.windows(identity[0], identity[1], resource, "local-user")
                provider = public_client(
                    resource, callback.url, storage, registered_id=auth.get("clientId"),
                    metadata_url=os.environ.get("PLUGIN_OAUTH_CLIENT_METADATA_URL") or None,
                    redirect_handler=open_browser, callback_handler=callback.wait, scopes=auth.get("scopes", ()),
                )
                timeout = httpx2.Timeout(30, read=195)
                async with httpx2.AsyncClient(auth=provider, timeout=timeout, follow_redirects=False) as client:
                    response = await client.post(resource, json={
                        "jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                                   "clientInfo": {"name": "OpenDesign", "version": "1"}},
                    }, headers={"Accept": "application/json, text/event-stream"})
                    response.raise_for_status()
                if await storage.get_tokens() is None:
                    raise ValueError("oauthAuthorizationUnavailable")
            self.states[identity] = "authorized"
            changed()
        except Exception:
            self.states[identity] = "authorizationFailed"

    @asynccontextmanager
    async def connect(self, identity, declaration, auth):
        resource = declaration["url"]
        storage = InstallationAuthorization.windows(identity[0], identity[1], resource, "local-user")
        if await storage.get_tokens() is None:
            raise ValueError("mcpAuthorizationRequired")

        async def authorize_required(_url):
            raise ValueError("mcpAuthorizationRequired")

        async with LoopbackCallback("/mcp/oauth/callback") as callback:
            provider = public_client(resource, callback.url, storage, registered_id=auth.get("clientId"),
                                     redirect_handler=authorize_required, scopes=auth.get("scopes", ()))
            async with httpx2.AsyncClient(auth=provider, follow_redirects=False) as client:
                async with connect_https(resource, client) as tools:
                    yield tools

    def clear(self, installation_id, declarations):
        for identity, declaration in declarations:
            task = self.tasks.get(identity)
            if task is not None:
                task.cancel()
            self.states.pop(identity, None)
            InstallationAuthorization.windows(installation_id, identity[1], declaration["url"], "local-user").clear()

    async def close(self):
        tasks = tuple(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
