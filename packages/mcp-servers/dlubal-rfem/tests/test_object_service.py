from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from dlubal_rfem_mcp_server.object_service import RfemObjectService
from dlubal_rfem_mcp_server.schema_catalog import SchemaCatalog


class NodeModel(BaseModel):
    no: int
    coordinate_1: float | None = None


class NodeMessage:
    def __init__(self, no: int = 0) -> None:
        self.no = no
        self.coordinate_1: float | None = None


def make_catalog(tmp_path: Path) -> SchemaCatalog:
    schema_file = tmp_path / "structure_core" / "node_p2p.py"
    schema_file.parent.mkdir(parents=True)
    schema_file.write_text("# test schema", encoding="utf-8")

    modules = {
        "dlubal.pydantic_schema.structure_core.node_p2p": SimpleNamespace(
            Node=NodeModel
        ),
        "dlubal.api.structure_core.node_pb2": SimpleNamespace(Node=NodeMessage),
    }
    return SchemaCatalog(tmp_path, module_importer=modules.__getitem__)


def test_schema_catalog_lists_and_loads_schema(tmp_path: Path) -> None:
    catalog = make_catalog(tmp_path)
    (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "ignored_pb2.py").write_text("", encoding="utf-8")

    assert catalog.list_api_files() == ["structure_core/node_p2p.py"]
    schema = catalog.load_schema("node")

    assert schema["title"] == "NodeModel"
    assert "no" in schema["properties"]


@pytest.mark.parametrize("path", ["../secret.py", "C:/secret.py", "", "/absolute.py"])
def test_schema_catalog_rejects_paths_outside_schema_root(
    path: str, tmp_path: Path
) -> None:
    catalog = make_catalog(tmp_path)

    with pytest.raises(ValueError):
        catalog.resolve_module_path(path)


class FakeApplication:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    def get_active_model(self) -> str:
        return "demo.rf6"

    def calculate_all(self) -> None:
        self.calls.append(("calculate_all", None))

    def close_all_models(self, save_changes: bool) -> None:
        self.calls.append(("close_all_models", save_changes))

    def create_model(self, name: str) -> None:
        self.calls.append(("create_model", name))

    def get_object(self, message: NodeMessage) -> dict[str, Any]:
        self.calls.append(("get_object", message.no))
        return {"no": message.no}

    def get_object_id_list(self, object_type: int) -> list[int]:
        self.calls.append(("get_object_id_list", object_type))
        return [1, 2]

    def create_object(self, message: NodeMessage) -> None:
        self.calls.append(("create_object", (message.no, message.coordinate_1)))

    def update_object(self, message: NodeMessage) -> None:
        self.calls.append(("update_object", (message.no, message.coordinate_1)))

    def delete_object(self, message: NodeMessage) -> None:
        self.calls.append(("delete_object", (message.no, message.coordinate_1)))

    def create_object_list(self, messages: list[NodeMessage]) -> None:
        self.calls.append(("create_object_list", [message.no for message in messages]))

    def update_object_list(self, messages: list[NodeMessage]) -> None:
        self.calls.append(("update_object_list", [message.no for message in messages]))

    def delete_object_list(self, messages: list[NodeMessage]) -> None:
        self.calls.append(("delete_object_list", [message.no for message in messages]))


def make_service(tmp_path: Path) -> tuple[RfemObjectService, FakeApplication]:
    app = FakeApplication()

    def parse_dict(
        *, js_dict: dict[str, Any], message: NodeMessage, ignore_unknown_fields: bool
    ) -> NodeMessage:
        assert ignore_unknown_fields is False
        for key, value in js_dict.items():
            setattr(message, key, value)
        return message

    service = RfemObjectService(
        SimpleNamespace(get_active_app=lambda: app),
        make_catalog(tmp_path),
        parse_dict=parse_dict,
    )
    return service, app


def test_service_runs_lifecycle_and_read_operations(tmp_path: Path) -> None:
    service, app = make_service(tmp_path)

    assert service.get_active_model_info() == {"activeModel": "demo.rf6"}
    assert service.run_calculation() == {"status": "complete"}
    assert service.create_model("demo") == {"status": "created", "name": "demo"}
    assert service.get_object(7, "node") == {"no": 7}
    assert service.get_object_id_list(10) == [1, 2]
    assert service.close_all_models() == {"status": "closed", "saveChanges": False}
    assert ("calculate_all", None) in app.calls


@pytest.mark.parametrize(
    ("method_name", "expected_call"),
    [
        ("create_object", "create_object"),
        ("update_object", "update_object"),
        ("delete_object", "delete_object"),
    ],
)
def test_service_validates_single_object_mutations(
    method_name: str, expected_call: str, tmp_path: Path
) -> None:
    service, app = make_service(tmp_path)

    result = getattr(service, method_name)(
        {"no": 3, "coordinate_1": 1.5}, "node"
    )

    assert result["status"] == "complete"
    assert (expected_call, (3, 1.5)) in app.calls


@pytest.mark.parametrize(
    ("method_name", "expected_call"),
    [
        ("create_object_list", "create_object_list"),
        ("update_object_list", "update_object_list"),
        ("delete_object_list", "delete_object_list"),
    ],
)
def test_service_validates_batch_object_mutations(
    method_name: str, expected_call: str, tmp_path: Path
) -> None:
    service, app = make_service(tmp_path)
    items = [
        {"pathname": "node", "request": {"no": 1}},
        {"pathname": "node", "request": {"no": 2}},
    ]

    result = getattr(service, method_name)(items)

    assert result == {"status": "complete", "count": 2}
    assert (expected_call, [1, 2]) in app.calls


def test_service_reads_multiple_objects(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)

    result = service.get_object_list(
        [
            {"no": 1, "pathname": "node"},
            {"no": 2, "pathname": "node"},
        ]
    )

    assert result == [{"no": 1}, {"no": 2}]
