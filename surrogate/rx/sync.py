"""Frame sync and hop frequency synchronization."""

import logging
import threading
import time
from typing import Optional, Tuple, Callable
from dataclasses import dataclass

import numpy as np


logger = logging.getLogger(__name__)


@dataclass
class SyncState:
    synced: bool = False
    sync_time: float = 0.0
    frequency_offset: float = 0.0
    sample_offset: int = 0


class FrameSync:
    def __init__(
        self,
        syncword: str = "1110011010011100",
        correlation_threshold: float = 0.8,
        search_window: int = 1024,
    ):
        self.syncword = syncword
        self.correlation_threshold = correlation_threshold
        self.search_window = search_window

        self._sync_bits: Optional[np.ndarray] = None
        self._state = SyncState()
        self._lock = threading.Lock()
        self._callbacks: dict = {}
        self._build_sync_pattern()

    def _build_sync_pattern(self) -> None:
        sync_array = np.array([int(b) for b in self.syncword], dtype=np.float32)
        self._sync_bits = sync_array

    def on_sync(self, callback: Callable[[int], None]) -> None:
        self._callbacks["sync"] = callback

    def on_loss(self, callback: Callable[[], None]) -> None:
        self._callbacks["loss"] = callback

    def search(self, samples: np.ndarray) -> Tuple[bool, int]:
        """Search for syncword in samples.

        Returns:
            Tuple of (found, offset)
        """
        if self._sync_bits is None or len(samples) < len(self._sync_bits):
            return False, 0

        sync_len = len(self._sync_bits)
        samples_01 = np.where(np.real(samples) > 0, 1, 0)

        correlations = np.zeros(len(samples) - sync_len + 1)
        for i in range(len(correlations)):
            segment = samples_01[i:i + sync_len]
            corr = np.mean(segment == self._sync_bits)
            correlations[i] = corr

        best_idx = np.argmax(correlations)
        if correlations[best_idx] >= self.correlation_threshold:
            self._state.synced = True
            self._state.sync_time = time.time()
            self._state.sample_offset = best_idx
            if "sync" in self._callbacks:
                self._callbacks["sync"](best_idx)
            return True, best_idx
        else:
            self._state.synced = False
            if "loss" in self._callbacks:
                self._callbacks["loss"]()
            return False, 0

    def reset(self) -> None:
        with self._lock:
            self._state = SyncState()

    @property
    def state(self) -> SyncState:
        return self._state


class HopFrequencySync:
    def __init__(
        self,
        expected_frequencies: list = None,
        search_bandwidth: float = 10e6,
    ):
        self.expected_frequencies = expected_frequencies or [2.4e9, 2.42e9, 2.44e9]
        self.search_bandwidth = search_bandwidth

        self._state = SyncState()
        self._lock = threading.Lock()
        self._callbacks: dict = {}
        self._frequency_tolerance = 1e6

    def on_lock(self, callback: Callable[[float], None]) -> None:
        self._callbacks["lock"] = callback

    def on_loss(self, callback: Callable[[], None]) -> None:
        self._callbacks["loss"] = callback

    def sync_to_frequency(self, detected_freq: float) -> float:
        """Sync to detected frequency, return nearest expected freq."""
        with self._lock:
            nearest = min(
                self.expected_frequencies,
                key=lambda f: abs(f - detected_freq)
            )
            offset = detected_freq - nearest

            if abs(offset) <= self._frequency_tolerance:
                self._state.synced = True
                self._state.frequency_offset = offset
                self._state.sync_time = time.time()
                if "lock" in self._callbacks:
                    self._callbacks["lock"](nearest)
                return nearest
            else:
                self._state.synced = False
                if "loss" in self._callbacks:
                    self._callbacks["loss"]()
                return detected_freq

    def get_expected_frequency(self, index: int) -> float:
        if 0 <= index < len(self.expected_frequencies):
            return self.expected_frequencies[index]
        return self.expected_frequencies[0]

    def set_expected_frequencies(self, frequencies: list) -> None:
        self.expected_frequencies = frequencies

    @property
    def state(self) -> SyncState:
        return self._state


class CoarseFrequencySync:
    def __init__(
        self,
        sample_rate: float = 1e6,
        fft_size: int = 1024,
    ):
        self.sample_rate = sample_rate
        self.fft_size = fft_size

    def estimate_frequency_offset(
        self,
        samples: np.ndarray,
    ) -> float:
        """Estimate frequency offset using FFT.

        Args:
            samples: IQ samples

        Returns:
            Estimated frequency offset in Hz
        """
        if len(samples) < self.fft_size:
            return 0.0

        segment = samples[:self.fft_size]
        windowed = segment * np.hanning(self.fft_size)
        fft_result = np.fft.fftshift(np.fft.fft(windowed))
        magnitude = np.abs(fft_result)

        peak_bin = np.argmax(magnitude)
        freq_per_bin = self.sample_rate / self.fft_size
        peak_freq = (peak_bin - self.fft_size // 2) * freq_per_bin

        return peak_freq


class SymbolTimingSync:
    def __init__(
        self,
        samples_per_symbol: int = 1,
        tracking_window: int = 16,
    ):
        self.samples_per_symbol = samples_per_symbol
        self.tracking_window = tracking_window

        self._timing_offset = 0
        self._lock = threading.Lock()

    def find_best_timing(
        self,
        samples: np.ndarray,
    ) -> int:
        """Find optimal timing offset using early-late gate.

        Returns:
            Best sample offset
        """
        if len(samples) < self.samples_per_symbol * 2:
            return 0

        early_energy = []
        late_energy = []

        for offset in range(self.tracking_window):
            early = samples[offset::self.samples_per_symbol]
            late = samples[offset + self.samples_per_symbol // 2:: self.samples_per_symbol]

            if len(early) > 0 and len(late) > 0:
                early_energy.append(np.mean(np.abs(early) ** 2))
                late_energy.append(np.mean(np.abs(late) ** 2))

        if not early_energy:
            return 0

        errors = np.abs(np.array(early_energy) - np.array(late_energy))
        best_offset = np.argmin(errors)

        self._timing_offset = best_offset
        return best_offset

    def update_timing(self, offset: int) -> None:
        with self._lock:
            self._timing_offset = offset

    @property
    def timing_offset(self) -> int:
        return self._timing_offset


def create_frame_sync(
    syncword: str = "1110011010011100",
    **kwargs
) -> FrameSync:
    return FrameSync(syncword=syncword, **kwargs)


def create_hop_sync(
    expected_frequencies: list = None,
    **kwargs
) -> HopFrequencySync:
    return HopFrequencySync(expected_frequencies=expected_frequencies, **kwargs)