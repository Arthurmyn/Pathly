"""Structured logging without personal data (DIP-51).

`configure_logging` puts one JSON object per line on stderr for every `pathly.*` logger:
`{"ts": ..., "level": ..., "logger": ..., "message": ..., <fields>}`. Fields come from the
`fields` dict a log call passes in `extra`. What is logged about a request is decided in
app/middleware.py and holds no query string, header, body, address or account id.
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional

ROOT = "pathly"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            entry.update(fields)
        return json.dumps(entry, sort_keys=True, default=str)


def configure_logging(level: Optional[str] = None) -> None:
    """Idempotent. The level is LOG_LEVEL (default INFO)."""
    logger = logging.getLogger(ROOT)
    logger.setLevel((level or os.environ.get("LOG_LEVEL", "INFO")).upper())
    if not any(getattr(h, "_pathly", False) for h in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        handler._pathly = True  # type: ignore[attr-defined]
        logger.addHandler(handler)
