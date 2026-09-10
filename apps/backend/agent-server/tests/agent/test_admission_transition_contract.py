from __future__ import annotations

import pytest

from tests.fixtures.phase0_admission import AdmissionProbe


@pytest.mark.asyncio
async def test_preparing_run_counts_and_new_run_cannot_cross_closure() -> None:
    admission = AdmissionProbe(revision=1)

    assert await admission.admit("preparing") == 1
    assert await admission.close() == frozenset({"preparing"})
    with pytest.raises(RuntimeError, match="PERMISSION_PROFILE_BUSY"):
        await admission.admit("late")
    with pytest.raises(RuntimeError, match="RECOVERY_REQUIRED"):
        await admission.finish(cleanup_confirmed=True, store_committed=True)

    await admission.release("preparing")
    with pytest.raises(RuntimeError, match="RECOVERY_REQUIRED"):
        await admission.finish(cleanup_confirmed=False, store_committed=True)
    with pytest.raises(RuntimeError, match="PERMISSION_PROFILE_BUSY"):
        await admission.admit("still-late")

    await admission.finish(cleanup_confirmed=True, store_committed=True)
    assert await admission.admit("new") == 2
