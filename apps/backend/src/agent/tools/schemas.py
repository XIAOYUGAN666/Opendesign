"""Authoritative, bounded web inputs and evidence; no provider response schema copy."""

from __future__ import annotations

import ipaddress
import re
import unicodedata
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import parse_qsl, unquote, urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


_SECRET_PARAMETERS = frozenset({
    "key", "apikey", "token", "accesstoken", "refreshtoken", "idtoken",
    "auth", "authorization", "password", "passwd", "secret", "clientsecret",
    "credential", "credentials", "signature", "sig", "code",
    "xamzcredential", "xamzsignature", "xamzsecuritytoken", "googcredential", "googsignature",
})
_LOCAL_SUFFIXES = ("localhost", "local", "internal", "intranet", "lan", "home", "home.arpa", "invalid", "test", "onion")


def validate_public_web_url(value: str) -> str:
    """Validate a public target literal, without claiming remote DNS/redirect control."""
    def reject() -> None:
        raise ValueError("url_not_allowed")

    if not isinstance(value, str) or not 1 <= len(value) <= 8192:
        reject()
    if "\\" in value or any(unicodedata.category(c) == "Cc" for c in unquote(value)):
        reject()
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        reject()
    if parsed.scheme not in {"http", "https"} or not host or parsed.username is not None or parsed.password is not None:
        reject()
    if value != value.strip() or "%" in parsed.netloc or (port is not None and port == 0):
        reject()
    try:
        host = host.encode("idna").decode("ascii").rstrip(".").lower()
    except UnicodeError:
        reject()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if any(host == suffix or host.endswith("." + suffix) for suffix in _LOCAL_SUFFIXES):
            reject()
        # Legacy inet_aton forms (integer, hex, octal, shortened dotted IP).
        if all(re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", part) for part in host.split(".")):
            reject()
        labels = host.split(".")
        if len(labels) < 2 or len(host) > 253 or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        ):
            reject()
    else:
        if not address.is_global or address.is_multicast or address.is_reserved or getattr(address, "ipv4_mapped", None) is not None:
            reject()
    for name, _ in parse_qsl(parsed.query, keep_blank_values=True):
        normalized = re.sub(r"[^a-z0-9]", "", name.lower())
        if normalized in _SECRET_PARAMETERS:
            reject()
    return value


class _WebContract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class WebSearchInput(_WebContract):
    query: str = Field(min_length=1, max_length=128)
    count: int = Field(default=8, ge=1, le=50)
    ori_question: str | None = Field(default=None, min_length=1, max_length=128)
    localization: str | None = Field(default=None, description="Public IP explicitly supplied by the user for this search.")

    @field_validator("localization")
    @classmethod
    def public_ip(cls, value: str | None) -> str | None:
        if value is not None:
            from ipaddress import ip_address

            parsed = ip_address(value)
            if not parsed.is_global or parsed.is_multicast or "%" in value:
                raise ValueError("invalid_parameters")
        return value

    @field_validator("query")
    @classmethod
    def nonblank_query(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("invalid_parameters")
        return value


class WebFetchInput(_WebContract):
    url: str = Field(min_length=1, max_length=8192)

    _public_url = field_validator("url")(validate_public_web_url)


class WebSearchResultItem(_WebContract):
    rerank_score: float = Field(ge=0, le=3)
    title: str
    url: str
    snippet: str
    summary: str
    content: Literal[""]
    site_name: str | None
    site_icon: str | None
    date: datetime | None
    authority: int = Field(ge=-1, le=4)

    _public_url = field_validator("url")(validate_public_web_url)


class WebSearchResult(_WebContract):
    operation: Literal["search"] = "search"
    query: str = Field(min_length=1, max_length=128)
    results: list[WebSearchResultItem] = Field(max_length=50)
    fetched_at: datetime


class WebFetchResult(_WebContract):
    operation: Literal["fetch"] = "fetch"
    url: str
    title: str
    content: str
    fetched_at: datetime
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    total_chars: int = Field(ge=0)
    start_char: int = Field(ge=0)
    end_char: int = Field(ge=0)
    next_start_char: int | None = Field(default=None, ge=0)

    _public_url = field_validator("url")(validate_public_web_url)


class WebReadArtifactV1(_WebContract):
    kind: Literal["web-read"] = "web-read"
    version: Literal[1] = 1
    result: Annotated[WebSearchResult | WebFetchResult, Field(discriminator="operation")]

    @field_validator("version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("invalid_version")
        return value
