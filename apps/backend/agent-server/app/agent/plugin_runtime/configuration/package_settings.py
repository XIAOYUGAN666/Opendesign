"""Persist non-secret configuration declared by the signed package."""

import json
from threading import RLock

from jsonschema_rs import validator_for

from ..package.trust import read_json
from .store import atomic_write

CONFIGURATION_ENV = "PLUGIN_CONFIGURATION"


class PackageSettings:
    def __init__(self):
        self._lock = RLock()

    @staticmethod
    def schema(metadata):
        native = metadata.manifest.get("extensions", {}).get("io.github.xiaoyugan666.native", {})
        path = native.get("configurationSchemaPath")
        return read_json(metadata.read(path)) if path else {"type": "object", "properties": {}}

    @staticmethod
    def ordinary_schema(schema, slots):
        properties = {
            key: field for key, field in schema.get("properties", {}).items()
            if key not in slots and not field.get("writeOnly") and field.get("format") != "password"
        }
        return {"type": "object", "properties": properties, "additionalProperties": False,
                "required": [key for key in schema.get("required", []) if key in properties]}

    def read(self, data_dir, schema):
        with self._lock:
            try:
                state = read_json((data_dir / "configuration.json").read_bytes())
            except FileNotFoundError:
                return 0, {}
            values = {name: value for name, value in state["values"].items() if name in schema["properties"]}
            return state["revision"], values

    def process_configuration(self, metadata, data_dir) -> str | None:
        native = metadata.manifest.get("extensions", {}).get("io.github.xiaoyugan666.native", {})
        if not native.get("configurationSchemaPath"):
            return None
        slots = {slot["fieldId"] for slot in native.get("secretSlots", [])}
        schema = self.ordinary_schema(self.schema(metadata), slots)
        if not schema["properties"]:
            return None
        revision, values = self.read(data_dir, schema)
        if revision and not validator_for(schema).is_valid(values):
            raise ValueError("invalidConfiguration")
        return json.dumps(values, ensure_ascii=True, separators=(",", ":"))

    def save(self, data_dir, schema, values, expected_revision):
        if not validator_for(schema).is_valid(values):
            raise ValueError("invalidConfiguration")
        with self._lock:
            revision, current = self.read(data_dir, schema)
            if expected_revision != revision:
                raise ValueError("configurationConflict")
            if current != values:
                revision += 1
                atomic_write(data_dir / "configuration.json", json.dumps({"revision": revision, "values": values}, ensure_ascii=False))
            return revision
