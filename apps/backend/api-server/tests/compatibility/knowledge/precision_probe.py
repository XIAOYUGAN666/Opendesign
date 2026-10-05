"""Test-only characterization of the documented Precision batch and ZIP contracts."""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def validate_cdn_override(value: str | None) -> str | None:
    if not value:
        return None
    address = ipaddress.ip_address(value)
    if not address.is_global:
        raise ValueError("CDN test override must be a public IP address")
    return str(address)


class PrecisionProbe:
    def __init__(self, token: str, *, api: httpx.Client | None = None):
        self._token = token
        self._api = api or httpx.Client(timeout=30, trust_env=False)
        self._owns_api = api is None

    def close(self):
        if self._owns_api:
            self._api.close()

    def submit(self, source, *, model, pages):
        from mineru import FileParam, MinerU

        data_id = uuid4().hex
        with MinerU(self._token) as sdk:
            batch_id = sdk.submit(
                str(source),
                model=model,
                pages=pages,
                file_params={str(source): FileParam(data_id=data_id)},
            )
        return batch_id, data_id

    def submit_url(self, url: str):
        data_id = uuid4().hex
        response = self._api.post(
            "https://mineru.net/api/v4/extract/task",
            headers={"Authorization": "Bearer " + self._token},
            json={"url": url, "model_version": "MinerU-HTML", "data_id": data_id},
        )
        response.raise_for_status()
        body = response.json()
        if body.get("code") != 0:
            raise ValueError("Precision URL submission failed")
        task_id = body["data"]["task_id"]
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("missing task identity")
        return task_id, data_id

    def task_result(self, task_id: str, data_id: str):
        response = self._api.get(
            f"https://mineru.net/api/v4/extract/task/{task_id}",
            headers={"Authorization": "Bearer " + self._token},
        )
        response.raise_for_status()
        body = response.json()
        if body.get("code") != 0:
            raise ValueError("Precision URL query failed")
        result = body["data"]
        if result.get("task_id") != task_id or result.get("data_id") != data_id:
            raise ValueError("task or document identity mismatch")
        return result

    def batch_result(self, batch_id: str, data_id: str):
        response = self._api.get(
            f"https://mineru.net/api/v4/extract-results/batch/{batch_id}",
            headers={"Authorization": "Bearer " + self._token},
        )
        response.raise_for_status()
        body = response.json()
        if body.get("code") != 0:
            from mineru.exceptions import raise_for_code

            raise_for_code(body.get("code", -1), "Precision batch query failed")
        data = body["data"]
        if data.get("batch_id") != batch_id:
            raise ValueError("batch identity mismatch")
        rows = data.get("extract_result", [])
        if not rows:
            return None
        # This probe submits exactly one document. No filename/order guessing.
        if len(rows) != 1 or rows[0].get("data_id") != data_id:
            raise ValueError("document identity mismatch or ambiguity")
        return rows[0]

    def download(self, url: str) -> bytes:
        return asyncio.run(self._download(url))

    async def _download(self, url: str) -> bytes:
        import aiohttp
        from aiohttp.abc import AbstractResolver

        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "cdn-mineru.openxlab.org.cn"
            or parsed.port not in {None, 443}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise ValueError("unapproved Precision artifact origin")
        override = validate_cdn_override(os.environ.get("KNOWLEDGE_TEST_CDN_IP"))

        class CdnResolver(AbstractResolver):
            async def resolve(self, host, port=0, family=socket.AF_INET):
                if host != "cdn-mineru.openxlab.org.cn" or override is None:
                    raise ValueError("unexpected CDN test resolution")
                return [
                    {
                        "hostname": host,
                        "host": override,
                        "port": port,
                        "family": socket.AF_INET6 if ":" in override else socket.AF_INET,
                        "proto": 0,
                        "flags": 0,
                    }
                ]

            async def close(self):
                pass

        connector = aiohttp.TCPConnector(resolver=CdnResolver() if override else None)
        timeout = aiohttp.ClientTimeout(total=120, connect=15, sock_read=30)
        # Keep the official hostname/SNI and certificate verification. Never send API auth.
        async with (
            aiohttp.ClientSession(
                connector=connector, timeout=timeout, trust_env=False, auto_decompress=False
            ) as session,
            session.get(url, allow_redirects=False) as response,
        ):
            if response.status != 200:
                raise ValueError("Precision artifact download failed")
            output = bytearray()
            async for block in response.content.iter_chunked(64 * 1024):
                if len(output) + len(block) > 256 * 1024 * 1024:
                    raise ValueError("compatibility archive exceeds bounded download")
                output.extend(block)
            return bytes(output)
