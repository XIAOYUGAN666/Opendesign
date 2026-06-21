from __future__ import annotations

import json
import logging
from datetime import UTC, datetime


_STANDARD_RECORD_FIELDS = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__)
_SECRET_FIELD_MARKERS = ("key", "token", "authorization", "header")


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for name, value in record.__dict__.items():
            lower_name = name.lower()
            if name in _STANDARD_RECORD_FIELDS or any(marker in lower_name for marker in _SECRET_FIELD_MARKERS):
                continue
            payload[name] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_json_logging(stream: object | None = None) -> None:
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for handler in root.handlers:
        if getattr(handler, "_opendesign_json", False):
            if stream is not None and isinstance(handler, logging.StreamHandler):
                handler.setStream(stream)
            return

    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    setattr(handler, "_opendesign_json", True)
    root.addHandler(handler)
