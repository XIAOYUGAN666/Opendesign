from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.rfem.schema_resolver import message_class
from app.integrations.dlubal.rfem_mcp_server.schema_tools import parse_dict_to_message


def decode_object(data: dict[str, Any], pathname: str):
    message = message_class(pathname)()
    parse_dict_to_message(data, message)
    return message


def encode_object(value: Any) -> str:
    return str(value)
