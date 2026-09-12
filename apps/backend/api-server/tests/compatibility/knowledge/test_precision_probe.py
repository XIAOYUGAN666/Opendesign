from __future__ import annotations

import httpx
import pytest

from tests.compatibility.knowledge.precision_probe import PrecisionProbe, validate_cdn_override


def test_batch_result_correlates_data_id_without_inventing_task_id():
    def handle(request):
        assert request.url.path == "/api/v4/extract-results/batch/synthetic-batch"
        assert request.headers["authorization"] == "Bearer synthetic-token"
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "batch_id": "synthetic-batch",
                    "extract_result": [
                        {
                            "state": "done",
                            "data_id": "synthetic-data",
                            "file_name": "fixture.pdf",
                            "full_zip_url": "https://cdn-mineru.openxlab.org.cn/synthetic.zip",
                        }
                    ],
                },
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as api:
        probe = PrecisionProbe("synthetic-token", api=api)
        result = probe.batch_result("synthetic-batch", "synthetic-data")
    assert result["state"] == "done" and result["data_id"] == "synthetic-data"
    assert "task_id" not in result


@pytest.mark.parametrize("kind", ["wrong-batch", "wrong-data", "duplicate-data"])
def test_batch_result_rejects_wrong_or_ambiguous_identity(kind):
    row = {"state": "done", "data_id": "wrong" if kind == "wrong-data" else "synthetic-data"}
    body = {
        "code": 0,
        "data": {
            "batch_id": "wrong" if kind == "wrong-batch" else "synthetic-batch",
            "extract_result": [row, row] if kind == "duplicate-data" else [row],
        },
    }
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body))
        ) as api,
        pytest.raises(ValueError, match="identity"),
    ):
        PrecisionProbe("synthetic-token", api=api).batch_result("synthetic-batch", "synthetic-data")


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "198.18.0.27", "10.0.0.1", "169.254.169.254", "not-an-ip"]
)
def test_cdn_override_refuses_non_public_addresses(address):
    with pytest.raises(ValueError):
        validate_cdn_override(address)


def test_cdn_override_accepts_only_a_public_address_or_no_override():
    assert validate_cdn_override(None) is None
    assert validate_cdn_override("1.1.1.1") == "1.1.1.1"


def test_single_url_submission_and_poll_preserve_both_identities():
    import json

    data_id = None

    def handle(request):
        nonlocal data_id
        assert request.headers["authorization"] == "Bearer synthetic-token"
        if request.method == "POST":
            assert request.url.path == "/api/v4/extract/task"
            body = json.loads(request.content)
            assert body["url"] == "https://example.org/synthetic.html"
            assert body["model_version"] == "MinerU-HTML"
            data_id = body["data_id"]
            return httpx.Response(200, json={"code": 0, "data": {"task_id": "synthetic-task"}})
        assert request.url.path == "/api/v4/extract/task/synthetic-task"
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {"task_id": "synthetic-task", "data_id": data_id, "state": "done"},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as api:
        probe = PrecisionProbe("synthetic-token", api=api)
        task, correlation = probe.submit_url("https://example.org/synthetic.html")
        assert task == "synthetic-task" and correlation == data_id
        assert probe.task_result(task, correlation)["state"] == "done"


@pytest.mark.parametrize("field", ["task_id", "data_id"])
def test_single_url_poll_rejects_identity_mismatch(field):
    data = {"task_id": "synthetic-task", "data_id": "synthetic-data", "state": "done"}
    data[field] = "wrong"
    with (
        httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json={"code": 0, "data": data})
            )
        ) as api,
        pytest.raises(ValueError, match="identity"),
    ):
        PrecisionProbe("synthetic-token", api=api).task_result("synthetic-task", "synthetic-data")
