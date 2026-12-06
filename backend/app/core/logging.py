"""Structured JSON logging with automatic secret masking."""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|secret|token|api[_-]?key|authorization|private[_-]?key|credential)",
    re.IGNORECASE,
)


def mask_sensitive_data(data: Any) -> Any:
    """Recursively mask sensitive fields before writing to logs."""
    if isinstance(data, dict):
        return {
            k: ("***REDACTED***" if SENSITIVE_KEY_PATTERN.search(str(k)) else mask_sensitive_data(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    if isinstance(data, str):
        return re.sub(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", r"\1***REDACTED***", data)
    return data


class JsonFormatter(logging.Formatter):
    """Formats log records as structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": mask_sensitive_data(record.getMessage()),
        }
        if hasattr(record, "correlation_id"):
            payload["correlation_id"] = record.correlation_id
        if hasattr(record, "extra_data"):
            payload["data"] = mask_sensitive_data(record.extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
