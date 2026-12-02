"""Fetch an official archive into a transaction-owned file."""

import asyncio
import os
import re
from collections.abc import Callable
from pathlib import Path
from time import monotonic
from typing import Literal
from urllib.parse import urlsplit

import httpx

from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..package.manifest import MarketRelease

_MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
_RECOVERY_RANGE_BYTES = 2 * 1024 * 1024
_CONTENT_RANGE = re.compile(r"bytes (\d+)-(\d+)/(\d+)", re.ASCII)

DownloadStatus = Literal["downloading", "reconnecting", "restarting"]
DownloadProgress = Callable[[int, int | None, DownloadStatus], None]


async def _disk_io[**P, T](function: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> T:
    # Cancellation must settle an in-flight write before the next attempt reads
    # the file size or a progress callback writes the operation record.
    work = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    try:
        return await asyncio.shield(work)
    except asyncio.CancelledError:
        while not work.done():
            try:
                await asyncio.shield(work)
            except asyncio.CancelledError:
                continue
            except Exception:  # noqa: BLE001 - Settle the worker before propagating cancellation.
                break
        if not work.cancelled():
            work.exception()
        raise


def archive_offset(target: Path) -> int:
    try:
        return target.stat().st_size
    except FileNotFoundError:
        return 0


async def download_official_archive(
    release: MarketRelease, target: Path, on_progress: DownloadProgress | None = None,
) -> None:
    timeout = httpx.Timeout(60, connect=10)
    total = None

    def progress(count: int, length: int | None, status: DownloadStatus) -> None:
        nonlocal total
        total = length
        if on_progress is not None:
            on_progress(count, length, status)

    for trust_env in (True, False):
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=trust_env) as client:
                await download_archive(client, release, target, progress)
            return
        except (httpx.NetworkError, httpx.TimeoutException, httpx.ProxyError, httpx.RemoteProtocolError):
            pass
        except httpx.HTTPStatusError as error:
            if error.response.status_code not in {403, 408, 429, 500, 502, 503, 504}:
                raise
        if on_progress is not None:
            await _disk_io(on_progress, await asyncio.to_thread(archive_offset, target), total, "reconnecting")

    # Some networks can deliver small ranges while repeatedly interrupting the
    # open-ended transfer. Keep the existing prefix and recover through the proxy.
    async with httpx.AsyncClient(timeout=timeout) as client:
        await download_archive(client, release, target, progress, segment_size=_RECOVERY_RANGE_BYTES)


async def download_archive(
    client: httpx.AsyncClient, release: MarketRelease, target: Path,
    on_progress: DownloadProgress | None = None, *, segment_size: int | None = None,
) -> None:
    repository = OFFICIAL_REPOSITORY_IDENTITY.removeprefix("github:")
    url = httpx.URL(release.archive_url)
    if (url.scheme != "https" or url.host != "github.com" or url.userinfo
            or not url.path.startswith(f"/{repository}/releases/download/")):
        raise ValueError("invalidArchiveSource")
    await asyncio.to_thread(target.parent.mkdir, parents=True, exist_ok=True)
    offset = await asyncio.to_thread(archive_offset, target)
    if offset > _MAX_ARCHIVE_BYTES:
        raise ValueError("archiveTooLarge")
    origin = url
    status: DownloadStatus = "downloading"
    redirects = 0
    previous_total: int | None = None
    total: int | None
    expected_end: int | None
    try:
        while True:
            headers = {"Accept-Encoding": "identity"}
            requested_end = offset + segment_size - 1 if segment_size is not None else None
            if offset or requested_end is not None:
                headers["Range"] = f"bytes={offset}-{'' if requested_end is None else requested_end}"
            async with client.stream("GET", url, headers=headers, follow_redirects=False) as response:
                if response.is_redirect:
                    redirect = urlsplit(response.headers.get("location", ""))
                    if (redirects == 3 or redirect.scheme != "https" or redirect.hostname not in
                            {"release-assets.githubusercontent.com", "objects.githubusercontent.com"}
                            or redirect.username is not None or redirect.fragment):
                        raise ValueError("invalidArchiveSource")
                    url = httpx.URL(redirect.geturl())
                    redirects += 1
                    continue
                length = response.headers.get("content-length", "")
                length = int(length) if length.isascii() and length.isdecimal() else None
                encoding = response.headers.get("content-encoding", "identity").lower()
                if "Range" in headers and response.status_code in {206, 416}:
                    if (offset and response.status_code == 416
                            and previous_total in (None, offset)
                            and response.headers.get("content-range") == f"bytes */{offset}"):
                        # The previous connection ended after the last write.
                        # Staging still verifies the entire file against the signed digest.
                        return
                    byte_range = _response_range(response, offset, length, requested_end)
                    if byte_range is None or encoding != "identity":
                        if segment_size is not None:
                            raise httpx.RemoteProtocolError("invalidArchiveRange")
                        await _disk_io(target.unlink, True)
                        if on_progress is not None:
                            await _disk_io(on_progress, 0, None, "restarting")
                        status, offset, url, redirects = "restarting", 0, origin, 0
                        continue
                    end, total = byte_range
                    if previous_total is not None and total != previous_total:
                        raise ValueError("invalidArchiveResponse")
                    expected_end = end + 1
                else:
                    response.raise_for_status()
                    if response.status_code != 200 or encoding != "identity":
                        raise ValueError("invalidArchiveResponse")
                    total = length
                    expected_end = total
                    if offset:
                        status, offset = "restarting", 0
                await _write_response(response, target, offset, total, expected_end, status, on_progress)
                if expected_end is None or expected_end == total:
                    return
                # A bounded range has completed. Follow the authorized origin for
                # the next range so the CDN redirect can be refreshed.
                offset, previous_total = expected_end, total
                status, url, redirects = "downloading", origin, 0
    except (OSError, ValueError):
        await _disk_io(target.unlink, True)
        raise


def _response_range(
    response: httpx.Response, offset: int, length: int | None, requested_end: int | None,
) -> tuple[int, int] | None:
    match = _CONTENT_RANGE.fullmatch(response.headers.get("content-range", ""))
    if response.status_code != 206 or match is None:
        return None
    start, end, total = map(int, match.groups())
    if start != offset or not start <= end < total <= _MAX_ARCHIVE_BYTES:
        return None
    if (requested_end is None and end != total - 1) or (requested_end is not None and end > requested_end):
        return None
    if length is not None and length != end - start + 1:
        return None
    return end, total


async def _write_response(
    response: httpx.Response, target: Path, offset: int, total: int | None,
    expected_end: int | None, status: DownloadStatus, on_progress: DownloadProgress | None,
) -> None:
    if total is not None and total > _MAX_ARCHIVE_BYTES:
        raise ValueError("archiveTooLarge")
    count = offset
    report_at = 0.0
    with target.open("ab" if offset else "wb", buffering=0) as stream:
        if on_progress is not None:
            await _disk_io(on_progress, count, total, status)
        async for block in response.aiter_raw(256 * 1024):
            count += len(block)
            if count > _MAX_ARCHIVE_BYTES:
                raise ValueError("archiveTooLarge")
            if expected_end is not None and count > expected_end:
                raise ValueError("invalidArchiveResponse")
            if await _disk_io(stream.write, block) != len(block):
                raise OSError("incompleteArchiveWrite")
            now = monotonic()
            if on_progress is not None and now >= report_at and count != total:
                await _disk_io(on_progress, count, total, status)
                report_at = now + 1
        if expected_end is not None and count != expected_end:
            raise httpx.RemoteProtocolError("incompleteArchiveResponse")
        await _disk_io(os.fsync, stream.fileno())
