from __future__ import annotations

import asyncio
from hashlib import sha256
from pathlib import Path, PurePosixPath, PureWindowsPath
from shutil import rmtree
from tempfile import gettempdir

from src.agent.attachments.client import AttachmentClient
from src.agent.attachments.contracts_generated import AttachmentScope
from src.agent.runtime.run_context import EffectiveRunContext


class NativeAttachmentInputs:
    """Stage the scoped original attachment bytes for a logical Windows run."""

    def __init__(
        self, client: AttachmentClient, scope: AttachmentScope, effective: EffectiveRunContext
    ) -> None:
        self._client = client
        self._scope = scope
        self._lock = asyncio.Lock()
        self._base = Path(gettempdir()).resolve() / "local-execution-inputs"
        self._directory = self._base / str(effective.logical_run_id)
        self._staged: str | None = None
        self._ready = False

    async def prepare(self) -> str | None:
        async with self._lock:
            if self._ready:
                return self._staged
            attachments = (await self._client.directory(self._scope)).attachments
            for view in attachments:
                if view.status != "referenced" or view.sha256 is None:
                    continue
                path = PurePosixPath(view.path.removeprefix("/attachments/"))
                if path.is_absolute() or any(
                    part in {".", ".."} or PureWindowsPath(part).name != part
                    or any(char in part for char in ('\\', ':', '\x00'))
                    for part in path.parts
                ):
                    raise ValueError("invalid attachment input path")
                destination = self._directory.joinpath(*path.parts)
                if not destination.resolve().is_relative_to(self._directory):
                    raise ValueError("attachment input escaped its directory")
                current = await asyncio.to_thread(_verified_file, destination, view.sha256.root)
                if not current:
                    data = await self._client.verified_download(self._scope, view)
                    await asyncio.to_thread(_stage_file, destination, data)
                self._staged = str(self._directory)
            self._ready = True
            return self._staged

    async def close(self) -> None:
        async with self._lock:
            owned = self._directory.resolve()
            if owned.parent == self._base.resolve() and owned.is_dir():
                await asyncio.to_thread(rmtree, owned)


def _verified_file(path: Path, checksum: str) -> bool:
    try:
        with path.open("rb") as source:
            digest = sha256()
            for chunk in iter(lambda: source.read(64 * 1024), b""):
                digest.update(chunk)
            return digest.hexdigest() == checksum
    except FileNotFoundError:
        return False


def _stage_file(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name("." + path.name + ".writing")
    with staging.open("wb") as destination:
        destination.write(content)
    staging.replace(path)
