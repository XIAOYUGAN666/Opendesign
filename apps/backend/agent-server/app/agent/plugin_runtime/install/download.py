"""Fetch an official archive into a transaction-owned file."""

import hashlib
import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..package.manifest import MarketRelease

_MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024


async def download_archive(client: httpx.AsyncClient, release: MarketRelease, target: Path) -> None:
    repository = OFFICIAL_REPOSITORY_IDENTITY.removeprefix("github:")
    url = httpx.URL(release.archive_url)
    if url.host != "github.com" or not url.path.startswith(f"/{repository}/releases/download/"):
        raise ValueError("invalidArchiveSource")
    target.parent.mkdir(parents=True, exist_ok=True)
    checksum = hashlib.sha256()
    try:
        for _ in range(4):
            async with client.stream("GET", url, follow_redirects=False) as response:
                if response.is_redirect:
                    redirect = urlsplit(response.headers.get("location", ""))
                    if (redirect.scheme != "https" or redirect.hostname not in
                            {"release-assets.githubusercontent.com", "objects.githubusercontent.com"}
                            or redirect.username is not None or redirect.fragment):
                        raise ValueError("invalidArchiveSource")
                    url = httpx.URL(redirect.geturl())
                    continue
                response.raise_for_status()
                count = 0
                with target.open("xb") as stream:
                    async for block in response.aiter_bytes(256 * 1024):
                        count += len(block)
                        if count > _MAX_ARCHIVE_BYTES:
                            raise ValueError("archiveTooLarge")
                        checksum.update(block)
                        stream.write(block)
                    stream.flush()
                    os.fsync(stream.fileno())
                if f"sha256:{checksum.hexdigest()}" != release.archive_digest:
                    raise ValueError("archiveDigestMismatch")
                return
        raise ValueError("invalidArchiveSource")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
