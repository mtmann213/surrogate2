"""Frequency hopping controller."""

import time
import logging
import random
import threading
from enum import Enum
from typing import Optional, List, Callable
from dataclasses import dataclass


logger = logging.getLogger(__name__)


class HopType(str, Enum):
    FIXED = "fixed"
    FAST_HOP = "fast_hop"
    SLOW_HOP = "slow_hop"
    SEQUENTIAL = "sequential"
    PSEUDO_RANDOM = "pseudo_random"
    CUSTOM = "custom"


@dataclass
class HopState:
    current_frequency: float = 0.0
    hop_index: int = 0
    total_hops: int = 0
    last_hop_time: float = 0.0


class HopController:
    def __init__(
        self,
        hop_type: str = "fast_hop",
        frequencies: Optional[List[float]] = None,
        seed: int = 12345,
        dwell_time: float = 0.001,
        transition_time: float = 1e-6,
        pattern: str = "custom",
    ):
        self.hop_type = HopType(hop_type)
        self.frequencies = frequencies or [2.4e9, 2.42e9, 2.44e9, 2.46e9, 2.48e9]
        self.seed = seed
        self.dwell_time = dwell_time
        self.transition_time = transition_time
        self.pattern = pattern

        self._state = HopState()
        self._running = False
        self._lock = threading.Lock()
        self._callbacks: List[Callable[[float], None]] = []
        self._generate_sequence()

    def _generate_sequence(self) -> None:
        if self.hop_type == HopType.SEQUENTIAL:
            self._sequence = list(range(len(self.frequencies)))
        elif self.hop_type == HopType.PSEUDO_RANDOM:
            random.seed(self.seed)
            seq = list(range(len(self.frequencies)))
            for i in range(len(seq) - 1, 0, -1):
                j = random.randint(0, i)
                seq[i], seq[j] = seq[j], seq[i]
            self._sequence = seq
        elif self.hop_type == HopType.FAST_HOP or self.hop_type == HopType.CUSTOM:
            self._sequence = list(range(len(self.frequencies)))
        else:
            self._sequence = [0]

    def start(self) -> None:
        self._running = True
        logger.info(f"Started hopping controller: {self.hop_type.value} with {len(self.frequencies)} frequencies")

    def stop(self) -> None:
        self._running = False
        logger.info("Stopped hopping controller")

    def on_hop(self, callback: Callable[[float], None]) -> None:
        self._callbacks.append(callback)

    def next_frequency(self) -> float:
        with self._lock:
            if not self._running or len(self.frequencies) == 0:
                freq = self.frequencies[0] if self.frequencies else 2.4e9
                self._state.current_frequency = freq
                return freq

            if self.hop_type == HopType.FIXED:
                self._state.current_frequency = self.frequencies[0]
                return self._state.current_frequency

            idx = self._state.hop_index % len(self._sequence)
            freq_idx = self._sequence[idx]
            freq = self.frequencies[freq_idx]
            self._state.current_frequency = freq
            self._state.hop_index += 1
            self._state.total_hops += 1
            self._state.last_hop_time = time.time()

            for cb in self._callbacks:
                cb(freq)

            return freq

    def set_frequency_index(self, index: int) -> None:
        with self._lock:
            if 0 <= index < len(self.frequencies):
                self._state.hop_index = index

    def reset(self) -> None:
        with self._lock:
            self._state = HopState()
            self._sequence = []

    def update_frequencies(self, frequencies: List[float]) -> None:
        with self._lock:
            self.frequencies = frequencies
            self._generate_sequence()

    def update_pattern(self, pattern: str) -> None:
        self.pattern = pattern
        self._generate_sequence()

    def get_current_frequency(self) -> float:
        return self._state.current_frequency

    @property
    def state(self) -> HopState:
        return self._state

    @property
    def running(self) -> bool:
        return self._running


class TimedHopController(HopController):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._timer_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def start_timed(self) -> None:
        self._stop_event.clear()
        self._timer_thread = threading.Thread(target=self._hop_loop, daemon=True)
        self._timer_thread.start()
        self._running = True
        logger.info("Started timed hop controller")

    def stop_timed(self) -> None:
        self._stop_event.set()
        if self._timer_thread:
            self._timer_thread.join(timeout=1.0)
        self._running = False
        logger.info("Stopped timed hop controller")

    def _hop_loop(self) -> None:
        while not self._stop_event.is_set():
            self.next_frequency()
            time.sleep(self.dwell_time)


def create_hop_controller(
    hop_type: str = "fast_hop",
    frequencies: Optional[List[float]] = None,
    **kwargs
) -> HopController:
    return HopController(hop_type=hop_type, frequencies=frequencies, **kwargs)