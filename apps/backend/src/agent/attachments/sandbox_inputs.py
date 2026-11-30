"""Copies are disposable execution inputs, never the authoritative originals."""

import asyncio
import hashlib
from src.agent.attachments.client import AttachmentError


class AttachmentSandboxInputs:
    def __init__(self, client, scope):
        self.client, self.scope = client, scope
        self._prepared = set()
        self._lock = asyncio.Lock()

    async def _matches(self, backend, key, path, size):
        if key not in self._prepared:
            return False
        copies = await backend.adownload_files([path])
        if (
            len(copies) == 1
            and not copies[0].error
            and copies[0].content is not None
            and len(copies[0].content) == size
            and hashlib.sha256(copies[0].content).hexdigest() == key[2]
        ):
            return True
        self._prepared.discard(key)
        return False

    async def _upload(self, backend, key, path, data):
        results = await backend.aupload_files([(path, data)])
        if len(results) != 1 or results[0].error or results[0].path != path:
            raise AttachmentError("ATTACHMENT_EXECUTION_INPUT_FAILED")
        self._prepared.add(key)

    async def prepare(self, session):
        async with self._lock:
            generation = session.managed.record.generation
            directory = await self.client.directory(self.scope)
            # A single execution setup is bounded; no partial setup proceeds to execute.
            input_bytes = sum(view.size_bytes for view in directory.attachments)
            if input_bytes > 100 * 1024 * 1024:
                raise AttachmentError("ATTACHMENT_EXECUTION_INPUT_BUDGET", 413)
            for view in directory.attachments:
                key = (generation, view.id, view.sha256.root if view.sha256 else None)
                backend = session.managed.backend
                if not await self._matches(backend, key, view.path, view.size_bytes):
                    data = await self.client.verified_download(self.scope, view)
                    await self._upload(backend, key, view.path, data)
                extraction = view.extraction
                if extraction.status == "ready" and extraction.path and extraction.extraction_id:
                    derived = await self.client.extraction_content(
                        self.scope, view.id, extraction.extraction_id
                    )
                    input_bytes += len(derived)
                    if input_bytes > 100 * 1024 * 1024:
                        raise AttachmentError("ATTACHMENT_EXECUTION_INPUT_BUDGET", 413)
                    derived_key = (
                        generation,
                        extraction.extraction_id,
                        hashlib.sha256(derived).hexdigest(),
                    )
                    if not await self._matches(backend, derived_key, extraction.path, len(derived)):
                        await self._upload(backend, derived_key, extraction.path, derived)
