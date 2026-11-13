"""Resume first enablement using the installed record."""

from ..configuration.model import PreferenceReceipt
from ..package.manifest import MarketRelease
from .commit import InstallCommitter


def resume_initial_enable(
    committer: InstallCommitter, release: MarketRelease
) -> PreferenceReceipt | None:
    package = committer.recover_committed_files(release)
    if package is None:
        return None
    return committer.complete_initial_enable(package)
