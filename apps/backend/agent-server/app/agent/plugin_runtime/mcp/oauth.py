"""Public-client registration selection and one-use OAuth callback identity."""

import asyncio
import base64
import hashlib
import secrets
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlencode, urlsplit

from mcp.client.auth import OAuthClientProvider
from mcp.shared.auth import AuthorizationCodeResult, OAuthClientInformationFull, OAuthClientMetadata
from pydantic import AnyUrl

from .credentials import delete_target, read_target, write_target


def choose_registration(client_id: str | None, cimd: bool, dcr: bool) -> str:
    if client_id:
        return "provided"
    if cimd:
        return "cimd"
    if dcr:
        return "dcr"
    raise ValueError("oauthRegistrationUnavailable")


class PublicClientStorage:
    """Bind SDK persistence to a caller-owned installation and authorization store."""

    def __init__(self, storage, registered_id: str | None, redirect: str):
        self.storage = storage
        self.registered_id = registered_id
        self.redirect = redirect

    async def get_tokens(self):
        return await self.storage.get_tokens()

    async def set_tokens(self, tokens):
        await self.storage.set_tokens(tokens)

    async def get_client_info(self):
        if self.registered_id is not None:
            return OAuthClientInformationFull(
                client_id=self.registered_id, token_endpoint_auth_method="none",
                redirect_uris=[AnyUrl(self.redirect)],
            )
        return await self.storage.get_client_info()

    async def set_client_info(self, client_info):
        if client_info.client_secret or client_info.token_endpoint_auth_method not in (None, "none"):
            raise ValueError("oauthConfidentialClientUnsupported")
        await self.storage.set_client_info(client_info)


class InstallationAuthorization:
    def __init__(self, installation_id, server, resource, account, read, write, delete):
        identity = [installation_id, server, resource, account]
        self.key = hashlib.sha256(urlencode({"binding": identity}, doseq=True).encode()).hexdigest()
        self.read = read
        self.write = write
        self.delete = delete
        self.active = True

    @classmethod
    def windows(cls, installation_id, server, resource, account):
        def target(key):
            return "plugin-runtime/oauth/" + key

        return cls(
            installation_id, server, resource, account,
            lambda key: read_target(target(key)),
            lambda key, value: write_target(target(key), value.encode("utf-8")),
            lambda key: delete_target(target(key)),
        )

    async def get_tokens(self):
        from mcp.shared.auth import OAuthToken

        value = self.read(self.key + ".tokens") if self.active else None
        return OAuthToken.model_validate_json(value) if value is not None else None

    async def set_tokens(self, tokens):
        if not self.active:
            raise ValueError("staleAuthorization")
        self.write(self.key + ".tokens", tokens.model_dump_json())

    async def get_client_info(self):
        value = self.read(self.key + ".client") if self.active else None
        return OAuthClientInformationFull.model_validate_json(value) if value is not None else None

    async def set_client_info(self, client_info):
        if not self.active:
            raise ValueError("staleAuthorization")
        self.write(self.key + ".client", client_info.model_dump_json())

    def clear(self):
        self.active = False
        self.delete(self.key + ".tokens")
        self.delete(self.key + ".client")


def public_client(
    resource, redirect, storage, *, registered_id=None, metadata_url=None,
    redirect_handler=None, callback_handler=None, scopes=(),
):
    if urlsplit(resource).scheme != "https":
        raise ValueError("invalidMcpUrl")
    loopback = urlsplit(redirect)
    if loopback.scheme != "http" or loopback.hostname != "127.0.0.1":
        raise ValueError("invalidOAuthRedirect")
    metadata = OAuthClientMetadata(
        redirect_uris=[AnyUrl(redirect)], token_endpoint_auth_method="none",
        client_name="OpenDesign", scope=" ".join(scopes) or None,
    )
    return OAuthClientProvider(
        resource, metadata, PublicClientStorage(storage, registered_id, redirect),
        redirect_handler=redirect_handler, callback_handler=callback_handler,
        client_metadata_url=None if registered_id else metadata_url,
    )


class LoopbackCallback:
    def __init__(self, path: str, expected_state=None):
        self.path = path
        self.expected_state = expected_state
        self.server = None
        self.result = None

    async def __aenter__(self):
        self.result = asyncio.get_running_loop().create_future()
        self.server = await asyncio.start_server(self._request, "127.0.0.1", 0, limit=8192)
        port = self.server.sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{port}{self.path}"
        return self

    async def __aexit__(self, *_):
        self.server.close()
        await self.server.wait_closed()
        self.result.cancel()

    async def wait(self):
        return await asyncio.wait_for(asyncio.shield(self.result), 180)

    async def _request(self, reader, writer):
        status = "400 Bad Request"
        try:
            request = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
            method, target, _ = request.split(b"\r\n", 1)[0].decode("ascii").split(" ")
            url = urlsplit(target)
            query = parse_qs(url.query, strict_parsing=True)
            if (
                method == "GET" and not url.netloc and url.path == self.path
                and all(len(value) == 1 for value in query.values())
                and "code" in query and "state" in query and not self.result.done()
                and (self.expected_state is None or secrets.compare_digest(
                    self.expected_state(), query["state"][0]
                ))
            ):
                self.result.set_result(AuthorizationCodeResult(
                    code=query["code"][0], state=query["state"][0],
                    iss=query.get("iss", [None])[0],
                ))
                status = "200 OK"
        except (ValueError, OSError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass
        finally:
            writer.write(
                f"HTTP/1.1 {status}\r\nContent-Length: 0\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n".encode("ascii")
            )
            writer.close()


@dataclass(slots=True)
class AuthorizationFlow:
    installation_id: str
    server: str
    resource: str
    issuer: str
    state: str = field(repr=False)
    verifier: str = field(repr=False)
    consumed: bool = False

    @classmethod
    def create(cls, installation_id: str, server: str, resource: str, issuer: str):
        return cls(installation_id, server, resource, issuer,
                   secrets.token_urlsafe(32), secrets.token_urlsafe(48))

    def authorization_url(self, endpoint, client_id, redirect_uri, scopes=()):
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(self.verifier.encode("ascii")).digest()
        ).decode("ascii").rstrip("=")
        parameters = {
            "response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri,
            "resource": self.resource, "state": self.state,
            "code_challenge_method": "S256", "code_challenge": challenge,
        }
        if scopes:
            parameters["scope"] = " ".join(scopes)
        return endpoint + ("&" if "?" in endpoint else "?") + urlencode(parameters)

    def validate_callback(self, installation_id: str, state: str, issuer: str | None):
        if self.consumed or installation_id != self.installation_id:
            raise ValueError("staleAuthorization")
        if not secrets.compare_digest(self.state, state) or issuer != self.issuer:
            raise ValueError("invalidAuthorizationCallback")
        self.consumed = True
