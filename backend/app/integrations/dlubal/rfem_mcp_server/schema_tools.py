from __future__ import annotations

import importlib
import inspect
import json
import sys
from pathlib import Path
from typing import Any


def snake_to_pascal(value: str) -> str:
    return "".join(part.capitalize() for part in value.split("_") if part)


def get_dlubal_package_path() -> Path:
    package_path = _find_dlubal_pydantic_schema_path()
    if package_path is not None:
        return package_path

    candidates = [
        Path(sys.executable).parent / "Lib" / "site-packages",
        Path(sys.executable).parent.parent / "Lib" / "site-packages",
    ]
    for site_packages in candidates:
        if str(site_packages) not in sys.path and site_packages.exists():
            sys.path.append(str(site_packages))
        package_path = _find_dlubal_pydantic_schema_path()
        if package_path is not None:
            return package_path
    return candidates[0] / "dlubal" / "pydantic_schema"


def _find_dlubal_pydantic_schema_path() -> Path | None:
    spec = importlib.util.find_spec("dlubal.pydantic_schema")
    locations = getattr(spec, "submodule_search_locations", None) if spec else None
    if not locations:
        return None
    return Path(next(iter(locations)))


def resolve_module_path(user_path: str, *, root_path: Path | None = None) -> str:
    text = str(user_path or "").strip()
    if not text:
        raise ValueError("Pathname cannot be empty.")
    if "." in text and not text.endswith(".py"):
        text = text.replace(".", "/")

    root = root_path or get_dlubal_package_path()
    direct = root / text
    if direct.is_file():
        return _relative_path(direct, root)

    clean_input = text.replace(".py", "").replace("_p2p", "")
    clean_name = clean_input.split("/")[-1]
    matches: list[str] = []
    for file_path in root.rglob("*.py"):
        if file_path.name == "__init__.py":
            continue
        rel = _relative_path(file_path, root)
        stem = file_path.stem.replace("_p2p", "")
        if stem.lower() == clean_name.lower():
            if "/" not in clean_input or clean_input.lower() in rel.lower().replace("_p2p", ""):
                matches.append(rel)
    if not matches:
        for file_path in root.rglob("*.py"):
            rel = _relative_path(file_path, root)
            if text.lower() in rel.lower():
                matches.append(rel)
    if not matches:
        raise ValueError(f"Could not resolve Dlubal API module path for '{user_path}'.")

    p2p_matches = sorted(path for path in matches if path.endswith("_p2p.py"))
    return (p2p_matches or sorted(matches, key=len))[0]


def get_msg_class(pathname: str, *, root_path: Path | None = None):
    resolved = resolve_module_path(pathname, root_path=root_path)
    module_path = resolved.replace("/", ".").replace(".py", "").replace("_p2p", "_pb2")
    module = importlib.import_module(f"dlubal.api.{module_path}")
    class_name = _class_name_from_path(resolved)
    classes = {name: cls for name, cls in inspect.getmembers(module, inspect.isclass)}
    if class_name not in classes:
        raise AttributeError(f"Class '{class_name}' not found in dlubal.api.{module_path}.")
    return classes[class_name]


def pull_dependencies(pathname: str, *, root_path: Path | None = None):
    resolved = resolve_module_path(pathname, root_path=root_path)
    pydantic_module_path = resolved.replace("/", ".").replace(".py", "")
    api_module_path = pydantic_module_path.replace("_p2p", "_pb2")

    pydantic_module = importlib.import_module(f"dlubal.pydantic_schema.{pydantic_module_path}")
    api_module = importlib.import_module(f"dlubal.api.{api_module_path}")
    class_name = _class_name_from_path(resolved)

    pydantic_classes = {
        name: cls for name, cls in inspect.getmembers(pydantic_module, inspect.isclass)
    }
    api_classes = {name: cls for name, cls in inspect.getmembers(api_module, inspect.isclass)}
    if class_name not in pydantic_classes:
        raise AttributeError(
            f"Pydantic class '{class_name}' not found in {pydantic_module_path}."
        )
    if class_name not in api_classes:
        raise AttributeError(f"Proto class '{class_name}' not found in {api_module_path}.")
    return api_classes[class_name](), pydantic_classes[class_name]


def parse_dict_to_message(data: dict[str, Any], message: Any) -> None:
    from google.protobuf.json_format import ParseDict

    ParseDict(js_dict=data, message=message, ignore_unknown_fields=True)


def load_pydantic_schema(filepath: str, *, root_path: Path | None = None) -> dict[str, Any]:
    resolved = resolve_module_path(filepath, root_path=root_path)
    pydantic_module_path = resolved.replace("/", ".").replace(".py", "")
    module = importlib.import_module(f"dlubal.pydantic_schema.{pydantic_module_path}")
    class_name = _class_name_from_path(resolved)
    classes = {name: cls for name, cls in inspect.getmembers(module, inspect.isclass)}
    if class_name not in classes:
        raise ValueError(f"Model '{class_name}' not found in '{pydantic_module_path}'.")
    return classes[class_name].model_json_schema()


def list_dlubal_api_files() -> str:
    root = get_dlubal_package_path()
    if not root.exists():
        return "[]"
    valid_names = set()
    for file_path in root.rglob("*.py"):
        if file_path.name == "__init__.py":
            continue
        if file_path.name.endswith("_pb2.py") or file_path.name.endswith("_pb2_grpc.py"):
            continue
        valid_names.add(file_path.stem.replace("_p2p", ""))
    return json.dumps(sorted(valid_names), ensure_ascii=False)


def _relative_path(file_path: Path, root: Path) -> str:
    return str(file_path.relative_to(root)).replace("\\", "/")


def _class_name_from_path(pathname: str) -> str:
    object_name = pathname.split("/")[-1].replace(".py", "")
    object_base = object_name.split("_p2p")[0]
    return snake_to_pascal(object_base)
