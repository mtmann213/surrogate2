"""Signal detection and energy detection."""

import logging
import threading
from typing import Optional, Tuple, Callable
from dataclasses import dataclass

import numpy as np


logger = logging.getLogger(__name__)


@dataclass
class DetectState:
    detected: bool = False
    detection_time: float = 0.0
    peak_power: float = 0.0
    avg_power: float = 0.0


class SignalDetector:
    def __init__(
        self,
        threshold: float = 0.01,
        window_size: int = 100,
        min_duration: float = 1e-6,
    ):
        self.threshold = threshold
        self.window_size = window_size
        self.min_duration = min_duration

        self._state = DetectState()
        self._lock = threading.Lock()
        self._window: list = []
        self._callbacks: List[Callable[[], None]] = []

    def on_detection(self, callback: Callable[[], None]) -> None:
        self._callbacks.append(callback)

    def detect(self, samples: np.ndarray) -> bool:
        if len(samples) == 0:
            return False

        power = np.mean(np.abs(samples) ** 2)

        with self._lock:
            self._window.append(power)
            if len(self._window) > self.window_size:
                self._window.pop(0)

            avg_power = np.mean(self._window)
            peak_power = np.max(self._window)

            self._state.avg_power = avg_power
            self._state.peak_power = peak_power

            if peak_power > self.threshold:
                if not self._state.detected:
                    self._state.detected = True
                    for cb in self._callbacks:
                        cb()
                return True
            else:
                self._state.detected = False
                return False

    def detect_energy(
        self,
        samples: np.ndarray,
        num_bins: int = 32,
    ) -> Tuple[float, np.ndarray]:
        """Energy detection with frequency bin analysis.

        Args:
            samples: IQ samples
            num_bins: Number of FFT bins

        Returns:
            Tuple of (peak_frequency, spectrum)
        """
        if len(samples) < num_bins:
            return 0.0, np.array([])

        spectrum = np.fft.fft(samples[:num_bins])
        power = np.abs(spectrum) ** 2
        peak_bin = np.argmax(power)
        freq_resolution = 1.0 / num_bins
        peak_freq = peak_bin * freq_resolution

        return peak_freq, spectrum

    def set_threshold(self, threshold: float) -> None:
        with self._lock:
            self.threshold = threshold

    @property
    def state(self) -> DetectState:
        return self._state


class MovingWindowDetector(SignalDetector):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._detection_history: list = []

    def detect_with_history(self, samples: np.ndarray) -> bool:
        detected = self.detect(samples)
        with self._lock:
            self._detection_history.append(detected)
            if len(self._detection_history) > 100:
                self._detection_history.pop(0)
        return detected

    def get_detection_rate(self) -> float:
        with self._lock:
            if not self._detection_history:
                return 0.0
            return sum(self._detection_history) / len(self._detection_history)


def create_detector(
    threshold: float = 0.01,
    window_size: int = 100,
    **kwargs
) -> SignalDetector:
    return SignalDetector(threshold=threshold, window_size=window_size, **kwargs)