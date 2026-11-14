"""Validate the portable MCP descriptor and its matching authorization metadata."""

from ipaddress import ip_address
import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict

from ..package.manifest import package_path


class RemoteAuth(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["none", "oauth"]
    clientId: str | None = None
    scopes: list[str] | None = None


def validate_servers(manifest: dict, config: dict) -> dict[str, dict]:
    servers = config.get("mcpServers", {})
    extension = manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
    remotes = extension.get("remoteMcp", {})
    if not isinstance(servers, dict) or not isinstance(remotes, dict):
        raise ValueError("invalidMcpDeclaration")
    remote_names = set()
    for name, server in servers.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", name) or not isinstance(server, dict):
            raise ValueError("invalidMcpDeclaration")
        if server.get("type") == "stdio":
            command = server.get("command", "")
            if not isinstance(command, str) or not command.startswith("./"):
                raise ValueError("invalidMcpCommand")
            package_path(command[2:])
            if set(server) - {"type", "command", "args"}:
                raise ValueError("invalidMcpDeclaration")
            args = server.get("args", [])
            if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
                raise ValueError("invalidMcpCommand")
            continue
        if server.get("type") != "streamable-http" or set(server) - {"type", "url", "headers"}:
            raise ValueError("invalidMcpDeclaration")
        endpoint = server.get("url")
        if not isinstance(endpoint, str):
            raise ValueError("invalidMcpUrl")
        url = urlsplit(endpoint)
        if url.scheme != "https" or not url.hostname or url.username is not None or url.fragment:
            raise ValueError("invalidMcpUrl")
        try:
            address = ip_address(url.hostname)
        except ValueError:
            if "." not in url.hostname or url.hostname.endswith((".localhost", ".local")):
                raise ValueError("invalidMcpUrl")
        else:
            if not address.is_global:
                raise ValueError("invalidMcpUrl")
        headers = server.get("headers", {})
        if not isinstance(headers, dict) or any(
            key.lower() in {"authorization", "proxy-authorization", "cookie"}
            or not isinstance(value, str)
            for key, value in headers.items()
        ):
            raise ValueError("invalidMcpHeaders")
        remote_names.add(name)
        auth = RemoteAuth.model_validate(remotes.get(name))
        if auth.type == "none":
            if set(remotes[name]) != {"type"}:
                raise ValueError("invalidRemoteAuth")
        elif auth.type != "oauth" or ("clientId" in remotes[name] and not (auth.clientId or "").strip()):
            raise ValueError("invalidRemoteAuth")
        if auth.scopes is not None and (
            any(not scope.strip() for scope in auth.scopes) or len(set(auth.scopes)) != len(auth.scopes)
        ):
            raise ValueError("invalidRemoteAuth")
    if remote_names != remotes.keys():
        raise ValueError("invalidRemoteAuth")
    return servers
