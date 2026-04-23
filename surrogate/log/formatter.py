"""Custom logging formatters."""

import logging
import json
from datetime import datetime


class SurrogateFormatter(logging.Formatter):
    def __init__(self, fmt: str = None, datefmt: str = "%Y-%m-%d %H:%M:%S"):
        super().__init__(
            fmt=fmt or "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt=datefmt
        )

    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)

        if hasattr(record, "custom_fields"):
            for key, value in record.custom_fields.items():
                msg = f"{msg} | {key}: {value}"

        if hasattr(record, "timing"):
            msg = f"{msg} | timing: {record.timing}"

        if hasattr(record, "metadata"):
            msg = f"{msg} | {json.dumps(record.metadata)}"

        return msg


class JSONFormatter(logging.Formatter):
    def __init__(self):
        super().__init__()
        self.default_tz = "Z"

    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.utcnow().isoformat() + self.default_tz,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        if hasattr(record, "custom_fields"):
            log_obj.update(record.custom_fields)

        return json.dumps(log_obj)


class CompactFormatter(logging.Formatter):
    def __init__(self):
        super().__init__(fmt="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")


class TimingFormatter(logging.Formatter):
    def __init__(self):
        super().__init__(fmt="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S.%f")

    def format(self, record: logging.LogRecord) -> str:
        timing_info = getattr(record, "timing_info", "")
        if timing_info:
            record.message = f"{record.getMessage()} | {timing_info}"
        return super().format(record)


class TransmissionFormatter(logging.Formatter):
    def __init__(self):
        super().__init__(fmt="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S.%f")

    def format(self, record: logging.LogRecord) -> str:
        msg = record.getMessage()

        if hasattr(record, "tx_data"):
            tx = record.tx_data
            msg = f"{msg} | TX | frames:{tx.get('frames', 0)} bytes:{tx.get('bytes', 0)} freq:{tx.get('freq', 0) / 1e6:.1f}MHz"
        if hasattr(record, "rx_data"):
            rx = record.rx_data
            msg = f"{msg} | RX | frames:{rx.get('frames', 0)} bytes:{rx.get('bytes', 0)} rssi:{rx.get('rssi', 0):.1f}dBm"

        return f"{datetime.now().strftime('%H:%M:%S.%f')[:-3]} [{record.levelname}] {msg}"