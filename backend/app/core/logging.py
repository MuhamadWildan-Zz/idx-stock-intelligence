"""Structured logging configuration with Asia/Jakarta timezone support."""

import logging
import sys
from datetime import datetime
from zoneinfo import ZoneInfo


class JakartaFormatter(logging.Formatter):
    """Custom log formatter using Asia/Jakarta local time."""

    def __init__(self, fmt: str) -> None:
        super().__init__(fmt)
        self.tz = ZoneInfo("Asia/Jakarta")

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        dt = datetime.fromtimestamp(record.created, tz=self.tz)
        if datefmt:
            return dt.strftime(datefmt)
        return dt.isoformat(timespec="seconds")


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root logger for the application."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        JakartaFormatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    return logging.getLogger("idx_intelligence")
