"""Time synchronization and PPS handling."""

import time
import logging
import threading
from enum import Enum
from typing import Optional, Callable, Tuple
from dataclasses import dataclass

try:
    import uhd
except ImportError:
    uhd = None


logger = logging.getLogger(__name__)


class TimeState(Enum):
    IDLE = "idle"
    TX = "tx"
    RX = "rx"
    TRANSITION = "transition"


@dataclass
class TimingState:
    pps_count: int = 0
    burst_count: int = 0
    current_state: TimeState = TimeState.IDLE
    next_tx_time: float = 0.0
    next_rx_time: float = 0.0
    last_pps_time: float = 0.0


class TimeSync:
    def __init__(
        self,
        pps_source: str = "external",
        sync_to_pps: bool = True,
        burst_config: Optional[dict] = None,
    ):
        self.pps_source = pps_source
        self.sync_to_pps = sync_to_pps
        self.burst_config = burst_config or {}
        self._enabled = False
        self._state = TimingState()
        self._lock = threading.Lock()
        self._callbacks: dict = {}
        self._running = False

    def enable(self) -> None:
        self._enabled = True
        self._running = True

    def disable(self) -> None:
        self._enabled = False
        self._running = False

    def set_pps_source(self, source: str) -> None:
        self.pps_source = source

    def on_pps(self, callback: Callable[[], None]) -> None:
        self._callbacks["pps"] = callback

    def on_burst_start(self, callback: Callable[[str], None]) -> None:
        self._callbacks["burst_start"] = callback

    def on_burst_end(self, callback: Callable[[str], None]) -> None:
        self._callbacks["burst_end"] = callback

    def sync_to_pps_enable(self, enable: bool = True) -> None:
        self.sync_to_pps = enable

    def compute_burst_timing(
        self,
        pps_time: float,
        first_duration: float = 0.05,
        update_period: float = 0.1,
        jitter: float = 1e-6,
        transition_time: float = 0.0,
    ) -> Tuple[float, float]:
        import random

        with self._lock:
            burst_idx = self._state.burst_count

        tx_start = pps_time + transition_time + burst_idx * update_period
        tx_end = tx_start + first_duration

        if jitter > 0:
            jitter_offset = random.uniform(-jitter, jitter)
            tx_start += jitter_offset
            tx_end += jitter_offset

        return tx_start, tx_end

    def get_current_state(self) -> TimingState:
        return self._state

    def update_burst_count(self) -> None:
        with self._lock:
            self._state.burst_count += 1

    def update_pps_count(self) -> None:
        with self._lock:
            self._state.pps_count += 1
            self._state.last_pps_time = time.time()


class GPSTimeSync(TimeSync):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._gps_lock = threading.Lock()
        self._gps_locked = False

    def lock_gps(self, timeout: float = 30.0) -> bool:
        start = time.time()
        while not self._gps_locked and time.time() - start < timeout:
            time.sleep(0.1)
            if uhd and hasattr(self, "_device"):
                try:
                    if self._device.get_locked():
                        with self._gps_lock:
                            self._gps_locked = True
                        logger.info("GPSDO locked")
                        return True
                except:
                    pass
        logger.warning("GPSDO lock timeout")
        return False

    def get_gps_time(self) -> Optional[float]:
        if not self._gps_locked:
            return None
        try:
            if uhd:
                return self._device.get_gps_time()
        except:
            pass
        return None


def compute_transition_time(
    current_time: float,
    transition_time: float,
    jitter: float = 0.0,
) -> float:
    import random

    result = current_time + transition_time
    if jitter > 0:
        result += random.uniform(-jitter, jitter)
    return result