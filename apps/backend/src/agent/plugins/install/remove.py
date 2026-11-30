"""Clear owned plugin state after its component cleanup has completed."""

import errno
import json
import os
import logging
import shutil
from collections.abc import Callable, Iterable
from pathlib import Path
from threading import RLock
from time import sleep
from uuid import uuid4

from ..configuration.service import PreferenceService
from ..configuration.store import atomic_write
from ..mcp.credentials import delete_slot
from ..package.manifest import MarketRelease, package_path
from ..store.layout import PluginLayout
from .setup import SetupOperation, SetupRequest


_GENERATIONS_LOCK = RLock()
_LOGGER = logging.getLogger(__name__)


def uninstall(
    layout: PluginLayout,
    release: MarketRelease,
    operation: SetupOperation,
    invoke: Callable[[SetupRequest], dict],
    *,
    credential_fields: Iterable[str],
    credential_source: str,
    preferences: PreferenceService,
    clear_authorization: Callable[[], None],
    purge_records: Callable[[], None] = lambda: None,
    defer_files: bool = False,
) -> dict:
    result = operation.state.get("result", {})
    if operation.state.get("stepId") != "uninstall" or result.get("type") != "completed":
        request = operation.begin("uninstall")
        result = invoke(request)
        operation.finish(request, result)
    if result["type"] == "completed":
        clear_plugin_state(
            layout, release, credential_fields=credential_fields,
            credential_source=credential_source, preferences=preferences,
            clear_authorization=clear_authorization, defer_files=defer_files,
        )
        operation.path.unlink(missing_ok=True)
        purge_records()
    return result


def _remove_tree(path: Path, owner: Path) -> None:
    if not path.exists():
        return
    target = owner.resolve().joinpath(path.relative_to(owner))
    if path.resolve() != target or path.is_symlink() or path.is_junction():
        raise ValueError("invalidPluginRemovalPath")
    def ignore_missing(_function, _path, error):
        if not isinstance(error, FileNotFoundError):
            raise error

    target_path = str(target)
    if os.name == "nt":
        target_path = (
            "\\\\?\\UNC\\" + target_path[2:] if target_path.startswith("\\\\")
            else "\\\\?\\" + target_path
        )
    for delay in (0.05, 0.2, 0.5, 1, 0):
        try:
            shutil.rmtree(target_path, onexc=ignore_missing)
            return
        except OSError as error:
            if not delay or (error.errno != errno.ENOTEMPTY and not _file_in_use(error)):
                raise
            sleep(delay)


def _defer_files(layout: PluginLayout, release: MarketRelease) -> None:
    # A Windows process can pin its working directory as well as its executable.
    # Move the next installation's paths instead of renaming files still in use.
    market, package = release.marketplace, release.package_id
    with _GENERATIONS_LOCK:
        state = layout.file_generations(market, package)
        state["retired"].append(state["current"])
        state["current"] = uuid4().hex
        atomic_write(layout.file_generation_record(market, package), json.dumps(state))


def reap_retired_files(
    layout: PluginLayout, files_in_use: Callable[[str], bool] = lambda _: False,
) -> None:
    for record in (layout.root / "file-generations").glob("*/*.json"):
        market, package = record.parent.name, record.stem
        try:
            (market,) = package_path(market)
            (package,) = package_path(package)
            if record.resolve() != layout.root.resolve() / record.relative_to(layout.root):
                continue
            state = layout.file_generations(market, package)
            if files_in_use(f"{package}@{market}"):
                continue
            deleted = []
            for generation in state["retired"]:
                if generation == state["current"]:
                    continue
                try:
                    for area in ("cache", "data"):
                        _remove_tree(layout.generation_path(area, market, package, generation), layout.root)
                except OSError as error:
                    if not _file_in_use(error):
                        _LOGGER.warning("Retired plugin file cleanup failed", exc_info=False)
                    continue
                deleted.append(generation)
            if deleted:
                with _GENERATIONS_LOCK:
                    state = layout.file_generations(market, package)
                    state["retired"] = [item for item in state["retired"] if item not in deleted]
                    atomic_write(record, json.dumps(state))
        except (OSError, ValueError, KeyError, TypeError):
            _LOGGER.warning("Retired plugin file cleanup record unavailable", exc_info=False)


def _file_in_use(error: OSError) -> bool:
    return getattr(error, "winerror", None) in {5, 32, 33}


def clear_plugin_state(
    layout: PluginLayout,
    release: MarketRelease,
    *,
    credential_fields: Iterable[str],
    credential_source: str,
    preferences: PreferenceService,
    clear_authorization: Callable[[], None],
    defer_files: bool = False,
) -> None:
    for field in credential_fields:
        delete_slot(credential_source, release.package_id, field)
    clear_authorization()
    preferences.clear_plugin(release.marketplace, release.package_id)
    _remove_tree(layout.transactions / release.marketplace / release.package_id, layout.root)
    if defer_files:
        _defer_files(layout, release)
    else:
        try:
            for area in ("cache", "data"):
                _remove_tree(layout.package_files(area, release), layout.root)
        except OSError as error:
            if not _file_in_use(error):
                raise
            _defer_files(layout, release)
    layout.package_record(release).unlink(missing_ok=True)
    layout.package_record(release).with_suffix(".replacement.json").unlink(missing_ok=True)
