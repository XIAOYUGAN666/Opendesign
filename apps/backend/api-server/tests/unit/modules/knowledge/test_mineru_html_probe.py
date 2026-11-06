from unittest.mock import AsyncMock

from src.modules.knowledge.integrations.mineru import MinerUSubmission
from tests.compatibility.knowledge.mineru_html_checkpoint import submit_or_resume


async def test_identity_is_persisted_before_poll_and_resume_does_not_resubmit(tmp_path):
    path = tmp_path / "checkpoint.json"
    submission = MinerUSubmission("batch", "data", batch_id="batch")
    client = AsyncMock()
    client.submit_file.return_value = submission
    first = await submit_or_resume(client, tmp_path / "synthetic.html", "a" * 64, path)
    assert path.exists() and first == submission
    client.submit_file.assert_awaited_once()
    client.submit_file.reset_mock()
    assert await submit_or_resume(client, tmp_path / "synthetic.html", "a" * 64, path) == submission
    client.submit_file.assert_not_awaited()
