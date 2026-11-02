from __future__ import annotations

from uuid import uuid4

from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS
from tests.integration.knowledge.test_knowledge_management_api import published_client


def test_native_image_intake_is_private_scoped_and_publishes_actual_pixels(
    postgres_url, tmp_path, monkeypatch
):
    from dataclasses import replace

    from PIL import Image

    from src.modules.knowledge.composition import DenseEmbedding
    from src.modules.knowledge.revisions import KnowledgeRevisionPublisher
    from tests.integration.knowledge.test_default_ingestion_pipeline import _integrations

    errors = []
    original_fail = KnowledgeRevisionPublisher._fail

    async def capture_failure(self, operation_id, error):
        errors.append(error)
        await original_fail(self, operation_id, error)

    monkeypatch.setattr(KnowledgeRevisionPublisher, "_fail", capture_failure)
    from tests.integration.knowledge.test_knowledge_management_api import wait_operation
    from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS

    image = tmp_path / "real.png"
    Image.new("RGB", (17, 23), "red").save(image)

    class Visual:
        async def embed_assets(self, inputs):
            assert all(item.text is None and item.media_type == "image/png" for item in inputs)
            return tuple(
                DenseEmbedding(
                    attribution_id=item.attribution_id,
                    model="google/gemini-embedding-2",
                    dimensions=768,
                    input_sha256=item.input_sha256,
                    values=(1.0,) + (0.0,) * 767,
                )
                for item in inputs
            )

    bundle = replace(_integrations(), multimodal_embeddings=Visual())
    with published_client(postgres_url, tmp_path, bundle) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        intake_path = f"/api/internal/v1/knowledge-bases/{base}/documents/{document}/image-intakes"
        body = {"idempotencyKey": str(uuid4()), "selectedPath": str(image)}
        assert client.post(intake_path, headers=HEADERS, json=body).status_code == 403
        intake = client.post(intake_path, headers=TAURI_HEADERS, json=body)
        assert intake.status_code == 200
        assert str(image) not in intake.text
        asset = intake.json()
        preview = client.get(
            path + f"/versions/{asset['intakeId']}/assets/{asset['assetId']}", headers=HEADERS
        )
        assert preview.status_code == 200
        mutation = client.post(
            path + "/chunk-mutations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "create",
                "create": {
                    "chunkId": str(uuid4()),
                    "content": {"kind": "image", "assetIds": [asset["assetId"]]},
                },
            },
        )
        assert mutation.status_code == 202
        result = wait_operation(client, mutation.json()["operationId"])
        assert not errors
        assert result["state"] == "applied"
        download = client.get(
            path + f"/versions/{result['publishedVersionId']}/download", headers=HEADERS
        )
        assert download.status_code == 200 and download.json()["mediaType"] == "application/pdf"
        published_image = client.get(
            path + f"/versions/{result['publishedVersionId']}/assets/{asset['assetId']}",
            headers=HEADERS,
        )
        assert published_image.content == preview.content


def test_invalid_image_intake_leaves_no_receipt_or_artifact_and_can_retry(postgres_url, tmp_path):
    from PIL import Image

    from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS

    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/internal/v1/knowledge-bases/{base}/documents/{document}/image-intakes"
        source = tmp_path / "selected.png"
        source.write_bytes(b"not an image")
        body = {"idempotencyKey": str(uuid4()), "selectedPath": str(source)}
        response = client.post(path, headers=TAURI_HEADERS, json=body)
        assert response.status_code == 422 and str(source) not in response.text
        root = tmp_path / "data" / "knowledge" / "artifacts" / base / document
        assert not list(root.glob("*/derived/manual/*/image.png"))
        Image.new("RGB", (4, 4), "blue").save(source)
        assert client.post(path, headers=TAURI_HEADERS, json=body).status_code == 200


def test_asset_range_is_exact_and_scoped(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        page = client.get(path + "/chunks", headers=HEADERS).json()
        preview = client.get(path + f"/previews/{page['versionId']}", headers=HEADERS)
        assert preview.status_code == 200
        assert preview.json()["status"] == "ready" and preview.json()["pageCount"] == 1
        asset = f"/versions/{page['versionId']}/assets/{preview.json()['assetId']}"
        source = client.get(path + asset, headers=HEADERS)
        assert source.status_code == 200 and source.content.startswith(b"%PDF-")
        response = client.get(path + asset, headers={**HEADERS, "Range": "bytes=0-4"})
        assert response.status_code == 206 and response.content == source.content[:5]
        assert response.headers["Content-Range"] == f"bytes 0-4/{len(source.content)}"
        assert (
            client.get(path + asset, headers={**HEADERS, "Range": "bytes=999999999-"}).status_code
            == 416
        )
        assert (
            client.get(path.replace(document, str(uuid4())) + asset, headers=HEADERS).status_code
            == 404
        )
        assert (
            client.get(path.replace(base, str(uuid4())) + asset, headers=HEADERS).status_code == 404
        )


def test_preview_covers_unselected_pages(postgres_url, tmp_path):
    from pypdf import PdfWriter

    source = tmp_path / "whole.pdf"
    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=100, height=100)
    with source.open("wb") as stream:
        writer.write(stream)
    with published_client(postgres_url, tmp_path, source=source) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        page = client.get(
            path + "/chunks", headers=HEADERS, params={"search": "no matching chunk"}
        ).json()
        assert page["filteredTotal"] == 0
        preview = client.get(path + f"/previews/{page['versionId']}", headers=HEADERS).json()
        assert preview["status"] == "ready" and preview["pageCount"] == 3


def test_large_page_uses_scoped_content_assets(postgres_url, tmp_path):
    """Metadata fixture only; this does not claim provider/index publication proof."""
    import json

    from sqlalchemy import create_engine, text

    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        version = client.get(path + "/chunks", headers=HEADERS).json()["versionId"]
        body = "<table><tr><td>" + "content " * 10000 + "</td></tr></table>"
        engine = create_engine(postgres_url)
        with engine.begin() as connection:
            for ordinal in range(100):
                chunk = str(uuid4())
                connection.execute(
                    text(
                        "INSERT INTO knowledge_chunk_identities(id,document_id) VALUES (:id,:document)"
                    ),
                    {"id": chunk, "document": document},
                )
                connection.execute(
                    text(
                        "INSERT INTO knowledge_chunk_versions(version_id,chunk_id,document_id,revision,ordinal,point_kind,content_json,source_links_json,asset_ids_json,origin,input_sha256) VALUES (:version,:id,:document,1,:ordinal,'table',CAST(:content AS jsonb),'[]','[]','manual',:sha)"
                    ),
                    {
                        "version": version,
                        "id": chunk,
                        "document": document,
                        "ordinal": ordinal,
                        "content": json.dumps({"kind": "table", "html": body}),
                        "sha": "a" * 64,
                    },
                )
        page = client.get(
            path + "/chunks", headers=HEADERS, params={"pageSize": 100, "pointKinds": "table"}
        )
        assert page.status_code == 200 and len(page.content) < 1024 * 1024
        items = page.json()["items"]
        assert len(items) == 100 and all(
            item["content"] is None and item["contentAssetId"] for item in items
        )
        asset = client.get(
            path + f"/versions/{version}/assets/{items[0]['contentAssetId']}", headers=HEADERS
        )
        assert asset.status_code == 200 and asset.json()["html"] == body
        engine.dispose()
