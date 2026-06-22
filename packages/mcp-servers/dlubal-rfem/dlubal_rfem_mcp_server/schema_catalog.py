from __future__ import annotations

import importlib
import inspect
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any


def snake_to_pascal(value: str) -> str:
    return "".join(part.capitalize() for part in value.split("_") if part)


def default_schema_root() -> Path:
    import dlubal.pydantic_schema

    return Path(next(iter(dlubal.pydantic_schema.__path__))).resolve()


class SchemaCatalog:
    def __init__(
        self,
        root_path: str | Path | None = None,
        *,
        module_importer: Callable[[str], ModuleType | Any] = importlib.import_module,
    ) -> None:
        self._root_path = Path(root_path).resolve() if root_path is not None else None
        self._import_module = module_importer

    @property
    def root_path(self) -> Path:
        if self._root_path is None:
            self._root_path = default_schema_root()
        return self._root_path

    def list_api_files(self) -> list[str]:
        if not self.root_path.is_dir():
            raise FileNotFoundError(f"Dlubal schema directory not found: {self.root_path}")
        files: list[str] = []
        for path in self.root_path.rglob("*.py"):
            if path.name == "__init__.py" or path.name.endswith(
                ("_pb2.py", "_pb2_grpc.py")
            ):
                continue
            files.append(path.relative_to(self.root_path).as_posix())
        return sorted(files)

    def resolve_module_path(self, user_path: str) -> str:
        normalized = str(user_path).strip().replace("\\", "/")
        if not normalized:
            raise ValueError("Dlubal schema path cannot be empty")
        if normalized.startswith("/") or ":" in normalized.split("/", 1)[0]:
            raise ValueError("Dlubal schema path must be relative")

        path = PurePosixPath(normalized.replace(".", "/") if "/" not in normalized and "." in normalized and not normalized.endswith(".py") else normalized)
        if ".." in path.parts:
            raise ValueError("Dlubal schema path cannot traverse outside the schema root")

        files = self.list_api_files()
        candidate = path.as_posix()
        if candidate in files:
            return candidate

        requested_name = path.name.removesuffix(".py").removesuffix("_p2p").lower()
        matches = [
            item
            for item in files
            if PurePosixPath(item).stem.removesuffix("_p2p").lower() == requested_name
        ]
        if not matches:
            raise ValueError(f"Unknown Dlubal schema path: {user_path}")
        matches.sort(key=lambda item: (not item.endswith("_p2p.py"), len(item), item))
        return matches[0]

    def load_schema(self, user_path: str) -> dict[str, Any]:
        _, model = self.dependencies(user_path)
        return model.model_json_schema()

    def new_message(self, user_path: str, **values: Any) -> Any:
        message_type, _ = self.dependencies(user_path)
        return message_type(**values)

    def dependencies(self, user_path: str) -> tuple[type[Any], type[Any]]:
        relative = self.resolve_module_path(user_path)
        module_suffix = relative.removesuffix(".py").replace("/", ".")
        object_name = snake_to_pascal(
            PurePosixPath(relative).stem.removesuffix("_p2p")
        )

        pydantic_module = self._import_module(
            f"dlubal.pydantic_schema.{module_suffix}"
        )
        protobuf_module = self._import_module(
            f"dlubal.api.{module_suffix.replace('_p2p', '_pb2')}"
        )
        model = getattr(pydantic_module, object_name, None)
        message_type = getattr(protobuf_module, object_name, None)
        if not inspect.isclass(model) or not inspect.isclass(message_type):
            raise ValueError(
                f"Dlubal schema '{relative}' does not expose {object_name}"
            )
        return message_type, model
