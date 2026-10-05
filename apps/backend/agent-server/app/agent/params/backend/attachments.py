"""Read-only API mount using the official Deep Agents backend contract."""

import asyncio
import base64

from deepagents.backends.protocol import (
    BackendProtocol,
    ReadResult,
    LsResult,
    GlobResult,
    GrepResult,
    WriteResult,
    EditResult,
    DeleteResult,
    FileUploadResponse,
    FileDownloadResponse,
)
from deepagents.backends.utils import (
    create_file_data,
    slice_read_response,
    compile_grep_include_glob,
    grep_matches_from_files,
)
from app.attachments.client import AttachmentError
from app.attachments.model_capabilities import MediaCapabilities


class AttachmentBackend(BackendProtocol):
    def __init__(self, client, scope):
        self.client, self.scope = client, scope

    async def _index(self):
        result = {}
        for view in (await self.client.directory(self.scope)).attachments:
            result[view.path.removeprefix("/attachments")] = (view, None)
            extraction = view.extraction
            if extraction.status == "ready" and extraction.path and extraction.extraction_id:
                result[extraction.path.removeprefix("/attachments")] = (
                    view,
                    extraction.extraction_id,
                )
        return result

    async def _bytes(self, path, *, bounded_tool_result=False):
        pair = (await self._index()).get(path)
        if pair is None:
            raise AttachmentError("ATTACHMENT_NOT_FOUND", 404)
        view, derived = pair
        if derived:
            return await self.client.extraction_content(
                self.scope, view.id, derived
            ), "text/markdown"
        if (
            bounded_tool_result
            and not view.mime_type.startswith("text/")
            and view.mime_type not in {"application/json", "application/xml"}
            and ((view.size_bytes + 2) // 3) * 4 > MediaCapabilities().encoded_budget
        ):
            raise AttachmentError("ATTACHMENT_TOOL_MEDIA_BUDGET_USE_ORIGINAL_EXECUTION", 413)
        return await self.client.verified_download(self.scope, view), view.mime_type

    async def aread(self, file_path, offset=0, limit=2000):
        try:
            data, mime = await self._bytes(file_path, bounded_tool_result=True)
            if mime.startswith("text/") or mime in {"application/json", "application/xml"}:
                return slice_read_response(create_file_data(data.decode("utf-8")), offset, limit)
            return ReadResult(
                file_data=create_file_data(base64.b64encode(data).decode(), encoding="base64")
            )
        except (AttachmentError, UnicodeError, ValueError) as error:
            return ReadResult(error=getattr(error, "category", "ATTACHMENT_UNREADABLE"))

    async def als(self, path):
        try:
            prefix = path.rstrip("/") + "/"
            entries = {}
            for name, (view, derived) in (await self._index()).items():
                if not name.startswith(prefix):
                    continue
                relative = name[len(prefix) :]
                child = prefix + relative.split("/")[0]
                is_dir = "/" in relative
                entries[child] = {"path": child + ("/" if is_dir else ""), "is_dir": is_dir}
                if not is_dir and not derived:
                    entries[child]["size"] = view.size_bytes
            return LsResult(entries=list(entries.values()))
        except AttachmentError as error:
            return LsResult(error=error.category)

    async def aglob(self, pattern, path=None):
        try:
            prefix = (path or "/").rstrip("/") + "/"
            match = compile_grep_include_glob(pattern)
            return GlobResult(
                matches=[
                    {"path": name, "is_dir": False}
                    for name in await self._index()
                    if name.startswith(prefix) and match(name[len(prefix) :])
                ]
            )
        except (AttachmentError, ValueError) as error:
            return GlobResult(error=getattr(error, "category", "ATTACHMENT_INVALID_PATH"))

    async def agrep(self, pattern, path=None, glob=None, *, max_count=None):
        try:
            files, remaining = {}, 4 * 1024 * 1024
            candidates = await self.aglob(glob or "*", path)
            if candidates.error:
                return GrepResult(error=candidates.error)
            for entry in candidates.matches or []:
                view, derived = (await self._index())[entry["path"]]
                if not derived and not view.mime_type.startswith("text/"):
                    continue
                if not derived and view.size_bytes > remaining:
                    return GrepResult(error="ATTACHMENT_SEARCH_BUDGET_EXCEEDED")
                data, _ = await self._bytes(entry["path"])
                remaining -= len(data)
                if remaining < 0:
                    return GrepResult(error="ATTACHMENT_SEARCH_BUDGET_EXCEEDED")
                files[entry["path"]] = create_file_data(data.decode("utf-8"))
            return grep_matches_from_files(files, pattern, path, glob, max_count=max_count)
        except (AttachmentError, UnicodeError) as error:
            return GrepResult(error=getattr(error, "category", "ATTACHMENT_UNREADABLE"))

    async def adownload_files(self, paths):
        results = []
        for path in paths:
            try:
                data, _ = await self._bytes(path)
                results.append(FileDownloadResponse(path=path, content=data, error=None))
            except AttachmentError:
                results.append(
                    FileDownloadResponse(path=path, content=None, error="file_not_found")
                )
        return results

    def read(self, file_path, offset=0, limit=2000):
        return asyncio.run(self.aread(file_path, offset, limit))

    def ls(self, path):
        return asyncio.run(self.als(path))

    def glob(self, pattern, path=None):
        return asyncio.run(self.aglob(pattern, path))

    def grep(self, pattern, path=None, glob=None, *, max_count=None):
        return asyncio.run(self.agrep(pattern, path, glob, max_count=max_count))

    def download_files(self, paths):
        return asyncio.run(self.adownload_files(paths))

    def write(self, file_path, content):
        return WriteResult(error="ATTACHMENT_READ_ONLY")

    def edit(self, file_path, old_string, new_string, replace_all=False):
        return EditResult(error="ATTACHMENT_READ_ONLY")

    def delete(self, file_path):
        return DeleteResult(error="ATTACHMENT_READ_ONLY")

    def upload_files(self, files):
        return [FileUploadResponse(path=path, error="permission_denied") for path, _ in files]
