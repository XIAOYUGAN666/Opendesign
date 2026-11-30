from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.workspaces.sync_schemas import WorkspaceChangeSetCreate


def _operation(kind: str) -> dict[str, object]:
    result: dict[str, object] = {
        "client_operation_id": str(uuid4()),
        "kind": kind,
        "relative_path": "src/model.py",
    }
    if kind in {"modify", "delete"}:
        result["baseline_sha256"] = "a" * 64
    if kind in {"add", "modify"}:
        result["result_sha256"] = "b" * 64
        result["size_bytes"] = 1
    return result


def _changeset(*operations: dict[str, object]) -> dict[str, object]:
    return {
        "snapshot_id": str(uuid4()),
        "sandbox_generation": 1,
        "operations": list(operations),
    }


@pytest.mark.parametrize("kind", ["add", "modify", "delete"])
def test_changeset_accepts_the_three_discriminated_operation_kinds(kind: str) -> None:
    parsed = WorkspaceChangeSetCreate.model_validate(_changeset(_operation(kind)))

    assert parsed.operations[0].kind.value == kind


@pytest.mark.parametrize("kind", ["add", "modify"])
def test_content_operations_require_hash_and_allow_empty_content(kind: str) -> None:
    operation = _operation(kind)
    operation.pop("result_sha256")
    operation["size_bytes"] = 0

    with pytest.raises(ValidationError):
        WorkspaceChangeSetCreate.model_validate(_changeset(operation))

    operation["result_sha256"] = "b" * 64
    parsed = WorkspaceChangeSetCreate.model_validate(_changeset(operation))
    assert parsed.operations[0].size_bytes == 0


def test_delete_forbids_result_content() -> None:
    operation = _operation("delete")
    operation["result_sha256"] = "b" * 64
    operation["size_bytes"] = 1

    with pytest.raises(ValidationError):
        WorkspaceChangeSetCreate.model_validate(_changeset(operation))


def test_changeset_rejects_duplicate_ids_paths_and_casefolded_paths() -> None:
    first = _operation("add")
    second = _operation("add")
    second["client_operation_id"] = first["client_operation_id"]
    second["relative_path"] = "SRC/Model.py"

    with pytest.raises(ValidationError):
        WorkspaceChangeSetCreate.model_validate(_changeset(first, second))


def test_changeset_requires_positive_generation_and_forbids_unknown_fields() -> None:
    payload = _changeset(_operation("add"))
    payload["sandbox_generation"] = 0
    payload["unexpected"] = True

    with pytest.raises(ValidationError):
        WorkspaceChangeSetCreate.model_validate(payload)
