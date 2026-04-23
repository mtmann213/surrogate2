"""Duplex mode controller for bidirectional links."""

import time
import logging
import threading
from enum import Enum
from typing import Optional, Callable, Any
from dataclasses import dataclass

from .time_sync import TimeSync, TimingState, TimeState


logger = logging.getLogger(__name__)


class DuplexMode(str, Enum):
    HALF_DUPLEX = "half_duplex"
    FULL_DUPLEX = "full_duplex"
    DUAL_STATION = "dual_station"


@dataclass
class DuplexState:
    mode: DuplexMode = DuplexMode.HALF_DUPLEX
    active: str = "idle"
    tx_active: bool = False
    rx_active: bool = False
    last_switch_time: float = 0.0
    switch_count: int = 0


class DuplexController:
    def __init__(
        self,
        mode: str = "full_duplex",
        switch_time: float = 0.001,
        tx_antenna: str = "TX/RX",
        rx_antenna: str = "RX2",
        time_sync: Optional[TimeSync] = None,
    ):
        self.mode = DuplexMode(mode)
        self.switch_time = switch_time
        self.tx_antenna = tx_antenna
        self.rx_antenna = rx_antenna
        self._time_sync = time_sync

        self._state = DuplexState(mode=self.mode)
        self._lock = threading.Lock()
        self._running = False
        self._callbacks: dict = {}

    def start(self) -> None:
        self._running = True
        logger.info(f"Started duplex controller in {self.mode.value} mode")

    def stop(self) -> None:
        self._running = False
        logger.info("Stopped duplex controller")

    def on_tx_start(self, callback: Callable[[], None]) -> None:
        self._callbacks["tx_start"] = callback

    def on_rx_start(self, callback: Callable[[], None]) -> None:
        self._callbacks["rx_start"] = callback

    def on_switch(self, callback: Callable[[str, str], None]) -> None:
        self._callbacks["switch"] = callback

    def switch_to_tx(self, delay: float = 0.0) -> bool:
        with self._lock:
            if self.mode == DuplexMode.FULL_DUPLEX:
                logger.debug("Already in full duplex, TX always active")
                return True

            self._state.tx_active = True
            self._state.rx_active = False
            self._state.active = "tx"
            self._state.last_switch_time = time.time()
            self._state.switch_count += 1

            if delay > 0:
                time.sleep(delay)

            if "tx_start" in self._callbacks:
                self._callbacks["tx_start"]()
            if "switch" in self._callbacks:
                self._callbacks["switch"]("rx", "tx")

            logger.debug("Switched to TX")
            return True

    def switch_to_rx(self, delay: float = 0.0) -> bool:
        with self._lock:
            if self.mode == DuplexMode.FULL_DUPLEX:
                logger.debug("Already in full duplex, RX always active")
                return True

            self._state.tx_active = False
            self._state.rx_active = True
            self._state.active = "rx"
            self._state.last_switch_time = time.time()
            self._state.switch_count += 1

            if delay > 0:
                time.sleep(delay)

            if "rx_start" in self._callbacks:
                self._callbacks["rx_start"]()
            if "switch" in self._callbacks:
                self._callbacks["switch"]("tx", "rx")

            logger.debug("Switched to RX")
            return True

    def start_tx_burst(self, duration: float) -> bool:
        if not self.switch_to_tx():
            return False
        time.sleep(duration)
        return self.switch_to_rx()

    def start_rx_burst(self, duration: float) -> bool:
        if not self.switch_to_rx():
            return False
        time.sleep(duration)
        return self.switch_to_tx()

    @property
    def state(self) -> DuplexState:
        return self._state

    @property
    def is_tx_active(self) -> bool:
        return self._state.tx_active or (self.mode == DuplexMode.FULL_DUPLEX)

    @property
    def is_rx_active(self) -> bool:
        return self._state.rx_active or (self.mode == DuplexMode.FULL_DUPLEX)

    def set_mode(self, mode: str) -> None:
        self.mode = DuplexMode(mode)
        self._state.mode = self.mode

    def set_switch_time(self, time: float) -> None:
        self.switch_time = time


class DualStationController(DuplexController):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._station_id: Optional[str] = None
        self._peer_addresses: list = []

    def set_station_id(self, station_id: str) -> None:
        self._station_id = station_id

    def add_peer(self, address: str) -> None:
        if address not in self._peer_addresses:
            self._peer_addresses.append(address)

    def get_peers(self) -> list:
        return self._peer_addresses.copy()


def create_duplex_controller(
    mode: str = "full_duplex",
    **kwargs
) -> DuplexController:
    return DuplexController(mode=mode, **kwargs)