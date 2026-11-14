"""Execute plugin management transactions independently of chat and runs."""

import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from uuid import UUID, uuid4

import httpx

from ..configuration.store import atomic_write
from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..package.installed import installed_metadata
from ..package.manifest import MarketRelease
from ..package.trust import read_json
from ..store.installed import InstalledPackage
from .download import download_archive
from .recovery import apply_setup
from .remove import _remove_tree, uninstall
from .setup import SetupOperation, SetupRequest, run_setup_step
from .stage import stage_archive


class PackageOperations:
    def __init__(self, runtime):
        self.runtime = runtime
        self.tasks: dict[str, asyncio.Task] = {}
        self.uninstall_previews: dict[str, tuple[str, str]] = {}

    def current(self, package_id: str) -> InstalledPackage | None:
        return self.runtime.installed.find("official", package_id)

    def _path(self, operation_id: str) -> Path:
        if UUID(hex=operation_id).hex != operation_id:
            raise ValueError("invalidOperationId")
        return self.runtime.layout.transactions / "operations" / f"{operation_id}.json"

    def read(self, operation_id: str) -> dict:
        record = read_json(self._path(operation_id).read_bytes())
        if record["state"] == "running" and operation_id not in self.tasks:
            return {**record, "state": "failed", "result": {"type": "failed", "reason": "pluginOperationInterrupted"}}
        return record

    def _write(self, record: dict, **values) -> None:
        record.update(values)
        atomic_write(self._path(record["id"]), json.dumps(record, ensure_ascii=False))

    def start(self, package_id: str, action: str, version: str | None, preview_id: str | None = None) -> dict:
        current = self.current(package_id)
        if action == "uninstall" and current is None:
            raise ValueError("installationUnavailable")
        release = current.release if action == "uninstall" else self.runtime.market.select(package_id, version)
        records = self.runtime.layout.transactions / "operations"
        for path in records.glob("*.json"):
            previous = read_json(path.read_bytes())
            if previous["release"]["package_id"] == package_id and (
                previous["id"] in self.tasks or previous["state"] == "selection"
            ):
                raise ValueError("pluginOperationInProgress")
        if action == "uninstall" and self.uninstall_previews.pop(package_id, None) != (preview_id, current.release.archive_digest):
            raise ValueError("uninstallPreviewRequired")
        record = {"id": uuid4().hex, "action": action, "release": asdict(release), "stage": "download"}
        self._schedule(record)
        return record.copy()

    def resume(self, operation_id: str, selection_id: str | None, option_id: str | None) -> dict:
        record = self.read(operation_id)
        if operation_id in self.tasks or record["state"] not in {"failed", "selection", "running"}:
            raise ValueError("pluginOperationInProgress")
        package_id = record["release"]["package_id"]
        latest = self.latest(package_id)
        if latest is None or latest["id"] != operation_id:
            raise ValueError("stalePluginOperation")
        if any(identity != operation_id and self.read(identity)["release"]["package_id"] == package_id
               for identity in self.tasks):
            raise ValueError("pluginOperationInProgress")
        if record["state"] == "selection":
            result = record["result"]
            if selection_id != result["selectionRequestId"] or not any(option["id"] == option_id for option in result["options"]):
                raise ValueError("invalidSetupSelection")
        elif selection_id is not None or option_id is not None:
            raise ValueError("invalidSetupSelection")
        self._schedule(record, selection_id, option_id)
        return record.copy()

    def cancel(self, operation_id: str) -> dict:
        record = self.read(operation_id)
        if operation_id in self.tasks or record["state"] not in {"selection", "failed"}:
            raise ValueError("pluginOperationInProgress")
        self._write(record, state="cancelled")
        return record

    def _schedule(self, record, selection_id=None, option_id=None):
        self._write(record, state="running", result=None)
        operation_id = record["id"]
        task = asyncio.create_task(self._run(record, selection_id, option_id))
        self.tasks[operation_id] = task
        task.add_done_callback(lambda _: self.tasks.pop(operation_id, None))

    def latest(self, package_id: str) -> dict | None:
        records = self.runtime.layout.transactions / "operations"
        for path in sorted(records.glob("*.json"), key=lambda item: item.stat().st_mtime_ns, reverse=True):
            record = self.read(path.stem)
            if record["release"]["package_id"] == package_id:
                if record["state"] in {"failed", "selection", "running"}:
                    return record
                break
        return None

    def _purge_old_operations(self, package_id: str, current_id: str) -> None:
        for path in self._path(current_id).parent.glob("*.json"):
            if path.stem != current_id and self.read(path.stem)["release"]["package_id"] == package_id:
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

    def _invoke(self, package: InstalledPackage, request: SetupRequest, on_progress=None) -> dict:
        layout = self.runtime.layout
        metadata = installed_metadata(layout, package)
        release = package.release
        setup = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("setup")
        if setup is None:
            return {"type": "completed", "components": []}
        entry = setup["command"]
        return run_setup_step(
            request, entry=entry, entry_digest=metadata.files[entry], cwd=metadata.root,
            data_directory=layout.package_data(release),
            timeout=180, args=tuple(setup.get("args", ())), on_progress=on_progress,
            administrator=request.step_id in setup.get("administratorSteps", ()),
        )

    async def preview_uninstall(self, package_id: str) -> dict:
        package = self.current(package_id)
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
        def publish_progress(message):
            self._write(record, progress={name: message[name] for name in ("message", "percent") if name in message})

        try:
            operation = SetupOperation.open(
                layout.transactions / release.marketplace / release.package_id / f"{record['id']}.setup.json",
                record["id"], release.version,
            )
            current = self.current(release.package_id)
            if record["action"] == "uninstall":
                if current is None or current.release != release:
                    raise ValueError("installationUnavailable")
                metadata = installed_metadata(layout, current)
                self._write(record, stage="uninstall")
                for server in metadata.servers:
                    runtime.sessions.invalidate(current.installation_id, server)
                result = await asyncio.to_thread(
                    uninstall, layout, release, operation, lambda request: self._invoke(current, request, publish_progress),
                    credential_fields=self._release_slots(current),
                    credential_source=OFFICIAL_REPOSITORY_IDENTITY, preferences=runtime.preferences,
                    clear_authorization=lambda: runtime.clear_installation_authorization(current.installation_id),
                    purge_records=lambda: self._purge_old_operations(release.package_id, record["id"]),
                )
                if result["type"] == "completed":
                    (layout.package_record(release).parent / ".credential-slots" / f"{release.package_id}.json").unlink(missing_ok=True)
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
                        committed = runtime.installed.read_current(release)
                        if committed is not None and committed.release == release:
                            package = committed
                    self._write(record, stage="prepare")
                    result = await asyncio.to_thread(
                        apply_setup, runtime.installations, package, operation, "prepare",
                        lambda request: self._invoke(package, request, publish_progress),
                        selection_request_id=selection_id, option_id=option_id,
                    )
                    if result["type"] != "completed":
                        self._write(record, state=result["type"], result=result)
                        return
                self._write(record, stage="enable")
                if enable_failed:
                    raise ValueError("initialEnableFailed")
                await asyncio.to_thread(runtime.installations.complete_initial_enable, package)
                result = {"type": "completed"}
            self._write(record, state=result["type"], result=result)
            runtime.refresh_loaded_threads()
        except (OSError, ValueError, httpx.HTTPError):
            self._write(record, state="failed", result={"type": "failed", "reason": f"pluginOperationFailed.{record['stage']}"})
        except asyncio.CancelledError:
            self._write(record, state="failed", result={"type": "failed", "reason": "pluginOperationInterrupted"})
            raise

    async def close(self):
        tasks = tuple(self.tasks.values())
        for task in tasks:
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
            await asyncio.to_thread(_remove_tree, cached, runtime.layout.root)
        archive = self._path(record["id"]).with_suffix(".zip")
        if runtime.market.select(release.package_id, release.version) != release:
            raise ValueError("releaseUnavailable")
        self._write(record, stage="download")
        archive.unlink(missing_ok=True)
        async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10)) as client:
            await download_archive(client, release, archive)
        try:
            self._write(record, stage="commit")
            staging = await asyncio.to_thread(stage_archive, runtime.layout, release, archive)
            manifest = read_json((staging / "plugin.json").read_bytes())
            requires_setup = "setup" in manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
            return await asyncio.to_thread(runtime.installations.commit_files, release, staging, setup_required=requires_setup)
        finally:
            archive.unlink(missing_ok=True)
