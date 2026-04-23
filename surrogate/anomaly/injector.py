"""Anomaly injection types and engine."""

import random
import logging
from enum import Enum
from typing import Optional, Any
from dataclasses import dataclass, field


logger = logging.getLogger(__name__)


class AnomalyType(str, Enum):
    BIT_FLIP = "bit_flip"
    FRAME_DROP = "frame_drop"
    FRAME_DUPLICATE = "frame_duplicate"
    FRAME_REORDER = "frame_reorder"
    FREQ_OFFSET = "freq_offset"
    TIMING_JITTER = "timing_jitter"


@dataclass
class AnomalyEvent:
    anomaly_type: str
    timestamp: float
    description: str
    data_before: Any = None
    data_after: Any = None
    metadata: dict = field(default_factory=dict)


@dataclass
class AnomalyConfig:
    enable: bool = False
    bit_flip_probability: float = 0.001
    frame_drop_probability: float = 0.01
    frame_duplicate_probability: float = 0.01
    frame_reorder_probability: float = 0.0
    freq_offset_hz: float = 1000
    timing_jitter_sec: float = 0.0


class AnomalyInjector:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        enable: bool = False,
        config: Optional[AnomalyConfig] = None,
    ):
        if hasattr(self, "_initialized") and self._initialized:
            return
        self._initialized = True

        self.enable = enable
        self.config = config or AnomalyConfig()
        self._events: list = []
        self._max_events = 1000
        self._frame_buffer: list = []
        self._frame_duplication_enabled = False
        self._last_frame: Optional[bytes] = None

    def inject_bit_flip(self, data: bytes) -> bytes:
        if not self.enable or not self.config.enable:
            return data

        if random.random() > self.config.bit_flip_probability:
            return data

        byte_array = bytearray(data)
        flip_pos = random.randint(0, len(byte_array) - 1)
        flip_bit = random.randint(0, 7)
        byte_array[flip_pos] ^= (1 << flip_bit)

        self._log_anomaly(
            AnomalyType.BIT_FLIP,
            f"Bit flip at position {flip_pos}, bit {flip_bit}"
        )
        return bytes(byte_array)

    def inject_frame_drop(self, should_drop: bool = None) -> bool:
        if not self.enable or not self.config.enable:
            return False

        if should_drop is None:
            should_drop = random.random() < self.config.frame_drop_probability

        if should_drop:
            self._log_anomaly(
                AnomalyType.FRAME_DROP,
                "Frame dropped"
            )
        return should_drop

    def should_duplicate_frame(self) -> bool:
        if not self.enable or not self.config.enable:
            return False
        return random.random() < self.config.frame_duplicate_probability

    def should_reorder_frame(self) -> bool:
        if not self.enable or not self.config.enable:
            return False
        return random.random() < self.config.frame_reorder_probability

    def apply_freq_offset(self, frequency: float) -> float:
        if not self.enable or not self.config.enable:
            return frequency
        return frequency + self.config.freq_offset_hz

    def apply_timing_jitter(self, timestamp: float) -> float:
        if not self.enable or not self.config.enable:
            return timestamp
        jitter = random.uniform(
            -self.config.timing_jitter_sec,
            self.config.timing_jitter_sec
        )
        return timestamp + jitter

    def _log_anomaly(
        self,
        anomaly_type: AnomalyType,
        description: str,
        data_before: Any = None,
        data_after: Any = None,
        metadata: Optional[dict] = None,
    ) -> None:
        import time
        event = AnomalyEvent(
            anomaly_type=anomaly_type.value,
            timestamp=time.time(),
            description=description,
            data_before=data_before,
            data_after=data_after,
            metadata=metadata or {},
        )
        self._events.append(event)
        if len(self._events) > self._max_events:
            self._events.pop(0)
        logger.info(f"Anomaly: {anomaly_type.value} - {description}")

    def get_events(self, last_n: Optional[int] = None) -> list:
        if last_n is None:
            return self._events.copy()
        return self._events[-last_n:]

    def clear_events(self) -> None:
        self._events.clear()

    def set_enable(self, enable: bool) -> None:
        self.enable = enable
        if enable:
            logger.info("Anomaly injection enabled")
        else:
            logger.info("Anomaly injection disabled")

    def set_config(self, config: AnomalyConfig) -> None:
        self.config = config

    def update_config(self, **kwargs) -> None:
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)


class AnomalyController:
    def __init__(self, injector: Optional[AnomalyInjector] = None):
        self._injector = injector or AnomalyInjector()
        self._enabled = False

    def enable(self) -> None:
        self._enabled = True
        self._injector.set_enable(True)

    def disable(self) -> None:
        self._enabled = False
        self._injector.set_enable(False)

    def inject(self, data: bytes) -> bytes:
        return self._injector.inject_bit_flip(data)

    def check_drop(self) -> bool:
        return self._injector.inject_frame_drop()

    def check_duplicate(self) -> bool:
        return self._injector.should_duplicate_frame()

    def offset_frequency(self, freq: float) -> float:
        return self._injector.apply_freq_offset(freq)

    def jitter_timestamp(self, ts: float) -> float:
        return self._injector.apply_timing_jitter(ts)

    @property
    def injector(self) -> AnomalyInjector:
        return self._injector

    @property
    def enabled(self) -> bool:
        return self._enabled


def create_injector(
    enable: bool = False,
    config: Optional[AnomalyConfig] = None,
    **config_kwargs
) -> AnomalyInjector:
    if config is None:
        config = AnomalyConfig(**config_kwargs)
    return AnomalyInjector(enable=enable, config=config)