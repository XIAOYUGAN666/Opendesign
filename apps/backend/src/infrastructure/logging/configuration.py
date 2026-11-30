from __future__ import annotations

import logging
import re

_MAX_LOG_MESSAGE_LENGTH = 4096
_BEARER_PATTERN = re.compile(r"(?i)(\bauthorization\s*:\s*bearer\s+)\S+")
_DATABASE_URL_PATTERN = re.compile(r"(?i)\bpostgres(?:ql)?(?:\+\w+)?://[^\s,;]+")
_SENSITIVE_FIELD_PATTERN = re.compile(
    r"(?i)\b(authorization|token|password|secret|selected_path|selectedPath|"
    r"canonical_root_private|canonicalRootPrivate|canonical_root_key_private|"
    r"canonicalRootKeyPrivate)\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)


class SensitiveValueRedactingFilter(logging.Filter):
    """Redact local credentials and private workspace values before a handler emits them."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _BEARER_PATTERN.sub(r"\1[REDACTED]", message)
        redacted = _DATABASE_URL_PATTERN.sub("[REDACTED_DATABASE_URL]", redacted)
        redacted = _SENSITIVE_FIELD_PATTERN.sub(r"\1=[REDACTED]", redacted)
        if len(redacted) > _MAX_LOG_MESSAGE_LENGTH:
            redacted = f"{redacted[:_MAX_LOG_MESSAGE_LENGTH]}…[TRUNCATED]"
        record.msg = redacted
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        return True


def _install_filter(target: logging.Filterer) -> None:
    if not any(isinstance(existing, SensitiveValueRedactingFilter) for existing in target.filters):
        target.addFilter(SensitiveValueRedactingFilter())


def configure_logging() -> None:
    """Keep access logging limited to Uvicorn's method/status/path record."""

    for logger_name in ("", "uvicorn", "uvicorn.access"):
        logger = logging.getLogger(logger_name)
        _install_filter(logger)
        for handler in logger.handlers:
            _install_filter(handler)
    logging.getLogger("uvicorn.access").propagate = True
