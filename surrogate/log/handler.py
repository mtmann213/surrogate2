"""Logging handler with configurable output."""

import os
import sys
import logging
import threading
from enum import Enum
from typing import Optional
from dataclasses import dataclass


class LogLevel(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class LogConfig:
    enable: bool = True
    file: str = "surrogate.log"
    level: LogLevel = LogLevel.DEBUG
    log_timing: bool = True
    log_transmissions: bool = True
    console: bool = True


class SurrogateFormatter(logging.Formatter):
    def __init__(self, fmt: Optional[str] = None):
        super().__init__(
            fmt=fmt or "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

    def format(self, record: logging.LogRecord) -> str:
        if hasattr(record, "timing_info"):
            record.msg = f"{record.msg} | timing: {record.timing_info}"
        if hasattr(record, "tx_info"):
            record.msg = f"{record.msg} | tx: {record.tx_info}"
        if hasattr(record, "rx_info"):
            record.msg = f"{record.msg} | rx: {record.rx_info}"
        return super().format(record)


class SurrogateLogger:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config: Optional[LogConfig] = None):
        if hasattr(self, "_initialized") and self._initialized:
            return
        self._initialized = True

        self.config = config or LogConfig()
        self._logger = logging.getLogger("surrogate")
        self._handler: Optional[logging.Handler] = None
        self._timing_log: list = []
        self._tx_log: list = []
        self._rx_log: list = []
        self._max_log_entries = 1000
        self._lock = threading.Lock()
        self._configure_logger()

    def _configure_logger(self) -> None:
        self._logger.setLevel(getattr(logging, self.config.level.value.upper()))
        if not self._logger.handlers:
            if self.config.console:
                console_handler = logging.StreamHandler(sys.stdout)
                console_handler.setFormatter(SurrogateFormatter())
                self._logger.addHandler(console_handler)
            if self.config.file:
                try:
                    self._handler = logging.FileHandler(self.config.file)
                    self._handler.setFormatter(SurrogateFormatter())
                    self._logger.addHandler(self._handler)
                except Exception as e:
                    pass

    def debug(self, msg: str, **kwargs) -> None:
        self._logger.debug(msg, extra=kwargs)

    def info(self, msg: str, **kwargs) -> None:
        self._logger.info(msg, extra=kwargs)

    def warning(self, msg: str, **kwargs) -> None:
        self._logger.warning(msg, extra=kwargs)

    def error(self, msg: str, **kwargs) -> None:
        self._logger.error(msg, extra=kwargs)

    def log_timing(
        self,
        operation: str,
        duration: float,
        frequency: Optional[float] = None,
    ) -> None:
        if not self.config.log_timing:
            return
        with self._lock:
            entry = {
                "operation": operation,
                "duration_sec": duration,
                "frequency_hz": frequency,
            }
            self._timing_log.append(entry)
            if len(self._timing_log) > self._max_log_entries:
                self._timing_log.pop(0)
        self._logger.debug(
            f"Timing: {operation} took {duration * 1000:.3f} ms",
            extra={"timing_info": entry}
        )

    def log_tx(
        self,
        frame_count: int,
        bytes_tx: int,
        frequency: float,
    ) -> None:
        if not self.config.log_transmissions:
            return
        with self._lock:
            entry = {
                "frames": frame_count,
                "bytes": bytes_tx,
                "frequency_hz": frequency,
            }
            self._tx_log.append(entry)
            if len(self._tx_log) > self._max_log_entries:
                self._tx_log.pop(0)
        self._logger.info(
            f"TX: {frame_count} frames, {bytes_tx} bytes @ {frequency / 1e6:.1f} MHz",
            extra={"tx_info": entry}
        )

    def log_rx(
        self,
        frame_count: int,
        bytes_rx: int,
        rssi: float,
    ) -> None:
        if not self.config.log_transmissions:
            return
        with self._lock:
            entry = {
                "frames": frame_count,
                "bytes": bytes_rx,
                "rssi_dbm": rssi,
            }
            self._rx_log.append(entry)
            if len(self._rx_log) > self._max_log_entries:
                self._rx_log.pop(0)
        self._logger.info(
            f"RX: {frame_count} frames, {bytes_rx} bytes, RSSI {rssi:.1f} dBm",
            extra={"rx_info": entry}
        )

    def get_timing_log(self, last_n: Optional[int] = None) -> list:
        with self._lock:
            if last_n is None:
                return self._timing_log.copy()
            return self._timing_log[-last_n:]

    def get_tx_log(self, last_n: Optional[int] = None) -> list:
        with self._lock:
            if last_n is None:
                return self._tx_log.copy()
            return self._tx_log[-last_n:]

    def get_rx_log(self, last_n: Optional[int] = None) -> list:
        with self._lock:
            if last_n is None:
                return self._rx_log.copy()
            return self._rx_log[-last_n:]

    def clear_logs(self) -> None:
        with self._lock:
            self._timing_log.clear()
            self._tx_log.clear()
            self._rx_log.clear()

    def set_level(self, level: str) -> None:
        self.config.level = LogLevel(level)
        self._logger.setLevel(getattr(logging, level.upper()))

    def set_file(self, filename: str) -> None:
        self.config.file = filename
        if self._handler:
            self._handler.close()
            self._logger.removeHandler(self._handler)
        try:
            self._handler = logging.FileHandler(filename)
            self._handler.setFormatter(SurrogateFormatter())
            self._logger.addHandler(self._handler)
        except Exception as e:
            self._logger.error(f"Failed to set log file: {e}")

    def get_logger(self) -> logging.Logger:
        return self._logger


def create_logger(
    enable: bool = True,
    file: str = "surrogate.log",
    level: str = "debug",
    **kwargs
) -> SurrogateLogger:
    config = LogConfig(
        enable=enable,
        file=file,
        level=LogLevel(level),
        **kwargs
    )
    return SurrogateLogger(config=config)