from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.schema_tools import parse_dict_to_message


def decode_object(data: dict[str, Any], pathname: str):
    return parse_dict_to_message(data, pathname)


def encode_object(value: Any) -> str:
    return str(value)
