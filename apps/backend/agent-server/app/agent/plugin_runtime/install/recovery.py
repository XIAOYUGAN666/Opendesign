"""Resume first enablement using the installed record."""

from collections.abc import Callable

from ..configuration.model import PreferenceReceipt
from ..package.manifest import MarketRelease
from ..package.trust import read_json
from ..store.installed import InstalledPackage
from .commit import InstallCommitter
from .remove import _remove_tree
from .setup import SetupOperation, SetupRequest


def resume_initial_enable(
    committer: InstallCommitter, release: MarketRelease
) -> PreferenceReceipt | None:
    package = committer.recover_committed_files(release)
    if package is not None and committer.installed.read_available(release) is None:
        package = committer.installed.read_current(release)
    if package is None:
        return None
    return committer.complete_initial_enable(package)


def apply_setup(
    committer: InstallCommitter,
    package: InstalledPackage,
    operation: SetupOperation,
    step_id: str,
    invoke: Callable[[SetupRequest], dict],
    *,
    selection_request_id: str | None = None,
    option_id: str | None = None,
    final_step: bool = True,
) -> dict:
    recorded = operation.state.get("result", {})
    if (
        operation.state.get("stepId") == step_id and not operation.state.get("running")
        and recorded.get("type") == "completed"
    ):
        if final_step:
            _complete_replacement(committer, package)
        return recorded
    request = operation.begin(step_id, selection_request_id, option_id)
    result = invoke(request)
    operation.finish(request, result)
    if final_step and result["type"] == "completed":
        _complete_replacement(committer, package)
    return result


def _complete_replacement(committer: InstallCommitter, package: InstalledPackage) -> None:
    store = committer.installed
    release = package.release
    pending = store.replacement_path(release)
    if not pending.exists():
        return
    replacement = read_json(pending.read_bytes())
    if replacement["target"] != release.archive_digest:
        raise ValueError("stalePluginReplacement")
    previous = store.read_current(release)
    if previous is None or previous.installation_id != package.installation_id:
        raise ValueError("stalePluginReplacement")
    old_version = replacement.get("previous")
    if previous.release != release:
        store.write(package)
    pending.unlink()
    if old_version is not None and old_version != release.version:
        from ..package.manifest import package_path

        (old_version,) = package_path(old_version)
        old_cache = store.layout.package_cache(release).with_name(old_version)
        try:
            _remove_tree(old_cache, store.layout.root)
        except OSError:
            # A running child can still hold the retired executable open on Windows.
            pass
