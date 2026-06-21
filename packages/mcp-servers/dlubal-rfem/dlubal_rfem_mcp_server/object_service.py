from __future__ import annotations

from collections.abc import Callable
from typing import Any

from google.protobuf.json_format import MessageToDict, ParseDict

from .schema_catalog import SchemaCatalog
from .session import RfemSession


def _serialize(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize(item) for item in value]
    if hasattr(value, "DESCRIPTOR"):
        return MessageToDict(value, preserving_proto_field_name=True)
    return str(value)


class RfemObjectService:
    def __init__(
        self,
        session: RfemSession,
        catalog: SchemaCatalog,
        *,
        parse_dict: Callable[..., Any] = ParseDict,
    ) -> None:
        self.session = session
        self.catalog = catalog
        self._parse_dict = parse_dict

    def _app(self) -> Any:
        return self.session.get_active_app()

    def _message(self, pathname: str, request: dict[str, Any]) -> Any:
        message_type, model_type = self.catalog.dependencies(pathname)
        validated = model_type(**request).model_dump(exclude_none=True)
        message = message_type()
        return self._parse_dict(
            js_dict=validated,
            message=message,
            ignore_unknown_fields=False,
        )

    def get_active_model_info(self) -> dict[str, Any]:
        return {"activeModel": _serialize(self._app().get_active_model())}

    def run_calculation(self) -> dict[str, str]:
        self._app().calculate_all()
        return {"status": "complete"}

    def close_all_models(self) -> dict[str, Any]:
        self._app().close_all_models(save_changes=False)
        return {"status": "closed", "saveChanges": False}

    def create_model(self, model_name: str) -> dict[str, str]:
        if not model_name.strip():
            raise ValueError("model_name cannot be empty")
        self._app().create_model(name=model_name)
        return {"status": "created", "name": model_name}

    def get_object_list(
        self, object_identifiers: list[dict[str, Any]]
    ) -> list[Any]:
        return [
            self.get_object(int(item["no"]), str(item["pathname"]))
            for item in object_identifiers
        ]

    def get_object_id_list(self, object_type_enum: int) -> Any:
        return _serialize(
            self._app().get_object_id_list(object_type=int(object_type_enum))
        )

    def get_object(self, no: int, pathname: str) -> Any:
        message = self.catalog.new_message(pathname, no=int(no))
        return _serialize(self._app().get_object(message))

    def create_object(self, request: dict[str, Any], pathname: str) -> dict[str, str]:
        self._app().create_object(self._message(pathname, request))
        return {"status": "complete"}

    def update_object(self, request: dict[str, Any], pathname: str) -> dict[str, str]:
        self._app().update_object(self._message(pathname, request))
        return {"status": "complete"}

    def delete_object(self, request: dict[str, Any], pathname: str) -> dict[str, str]:
        self._app().delete_object(self._message(pathname, request))
        return {"status": "complete"}

    def create_object_list(
        self, object_data_list: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return self._mutate_list("create_object_list", object_data_list)

    def update_object_list(
        self, object_data_list: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return self._mutate_list("update_object_list", object_data_list)

    def delete_object_list(
        self, object_data_list: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return self._mutate_list("delete_object_list", object_data_list)

    def _mutate_list(
        self, method_name: str, object_data_list: list[dict[str, Any]]
    ) -> dict[str, Any]:
        messages = [
            self._message(str(item["pathname"]), dict(item["request"]))
            for item in object_data_list
        ]
        getattr(self._app(), method_name)(messages)
        return {"status": "complete", "count": len(messages)}
