from __future__ import annotations

import logging

from google.protobuf.descriptor import Descriptor, FieldDescriptor

logger = logging.getLogger("dlubal_rfem_mcp_server.introspection")

_PREFIX = "dlubal.api."

_SCALAR = {
    FieldDescriptor.TYPE_DOUBLE: "float",
    FieldDescriptor.TYPE_FLOAT: "float",
    FieldDescriptor.TYPE_INT64: "int",
    FieldDescriptor.TYPE_UINT64: "int",
    FieldDescriptor.TYPE_INT32: "int",
    FieldDescriptor.TYPE_UINT32: "int",
    FieldDescriptor.TYPE_FIXED64: "int",
    FieldDescriptor.TYPE_FIXED32: "int",
    FieldDescriptor.TYPE_SFIXED32: "int",
    FieldDescriptor.TYPE_SFIXED64: "int",
    FieldDescriptor.TYPE_SINT32: "int",
    FieldDescriptor.TYPE_SINT64: "int",
    FieldDescriptor.TYPE_BOOL: "bool",
    FieldDescriptor.TYPE_STRING: "str",
    FieldDescriptor.TYPE_BYTES: "bytes",
}


def access_path(full_name: str) -> str:
    return full_name[len(_PREFIX) :] if full_name.startswith(_PREFIX) else full_name


def field_type(field) -> str:
    if field.enum_type is not None:
        base = f"enum {field.enum_type.name}"
    elif field.message_type is not None:
        base = f"-> {field.message_type.name}"
    else:
        base = _SCALAR.get(field.type, "scalar")
    if field.label == FieldDescriptor.LABEL_REPEATED:
        base = f"list[{base}]"
    return base


_REF_EXT = None


def _ref_ext():
    global _REF_EXT
    if _REF_EXT is None:
        try:
            from dlubal.api.rfem import referenced_object_pb2

            _REF_EXT = getattr(referenced_object_pb2, "referenced_objects", False)
        except Exception:
            _REF_EXT = False
    return _REF_EXT or None


def relation_of(field) -> str | None:
    ext = _ref_ext()
    if ext is None:
        return None
    try:
        refs = field.GetOptions().Extensions[ext]
        names = [ref.object_message_name for ref in refs if ref.object_message_name]
        return ", ".join(names) or None
    except Exception:
        return None


class Index:
    def __init__(self) -> None:
        self.objects: dict[str, list] = {}
        self.enums: dict[str, list] = {}
        self.by_path: dict[str, tuple] = {}
        self.methods: dict[str, tuple[str, str, str]] = {}
        self.helpers: dict[str, tuple[str, str, str]] = {}
        self.search: list[tuple[str, str, str, str]] = []
        self.error: str | None = None

    def _add_message(self, desc, seen: set[str]) -> None:
        if desc.full_name in seen:
            return
        seen.add(desc.full_name)
        path = access_path(desc.full_name)
        self.objects.setdefault(desc.name.lower(), []).append(desc)
        self.by_path[path.lower()] = ("object", desc)
        self.search.append((desc.name.lower(), path, "object", desc.name))
        for field in desc.fields:
            self.search.append(
                (
                    f"{desc.name}.{field.name}".lower(),
                    f"{path}.{field.name} : {field_type(field)}",
                    "field",
                    desc.name,
                )
            )
        for enum in desc.enum_types:
            self._add_enum(enum, seen)
        for nested in desc.nested_types:
            self._add_message(nested, seen)

    def _add_enum(self, enum, seen: set[str]) -> None:
        if enum.full_name in seen:
            return
        seen.add(enum.full_name)
        self.enums.setdefault(enum.name.lower(), []).append(enum)
        self.by_path[access_path(enum.full_name).lower()] = ("enum", enum)
        self.search.append((enum.name.lower(), access_path(enum.full_name), "enum", enum.name))
        for value in enum.values:
            self.search.append(
                (value.name.lower(), f"{enum.name}.{value.name}", "enum_value", enum.name)
            )


_INDEX: Index | None = None


def get_index() -> Index:
    global _INDEX
    if _INDEX is not None:
        return _INDEX

    idx = Index()
    try:
        import importlib
        import inspect as pyinspect
        import sys

        import dlubal.api.common
        import dlubal.api.rfem
        from google.protobuf.internal.enum_type_wrapper import EnumTypeWrapper

        roots = ("dlubal.api.rfem", "dlubal.api.common")
        seen: set[str] = set()
        for module_name, module in list(sys.modules.items()):
            if module is None or not module_name.startswith(roots):
                continue
            for obj in list(vars(module).values()):
                try:
                    if isinstance(obj, type):
                        descriptor = getattr(obj, "DESCRIPTOR", None)
                        if isinstance(descriptor, Descriptor):
                            idx._add_message(descriptor, seen)
                    elif isinstance(obj, EnumTypeWrapper):
                        idx._add_enum(obj.DESCRIPTOR, seen)
                except Exception:
                    continue

        app_cls = getattr(dlubal.api.rfem, "Application", None)
        if app_cls is not None:
            for method_name, member in pyinspect.getmembers(
                app_cls, predicate=pyinspect.isfunction
            ):
                if method_name.startswith("_"):
                    continue
                try:
                    signature = str(pyinspect.signature(member))
                except (TypeError, ValueError):
                    signature = "(...)"
                signature = (
                    signature.replace("(self, ", "(")
                    .replace("(self)", "()")
                    .replace(_PREFIX, "")
                )
                doc = (member.__doc__ or "").strip().splitlines()
                summary = doc[0].strip() if doc else ""
                idx.methods[method_name.lower()] = (method_name, signature, summary)
                idx.search.append(
                    (
                        method_name.lower(),
                        f"app.{method_name}{signature}",
                        "method",
                        method_name,
                    )
                )

        def first_doc_line(obj) -> str:
            doc = (obj.__doc__ or "").strip().splitlines()
            return doc[0].strip() if doc else ""

        def helper_signature(obj) -> str:
            try:
                return (
                    str(pyinspect.signature(obj))
                    .replace("(self, ", "(")
                    .replace("(self)", "()")
                    .replace(_PREFIX, "")
                )
            except (TypeError, ValueError):
                return "(...)"

        for module_name in ("dlubal.api.common.tree_table", "dlubal.api.common.table"):
            try:
                module = importlib.import_module(module_name)
            except Exception:
                continue
            short = module_name[len(_PREFIX) :]
            for function_name, fn in pyinspect.getmembers(module, pyinspect.isfunction):
                if function_name.startswith("_") or getattr(fn, "__module__", "") != module_name:
                    continue
                idx.helpers[function_name.lower()] = (
                    f"{short}.{function_name}",
                    helper_signature(fn),
                    first_doc_line(fn),
                )
                idx.search.append(
                    (
                        f"{short} {function_name}".lower(),
                        f"{short}.{function_name}{helper_signature(fn)}",
                        "helper",
                        function_name,
                    )
                )
            for class_name, cls in pyinspect.getmembers(module, pyinspect.isclass):
                if class_name.startswith("_") or getattr(cls, "__module__", "") != module_name:
                    continue
                methods = [
                    method
                    for method, _ in pyinspect.getmembers(cls, pyinspect.isfunction)
                    if not method.startswith("_")
                ]
                for method, fn in pyinspect.getmembers(cls, pyinspect.isfunction):
                    if not method.startswith("_"):
                        idx.helpers[f"{class_name}.{method}".lower()] = (
                            f"{short}.{class_name}.{method}",
                            helper_signature(fn),
                            first_doc_line(fn),
                        )
                idx.helpers.setdefault(
                    class_name.lower(),
                    (
                        f"{short}.{class_name}",
                        "",
                        "class - methods: " + ", ".join(methods) + " (.data = pandas DataFrame)",
                    ),
                )
                idx.search.append(
                    (
                        f"{short} {class_name}".lower(),
                        f"{short}.{class_name} - methods: {', '.join(methods)}",
                        "helper",
                        class_name,
                    )
                )

        logger.info(
            "RFEM API index: %d objects, %d enums, %d methods, %d helpers, %d entries",
            len(idx.objects),
            len(idx.enums),
            len(idx.methods),
            len(idx.helpers),
            len(idx.search),
        )
    except Exception as exc:
        idx.error = (
            f"Could not import dlubal.api.rfem for introspection: {exc}. "
            "Is the RFEM 6.14-compatible dlubal.api package installed?"
        )
        logger.error("RFEM API index build failed: %s", exc)

    _INDEX = idx
    return idx
