from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import create_engine, update

from src.modules.attachments.extraction import ExtractionService
from src.modules.attachments.models import ChatAttachmentExtraction
from src.modules.attachments.schemas import AttachmentScope
from tests.integration.attachments.test_attachment_api import attachment_client, upload
from tests.integration.workspaces.test_workspace_runtime_binding import AGENT_TOKEN, PUBLIC_TOKEN, _headers

__all__ = ["attachment_client"]


def pending_job(client, scope):
    client.portal.call(client.app.state.attachment_extraction.stop)
    attachment_id = upload(client, scope, b"known source", "known.txt")
    client.post(f"/api/v1/attachments/{attachment_id}/seal", headers=_headers(PUBLIC_TOKEN))
    client.post(
        "/api/internal/v1/attachments/claims",
        headers=_headers(AGENT_TOKEN),
        json={
            "scope": scope,
            "claim": {"messageId": "recovery-message", "attachmentIds": [attachment_id]},
        },
    )
    service = client.app.state.attachment_extraction
    parsed_scope = AttachmentScope.model_validate(scope)
    job = client.portal.call(service.ensure, parsed_scope, UUID(attachment_id))
    return service, parsed_scope, UUID(attachment_id), job.extraction_id


def test_restart_recovers_expired_worker_and_cache_profile_is_distinct(
    attachment_client, postgres_url, monkeypatch
):
    client, scope = attachment_client
    service, parsed, attachment_id, extraction_id = pending_job(client, scope)
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                update(ChatAttachmentExtraction)
                .where(ChatAttachmentExtraction.id == extraction_id)
                .values(
                    status="running",
                    attempt=1,
                    lease_until=datetime.now(UTC) - timedelta(seconds=1),
                )
            )
        recovered = ExtractionService(service.attachments)
        assert client.portal.call(recovered.recover_pending) == 1

        def convert(_source, output, **_kwargs):
            output.write_text("known recovered text", encoding="utf-8")

        monkeypatch.setattr("src.modules.attachments.extraction.run_extraction_process", convert)
        assert client.portal.call(recovered._process_one)
        assert client.portal.call(recovered.get, parsed, extraction_id).status == "ready"
        changed = ExtractionService(service.attachments, profile="offline-text-v2-test")
        assert (
            client.portal.call(changed.ensure, parsed, attachment_id).extraction_id != extraction_id
        )
    finally:
        engine.dispose()


def test_failed_conversion_preserves_original_and_failure_is_stable(attachment_client, monkeypatch):
    from src.modules.attachments.exceptions import ExtractionFailed

    client, scope = attachment_client
    service, parsed, attachment_id, extraction_id = pending_job(client, scope)

    def fail(*_args, **_kwargs):
        raise ExtractionFailed()

    monkeypatch.setattr("src.modules.attachments.extraction.run_extraction_process", fail)
    assert client.portal.call(service._process_one)
    view = client.portal.call(service.get, parsed, extraction_id)
    assert view.status == "failed" and view.error_category == "EXTRACTION_FAILED"
    assert client.portal.call(service.ensure, parsed, attachment_id).extraction_id == extraction_id
    assert (
        client.get(
            f"/api/v1/attachments/{attachment_id}/content", headers=_headers(PUBLIC_TOKEN)
        ).content
        == b"known source"
    )


def test_old_worker_cannot_publish_after_lease_attempt_changes(
    attachment_client, postgres_url, monkeypatch
):
    client, scope = attachment_client
    service, parsed, _attachment_id, extraction_id = pending_job(client, scope)
    engine = create_engine(postgres_url)
    try:

        def supersede(_source, output, **_kwargs):
            with engine.begin() as connection:
                connection.execute(
                    update(ChatAttachmentExtraction)
                    .where(ChatAttachmentExtraction.id == extraction_id)
                    .values(attempt=2)
                )
            output.write_text("obsolete derived content", encoding="utf-8")

        monkeypatch.setattr("src.modules.attachments.extraction.run_extraction_process", supersede)
        assert client.portal.call(service._process_one)
        result = client.portal.call(service.get, parsed, extraction_id)
        assert result.status == "running" and result.path is None
        assert not list(service.attachments.store.root.rglob("*.md"))
    finally:
        engine.dispose()
