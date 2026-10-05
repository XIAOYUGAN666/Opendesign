from __future__ import annotations

import pytest

from src.modules.workspaces.filesystem.limits import WorkspaceLimitExceeded, WorkspaceLimits


def test_limits_accept_exact_boundaries_and_reject_one_unit_overflow() -> None:
    limits = WorkspaceLimits(
        max_files=2,
        max_file_bytes=3,
        max_snapshot_bytes=5,
        max_relative_path_bytes=4,
    )

    limits.validate_file_count(2)
    limits.validate_file_size(3)
    limits.validate_snapshot_size(5)
    limits.validate_relative_path("abcd")

    with pytest.raises(WorkspaceLimitExceeded):
        limits.validate_file_count(3)
    with pytest.raises(WorkspaceLimitExceeded):
        limits.validate_file_size(4)
    with pytest.raises(WorkspaceLimitExceeded):
        limits.validate_snapshot_size(6)
    with pytest.raises(WorkspaceLimitExceeded):
        limits.validate_relative_path("abcde")
