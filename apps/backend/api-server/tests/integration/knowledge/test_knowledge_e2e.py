from __future__ import annotations

import hashlib
import json
import time
import zipfile
from dataclasses import replace
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

from PIL import Image
from sqlalchemy import create_engine, text

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, _filesystem_path
from src.modules.knowledge.integrations.mineru import MinerUArtifactSet
from tests.integration.knowledge.test_default_ingestion_pipeline import (
    _integrations,
    _pdf,
    _SuccessfulMinerU,
)
from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS
from tests.integration.knowledge.test_knowledge_management_api import published_client


class _SyntheticMinerU(_SuccessfulMinerU):
    async def save_all(self, submission, destination, *, status=None):
        self.saves += 1
        destination.mkdir(parents=True)
        archive = destination / "synthetic-result.zip"
        blocks = [
            {
                "type": "text",
                "page_idx": 0,
                "text": "Verified engineering text.",
                "source_path": r"C:\private\source.pdf",
                "request_body": "x" * 70_000,
            },
            {
                "type": "image",
                "page_idx": 0,
                "img_path": "assets/diagram.png",
                "caption": "Connection diagram",
            },
            {
                "type": "table",
                "page_idx": 0,
                "table_body": "<table><tr><td>A</td><td>B</td></tr><tr><td>1</td><td>2</td></tr></table>",
                "img_path": "assets/table.png",
            },
            {
                "type": "equation",
                "page_idx": 0,
                "latex": "E = mc^2",
                "img_path": "assets/formula.png",
            },
        ]
        image = BytesIO()
        Image.new("RGB", (8, 8), "blue").save(image, format="PNG")
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("document.md", "# Synthetic engineering document")
            target.writestr("document_content_list.json", json.dumps(blocks))
            for name in ("diagram.png", "table.png", "formula.png"):
                target.writestr(f"assets/{name}", image.getvalue())
            target.writestr("provider-extra.bin", b"retained-provider-output")
        return MinerUArtifactSet(archive)


def test_full_pipeline_preserves_evidence_publishes_idempotently_and_deletes(
    postgres_url, tmp_path
):
    source = _pdf(tmp_path / "synthetic.pdf")
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    mineru = _SyntheticMinerU()
    bundle = replace(_integrations(), mineru=mineru)
    engine = create_engine(postgres_url)
    try:
        with published_client(postgres_url, tmp_path, bundle, source=source) as (
            client,
            base,
            document,
            _,
        ):
            route = f"/api/v1/knowledge-bases/{base}/documents/{document}"
            metadata = client.get(route, headers=HEADERS).json()
            version = metadata["currentVersionId"]
            chunks = client.get(route + "/chunks", headers=HEADERS, params={"pageSize": 100}).json()
            assert {item["pointKind"] for item in chunks["items"]} >= {
                "text_chunk",
                "image",
                "table",
                "formula",
            }
            with engine.connect() as connection:
                job = connection.execute(
                    text(
                        "SELECT id,source_revision_id,candidate_canonical_id,stage FROM knowledge_ingestion_jobs WHERE document_id=:id"
                    ),
                    {"id": document},
                ).one()
                generation = connection.execute(
                    text(
                        "SELECT current_generation_id FROM knowledge_generation_catalog WHERE id=1"
                    )
                ).scalar_one()
            assert job.stage == "published" and str(job.candidate_canonical_id) == version
            worker = client.app.state.knowledge_worker
            client.portal.call(worker.pipeline.run, job.id)
            assert mineru.submissions == mineru.saves == 1
            points = bundle.vector_store.points[generation]
            assert {u.entity_kind for u in points.values()} >= {"block", "page"}
            assert all(str(u.content_reference.knowledge_base_id) == base for u in points.values())
            assert all(str(u.content_reference.document_id) == document for u in points.values())
            assert r"C:\private\source.pdf" not in "\n".join(
                u.model_dump_json() for u in points.values()
            )
            assert "x" * 1000 not in "\n".join(u.model_dump_json() for u in points.values())
            store = client.app.state.knowledge_service.store
            ids = ArtifactIds(UUID(base), UUID(document), job.candidate_canonical_id)
            source_records = json.loads(
                _filesystem_path(store.version_root(ids) / "manifests/artifacts.json").read_bytes()
            )["artifacts"]
            assert any(r["relativePath"].startswith("source/original.") for r in source_records)
            canonical_ids = ArtifactIds(UUID(base), UUID(document), UUID(version))
            manifest = json.loads(
                _filesystem_path(
                    store.version_root(canonical_ids) / "manifests/canonical.json"
                ).read_bytes()
            )
            artifacts = manifest["artifacts"]
            for suffix in (
                "raw-result.zip",
                "document.md",
                "document_content_list.json",
                "assets/diagram.png",
                "assets/table.png",
                "assets/formula.png",
                "provider-extra.bin",
            ):
                assert any(r["relative_path"].endswith(suffix) for r in artifacts)
            for record in artifacts:
                ref = ArtifactReference(
                    canonical_ids,
                    PurePosixPath(record["relative_path"]),
                    record["size_bytes"],
                    record["sha256"],
                )
                with store.open_verified(ref) as stream:
                    assert stream.read(1)
            delete = client.delete(route, headers=HEADERS)
            assert delete.status_code == 200 and delete.json()["state"] in {"deleting", "deleted"}
            deletion_route = f"/api/v1/knowledge-bases/{base}/document-deletions"
            deadline = time.monotonic() + 10
            while True:
                progress = client.get(deletion_route, headers=HEADERS)
                assert progress.status_code == 200
                deletion = next(item for item in progress.json() if item["documentId"] == document)
                if deletion["state"] != "deleting" or time.monotonic() >= deadline:
                    break
                time.sleep(0.05)
            assert deletion["state"] == "deleted", deletion
            repeated = client.delete(route, headers=HEADERS).json()
            assert repeated["id"] == delete.json()["id"] and repeated["state"] == "deleted"
            assert not _filesystem_path(store.version_root(canonical_ids)).exists()
            assert not any(
                str(u.content_reference.document_id) == document
                for collection in bundle.vector_store.points.values()
                for u in collection.values()
            )
        assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash
    finally:
        engine.dispose()
