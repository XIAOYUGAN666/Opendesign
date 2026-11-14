"""Clear owned plugin state after its component cleanup has completed."""

import shutil
from collections.abc import Callable, Iterable
from pathlib import Path

from ..configuration.service import PreferenceService
from ..mcp.credentials import delete_slot
from ..package.manifest import MarketRelease
from ..store.layout import PluginLayout
from .setup import SetupOperation, SetupRequest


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
            clear_authorization=clear_authorization,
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
    shutil.rmtree(path)


def clear_plugin_state(
    layout: PluginLayout,
    release: MarketRelease,
    *,
    credential_fields: Iterable[str],
    credential_source: str,
    preferences: PreferenceService,
    clear_authorization: Callable[[], None],
) -> None:
    for field in credential_fields:
        delete_slot(credential_source, release.package_id, field)
    clear_authorization()
    preferences.clear_plugin(release.marketplace, release.package_id)
    for area in ("cache", "data", "transactions"):
        base = layout.root / area
        _remove_tree(base / release.marketplace / release.package_id, layout.root)
    layout.package_record(release).unlink(missing_ok=True)
    layout.package_record(release).with_suffix(".replacement.json").unlink(missing_ok=True)
