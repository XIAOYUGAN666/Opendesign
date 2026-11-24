"""Execute plugin management transactions independently of chat and runs."""

import asyncio
import json
import logging
import traceback
from dataclasses import asdict
from pathlib import Path
from threading import Event
from uuid import UUID, uuid4

import httpx

from ..configuration.store import atomic_write
from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..mcp.credentials import read_slot
from ..package.installed import installed_metadata
from ..package.manifest import MarketRelease
from ..package.trust import read_json
from ..store.installed import InstalledPackage
from .download import DownloadStatus, archive_offset, download_official_archive
from .recovery import _complete_replacement, apply_setup
from .remove import _remove_tree, clear_plugin_state, uninstall
from .setup import SetupCancelled, SetupOperation, SetupRequest, run_setup_step
from .settings_actions import SettingsActionRequest, SettingsActionResult, SettingsActions
from .stage import stage_archive


_LOGGER = logging.getLogger(__name__)


class PackageOperations:
    def __init__(self, runtime):
        self.runtime = runtime
        self.tasks: dict[str, asyncio.Task] = {}
        self.preparing: dict[str, Event] = {}
        self.downloading: dict[str, asyncio.Task] = {}
        self.verifying: set[str] = set()
        self.pause_requested: set[str] = set()
        self.uninstalling: set[str] = set()
        self.uninstall_previews: dict[str, tuple[str, str]] = {}
        self._submission = asyncio.Lock()

    def current(self, package_id: str) -> InstalledPackage | None:
        return self.runtime.installed.find("official", package_id)

    def _path(self, operation_id: str) -> Path:
        if UUID(hex=operation_id).hex != operation_id:
            raise ValueError("invalidOperationId")
        return self.runtime.layout.transactions / "operations" / f"{operation_id}.json"

    def read(self, operation_id: str) -> dict:
        record = read_json(self._path(operation_id).read_bytes())
        if record["state"] == "running" and operation_id not in self.tasks:
            reason = "pluginRestoreFailed" if record.get("discarding") else "pluginOperationInterrupted"
            return {**record, "state": "failed", "result": {"type": "failed", "reason": reason}}
        if record["state"] == "running" and operation_id in self.pause_requested:
            return {**record, "pauseRequested": True}
        return record

    def _write(self, record: dict, **values) -> None:
        record.update(values)
        atomic_write(self._path(record["id"]), json.dumps(record, ensure_ascii=False))

    async def start(self, package_id: str, action: str, version: str | None, preview_id: str | None = None) -> dict:
        async with self._submission:
            record = await asyncio.to_thread(self._start_record, package_id, action, version, preview_id)
            return self._schedule(record)

    def _start_record(self, package_id, action, version, preview_id):
        current = self.current(package_id)
        if action == "install" and current is not None:
            raise ValueError("pluginAlreadyInstalled")
        if action == "uninstall" and current is None:
            raise ValueError("installationUnavailable")
        release = current.release if action == "uninstall" else self.runtime.market.select(package_id, version)
        records = self.runtime.layout.transactions / "operations"
        for path in records.glob("*.json"):
            previous = read_json(path.read_bytes())
            if previous["release"]["package_id"] != package_id:
                continue
            if previous["id"] in self.tasks or previous["state"] == "selection":
                raise ValueError("pluginOperationInProgress")
        if action == "uninstall" and self.uninstall_previews.pop(package_id, None) != (preview_id, current.release.archive_digest):
            raise ValueError("uninstallPreviewRequired")
        previous = self.latest(package_id)
        if previous is not None:
            self._path(previous["id"]).with_suffix(".zip").unlink(missing_ok=True)
        record = {"id": uuid4().hex, "action": action, "release": asdict(release), "stage": "download",
                  "versionSelected": version is not None}
        self._write(record, state="running", result=None)
        return record

    async def resume(self, operation_id: str, selection_id: str | None, option_id: str | None) -> dict:
        async with self._submission:
            record = await asyncio.to_thread(self._resume_record, operation_id, selection_id, option_id)
            return self._schedule(record, selection_id, option_id)

    def _resume_record(self, operation_id, selection_id, option_id):
        record = self.read(operation_id)
        if record.get("discarding") or operation_id in self.tasks or record["state"] not in {"failed", "selection", "running", "cancelled", "discarded"}:
            raise ValueError("pluginOperationInProgress")
        package_id = record["release"]["package_id"]
        latest = self.latest(package_id)
        if latest is None or latest["id"] != operation_id:
            raise ValueError("stalePluginOperation")
        if any(identity != operation_id and self.read(identity)["release"]["package_id"] == package_id
               for identity in tuple(self.tasks)):
            raise ValueError("pluginOperationInProgress")
        if record["state"] == "selection" or (
            record["state"] == "cancelled" and (record.get("result") or {}).get("type") == "selection"
        ):
            result = record["result"]
            if selection_id != result["selectionRequestId"] or not any(option["id"] == option_id for option in result["options"]):
                raise ValueError("invalidSetupSelection")
        elif selection_id is not None or option_id is not None:
            raise ValueError("invalidSetupSelection")
        self._write(record, state="running", result=None)
        return record

    async def cancel(self, operation_id: str) -> dict:
        async with self._submission:
            download = self.downloading.get(operation_id)
            cancel = self.preparing.get(operation_id)
            if download is not None:
                if operation_id not in self.pause_requested:
                    self.pause_requested.add(operation_id)
                    download.cancel()
            elif cancel is not None or operation_id in self.verifying:
                self.pause_requested.add(operation_id)
                return await asyncio.to_thread(self.read, operation_id)
            else:
                return await asyncio.to_thread(self._cancel_record, operation_id)
            task = self.tasks[operation_id]
        await asyncio.shield(task)
        return await asyncio.to_thread(self.read, operation_id)

    def _cancel_record(self, operation_id):
        record = self.read(operation_id)
        if record.get("discarding") or operation_id in self.tasks or record["state"] not in {"selection", "failed"}:
            raise ValueError("pluginOperationInProgress")
        self._write(record, state="cancelled")
        return record

    async def discard(self, operation_id: str) -> dict:
        async with self._submission:
            record = await asyncio.to_thread(self._start_discard, operation_id)
            task = asyncio.create_task(self._discard(record))
            self.tasks[operation_id] = task
            task.add_done_callback(lambda _: self.tasks.pop(operation_id, None))
            return record.copy()

    def _start_discard(self, operation_id):
        record = self.read(operation_id)
        package_id = record["release"]["package_id"]
        latest = self.latest(package_id)
        if (record["action"] == "uninstall" or record["stage"] == "enable"
                or record["state"] not in {"cancelled", "failed", "selection"}
                or operation_id in self.tasks or latest is None or latest["id"] != operation_id):
            raise ValueError("pluginOperationInProgress")
        self._write(record, state="running", discarding=True, result=None)
        return record

    async def _discard(self, record):
        try:
            await asyncio.to_thread(self._restore_previous, record)
            await asyncio.to_thread(self._write, record, state="discarded", discarding=False, result=None)
            self.runtime.refresh_loaded_threads()
        except (ValueError, OSError):
            await asyncio.to_thread(self._write, record, state="failed", result={
                "type": "failed", "reason": "pluginRestoreFailed",
            })
        except asyncio.CancelledError:
            await asyncio.to_thread(self._write, record, state="failed", result={
                "type": "failed", "reason": "pluginRestoreFailed",
            })
            raise

    def _restore_previous(self, record):
        runtime = self.runtime
        layout = runtime.layout
        release = MarketRelease(**record["release"])
        current = self.current(release.package_id)
        marker = runtime.installed.replacement_path(release)
        setup_path = layout.transactions / release.marketplace / release.package_id / f"{record['id']}.setup.json"
        journal = setup_path.with_name(f"{release.version}.json")
        if marker.is_file() and read_json(marker.read_bytes())["target"] == release.archive_digest:
            setup = SetupOperation.open(setup_path, record["id"], release.version)
            if current is None:
                raise ValueError("stalePluginReplacement")
            if setup.state.get("stepId") == "prepare":
                if current.release != release:
                    restored = self._invoke(current, SetupRequest(record["id"], uuid4().hex, current.release.version, "prepare"))
                else:
                    restored = self._invoke(current, SetupRequest(record["id"], uuid4().hex, release.version, "uninstall"))
                    if restored.get("retained"):
                        raise ValueError("pluginRestoreFailed")
                if restored.get("type") != "completed":
                    raise ValueError("pluginRestoreFailed")
            if current.release == release:
                clear_plugin_state(
                    layout, release, credential_fields=self._release_slots(current),
                    credential_source=OFFICIAL_REPOSITORY_IDENTITY, preferences=runtime.preferences,
                    clear_authorization=lambda: runtime.clear_installation_authorization(current.installation_id),
                )
            else:
                _remove_tree(layout.package_cache(release), layout.root)
                marker.unlink(missing_ok=True)
        elif journal.is_file() and (current is None or current.release != release):
            _remove_tree(layout.package_cache(release), layout.root)
        elif current is not None and current.release == release and record["stage"] != "download":
            raise ValueError("pluginRestoreFailed")
        journal.unlink(missing_ok=True)
        setup_path.unlink(missing_ok=True)
        self._path(record["id"]).with_suffix(".zip").unlink(missing_ok=True)

    def _schedule(self, record, selection_id=None, option_id=None):
        operation_id = record["id"]
        task = asyncio.create_task(self._run(record, selection_id, option_id))
        self.tasks[operation_id] = task
        task.add_done_callback(lambda _: self.tasks.pop(operation_id, None))
        return record.copy()

    def latest(self, package_id: str) -> dict | None:
        return self.latest_operations().get(package_id)

    def latest_operations(self) -> dict[str, dict]:
        records = self.runtime.layout.transactions / "operations"
        latest = {}
        seen = set()
        entries = []
        for path in records.glob("*.json"):
            try:
                entries.append((path.stat().st_mtime_ns, path))
            except FileNotFoundError:
                continue
        for _, path in sorted(entries, reverse=True):
            try:
                record = self.read(path.stem)
            except FileNotFoundError:
                continue
            package_id = record["release"]["package_id"]
            if package_id in seen:
                continue
            seen.add(package_id)
            if record["action"] != "uninstall" or record["state"] != "completed":
                latest[package_id] = record
        return latest

    def _purge_old_operations(self, package_id: str, current_id: str) -> None:
        for path in self._path(current_id).parent.glob("*.json"):
            if path.stem != current_id and self.read(path.stem)["release"]["package_id"] == package_id:
                path.with_suffix(".zip").unlink(missing_ok=True)
                path.unlink(missing_ok=True)

    def _release_slots(self, current: InstalledPackage) -> tuple[str, ...]:
        fields = set()
        from ..package.manifest import package_path

        release = current.release
        root = self.runtime.layout.package_record(release).parent / ".credential-slots"
        slot_record = root / f"{release.package_id}.json"
        if slot_record.is_file():
            fields.update(field for field in read_json(slot_record.read_bytes())["fields"] if len(package_path(field)) == 1)
        metadata = installed_metadata(self.runtime.layout, current)
        native = metadata.manifest.get("extensions", {}).get("io.github.xiaoyugan666.native", {})
        for slot in native.get("secretSlots", []):
            field = slot["fieldId"]
            if len(package_path(field)) == 1:
                fields.add(field)
        return tuple(sorted(fields))

    def _remember_slots(self, package: InstalledPackage) -> None:
        fields = self._release_slots(package)
        if fields:
            release = package.release
            root = self.runtime.layout.package_record(release).parent / ".credential-slots"
            atomic_write(root / f"{release.package_id}.json", json.dumps({"fields": fields}))

    def _invoke(self, package: InstalledPackage, request: SetupRequest, on_progress=None, cancel=None, *, timeout=180) -> dict:
        layout = self.runtime.layout
        metadata = installed_metadata(layout, package)
        release = package.release
        setup = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("setup")
        if setup is None:
            return {"type": "completed", "components": []}
        entry = setup["command"]
        field = setup.get("credentialSlots", {}).get(request.step_id)
        secret = None
        if field is not None:
            secret = read_slot(OFFICIAL_REPOSITORY_IDENTITY, release.package_id, field)
            if secret is None:
                return {
                    "type": "failed", "reason": "credentialMissing",
                    "message": "请在设置中填写所需凭据。",
                }
        data_directory = layout.package_data(release)
        return run_setup_step(
            request, entry=entry, entry_digest=metadata.files[entry], cwd=metadata.root,
            data_directory=data_directory,
            timeout=timeout, args=tuple(setup.get("args", ())), on_progress=on_progress,
            administrator=request.settings_action is None and request.step_id in setup.get("administratorSteps", ()),
            cancel=cancel,
            secret=secret,
            configuration=(
                self.runtime.package_settings.process_configuration(metadata, data_directory)
                if request.step_id == "diagnose" else None
            ),
        )

    async def run_settings_action(self, package_id: str, input_: SettingsActionRequest) -> dict | None:
        async with self._submission:
            if await asyncio.to_thread(self._has_active_operation, package_id, tuple(self.tasks)):
                raise ValueError("pluginOperationInProgress")
            package = await asyncio.to_thread(self.current, package_id)
            if package is None:
                return None
            metadata = await asyncio.to_thread(installed_metadata, self.runtime.layout, package)
            setup = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("setup", {})
            if "settings" not in setup:
                raise ValueError("invalidSettingsAction")
            settings = SettingsActions.model_validate(setup["settings"])
            arguments = settings.normalize(input_)
            timeout = next((command.timeoutSeconds for command in settings.commands if command.id == input_.action), 10)
            request = SetupRequest(uuid4().hex, uuid4().hex, package.release.version, "settings-action",
                                   settings_action=input_.action, arguments=arguments)
            result = await asyncio.to_thread(self._invoke, package, request, timeout=timeout)
            projection = {key: result[key] for key in SettingsActionResult.model_fields if key in result}
            public = SettingsActionResult.model_validate(projection)
            if input_.action == settings.statusAction:
                fields = {field.id for field in settings.fields}
                client_fields = {field.id for field in settings.clientFields}
                for item in public.items or ():
                    item.fields = {key: value for key, value in item.fields.items() if key in fields}
                    item.clients = [{key: value for key, value in client.items() if key in client_fields}
                                    for client in item.clients]
            else:
                public.items = None
            return public.model_dump()

    async def diagnose(self, package_id: str) -> dict | None:
        async with self._submission:
            operations = tuple(self.tasks)
            if await asyncio.to_thread(self._has_active_operation, package_id, operations):
                raise ValueError("pluginOperationInProgress")
            package = await asyncio.to_thread(self.current, package_id)
            if package is None:
                return None
            metadata = await asyncio.to_thread(installed_metadata, self.runtime.layout, package)
            setup = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("setup", {})
            if setup.get("diagnostics") is not True:
                return {"type": "unsupported"}
            request = SetupRequest(uuid4().hex, uuid4().hex, package.release.version, "diagnose")
            result = await asyncio.to_thread(self._invoke, package, request)
            if result["type"] not in {"completed", "failed"}:
                raise ValueError("invalidSetupMessage")
            return {key: result[key] for key in ("type", "reason", "message") if key in result}

    def _has_active_operation(self, package_id, operations):
        for identity in operations:
            try:
                if self.read(identity)["release"]["package_id"] == package_id:
                    return True
            except FileNotFoundError:
                continue
        return False

    async def preview_uninstall(self, package_id: str) -> dict:
        package = await asyncio.to_thread(self.current, package_id)
        if package is None:
            raise ValueError("installationUnavailable")
        request = SetupRequest(uuid4().hex, uuid4().hex, package.release.version, "uninstall-preview")
        result = await asyncio.to_thread(self._invoke, package, request)
        if result["type"] == "completed":
            self.uninstall_previews[package_id] = (request.operation_id, package.release.archive_digest)
            result = {**result, "previewId": request.operation_id}
        return result

    async def _run(self, record, selection_id, option_id):
        runtime = self.runtime
        release = MarketRelease(**record["release"])
        layout = runtime.layout
        uninstalling = record["action"] == "uninstall"
        if uninstalling:
            self.uninstalling.add(release.package_id)
        def publish_progress(message):
            self._write(record, progress={name: message[name] for name in ("message", "percent") if name in message})

        try:
            current = await asyncio.to_thread(self.current, release.package_id)
            if record["stage"] == "enable":
                if current is None or current.release != release:
                    raise ValueError("installationUnavailable")
                await asyncio.to_thread(runtime.installations.complete_initial_enable, current)
                await asyncio.to_thread(self._write, record, state="completed", result={"type": "completed"})
                runtime.refresh_loaded_threads()
                return
            operation = await asyncio.to_thread(
                SetupOperation.open,
                layout.transactions / release.marketplace / release.package_id / f"{record['id']}.setup.json",
                record["id"], release.version,
            )
            if record["action"] == "uninstall":
                if current is None or current.release != release:
                    raise ValueError("installationUnavailable")
                metadata = await asyncio.to_thread(installed_metadata, layout, current)
                await asyncio.to_thread(self._write, record, stage="uninstall")
                for server in metadata.servers:
                    runtime.sessions.invalidate(current.installation_id, server)
                result = await asyncio.to_thread(
                    uninstall, layout, release, operation, lambda request: self._invoke(current, request, publish_progress),
                    credential_fields=await asyncio.to_thread(self._release_slots, current),
                    credential_source=OFFICIAL_REPOSITORY_IDENTITY, preferences=runtime.preferences,
                    clear_authorization=lambda: runtime.clear_installation_authorization(current.installation_id),
                    purge_records=lambda: self._purge_old_operations(release.package_id, record["id"]),
                    defer_files=any(
                        binding.installation_id == current.installation_id
                        for binding in runtime.sessions.retiring.values()
                    ),
                )
                if result["type"] == "completed":
                    slot_record = layout.package_record(release).parent / ".credential-slots" / f"{release.package_id}.json"
                    await asyncio.to_thread(slot_record.unlink, missing_ok=True)
            else:
                package = await self._prepare_files(record, release, current)
                if current is not None:
                    await asyncio.to_thread(self._remember_slots, current)
                await asyncio.to_thread(self._remember_slots, package)
                if runtime.installed.replacement_path(release).exists():
                    runtime.refresh_loaded_threads()
                enable_failed = False
                if record["stage"] != "enable":
                    # First enablement and machine preparation settle independently.
                    # An update keeps the originally saved preference.
                    try:
                        await asyncio.to_thread(runtime.installations.complete_initial_enable, package)
                    except (OSError, ValueError):
                        enable_failed = True
                    else:
                        committed = await asyncio.to_thread(runtime.installed.read_current, release)
                        if committed is not None and committed.release == release:
                            package = committed
                    cancel = self.preparing[record["id"]] = Event()
                    try:
                        await asyncio.to_thread(self._write, record, stage="prepare")
                        result = await asyncio.to_thread(
                            apply_setup, runtime.installations, package, operation, "prepare",
                            lambda request: self._invoke(package, request, publish_progress, cancel),
                            selection_request_id=selection_id, option_id=option_id, final_step=False,
                        )
                    finally:
                        self.preparing.pop(record["id"], None)
                    if record["id"] in self.pause_requested:
                        self.pause_requested.discard(record["id"])
                        await asyncio.to_thread(self._write, record, state="cancelled", result=result)
                        return
                    if result["type"] != "completed":
                        await asyncio.to_thread(self._write, record, state=result["type"], result=result)
                        return
                    await asyncio.to_thread(_complete_replacement, runtime.installations, package)
                await asyncio.to_thread(self._write, record, stage="enable")
                if enable_failed:
                    raise ValueError("initialEnableFailed")
                await asyncio.to_thread(runtime.installations.complete_initial_enable, package)
                result = {"type": "completed"}
            await asyncio.to_thread(self._write, record, state=result["type"], result=result)
            if not uninstalling:
                runtime.refresh_loaded_threads()
        except SetupCancelled:
            await asyncio.to_thread(self._write, record, state="cancelled", result=None)
        except (OSError, ValueError, httpx.HTTPError) as error:
            reason = str(error)
            response = error.response if isinstance(error, httpx.HTTPStatusError) else None
            safe_reason = reason if isinstance(error, ValueError) and reason.isascii() and reason.isalnum() else None
            _LOGGER.warning(
                "Plugin %s %s failed at %s (%s, reason=%s, status=%s, errno=%s, winerror=%s, function=%s)",
                release.package_id, release.version, record["stage"], type(error).__name__,
                safe_reason, response.status_code if response is not None else None,
                getattr(error, "errno", None), getattr(error, "winerror", None),
                traceback.extract_tb(error.__traceback__)[-1].name,
            )
            if safe_reason not in {
                "elevationCancelled", "elevationUnavailable", "setupTimeout", "setupPipeUnavailable",
                "invalidSetupPeer", "initialEnableFailed", "releaseUnavailable", "archiveDigestMismatch",
                "pluginCacheCleanupFailed",
            }:
                reason = f"pluginOperationFailed.{record['stage']}"
            await asyncio.to_thread(self._write, record, state="failed", result={
                "type": "failed", "reason": reason,
            })
        except asyncio.CancelledError:
            await asyncio.to_thread(self._write, record, state="failed", result={
                "type": "failed", "reason": "pluginOperationInterrupted",
            })
            raise
        finally:
            self.pause_requested.discard(record["id"])
            if uninstalling:
                self.uninstalling.discard(release.package_id)
                runtime.refresh_loaded_threads()

    async def close(self):
        for cancel in self.preparing.values():
            cancel.set()
        preparing = set(self.preparing)
        tasks = tuple(self.tasks.values())
        for identity, task in self.tasks.items():
            if identity not in preparing:
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _prepare_files(self, record, release, current):
        runtime = self.runtime
        cached = runtime.layout.package_cache(release)
        if cached.is_dir() and current is not None:
            pending = runtime.installed.replacement_path(release)
            if current.release == release or pending.is_file() and read_json(pending.read_bytes())["target"] == release.archive_digest:
                return InstalledPackage(current.installation_id, release, current.initial_enable_version)
        if cached.is_dir():
            recovered = await asyncio.to_thread(runtime.installations.recover_committed_files, release)
            if recovered is not None and recovered.release == release:
                return recovered
            try:
                await asyncio.to_thread(_remove_tree, cached, runtime.layout.root)
            except OSError as error:
                raise ValueError("pluginCacheCleanupFailed") from error
        archive = self._path(record["id"]).with_suffix(".zip")
        if runtime.market.select(release.package_id, release.version) != release:
            raise ValueError("releaseUnavailable")
        if record["stage"] not in {"commit", "install"} or not archive.is_file():
            await self._download(record, release, archive)
        keep_archive = False
        staging = None
        try:
            identity = record["id"]
            self.verifying.add(identity)
            try:
                await asyncio.to_thread(self._write, record, stage="commit", progress=None)
                staging = await asyncio.to_thread(stage_archive, runtime.layout, release, archive)
                keep_archive = True
                manifest = read_json(await asyncio.to_thread((staging / "plugin.json").read_bytes))
                requires_setup = "setup" in manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
                if identity not in self.pause_requested:
                    await asyncio.to_thread(self._write, record, stage="install")
            finally:
                self.verifying.discard(identity)
            if identity in self.pause_requested:
                raise SetupCancelled()
            package = await asyncio.to_thread(runtime.installations.commit_files, release, staging, setup_required=requires_setup)
            keep_archive = False
            return package
        finally:
            try:
                if staging is not None:
                    await asyncio.to_thread(_remove_tree, staging, runtime.layout.root)
            finally:
                if not keep_archive:
                    await asyncio.to_thread(archive.unlink, missing_ok=True)

    async def _download(self, record, release, archive):
        identity = record["id"]
        offset = await asyncio.to_thread(archive_offset, archive)
        total = (record.get("progress") or {}).get("bytesTotal") if offset else None

        def download_progress(count, length, status: DownloadStatus = "downloading"):
            self._write(record, stage="download", progress={
                "bytesCompleted": count,
                "bytesTotal": length,
                "downloadStatus": status,
            })

        await asyncio.to_thread(download_progress, offset, total, "reconnecting" if offset else "downloading")
        download = asyncio.create_task(download_official_archive(release, archive, download_progress))
        self.downloading[identity] = download
        try:
            await asyncio.shield(download)
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                if not download.cancelling():
                    download.cancel()
                await asyncio.gather(download, return_exceptions=True)
                raise
            raise SetupCancelled() from None
        finally:
            self.downloading.pop(identity, None)
            # Polling progress is throttled. Use the actual file size when stopping.
            if download.done() and (download.cancelled() or download.exception() is not None):
                length = (record.get("progress") or {}).get("bytesTotal")
                count = await asyncio.to_thread(archive_offset, archive)
                await asyncio.to_thread(download_progress, count, length)
