"""Demodulation for RX path."""

import logging
from enum import Enum
from dataclasses import dataclass
from typing import Tuple

import numpy as np


logger = logging.getLogger(__name__)


class DemodType(str, Enum):
    BPSK = "bpsk"
    QPSK = "qpsk"
    CCSK = "ccsk"
    OOK = "ook"


class IQDemodulator:
    def __init__(
        self,
        modulation_type: str = "bpsk",
    ):
        self.modulation_type = DemodType(modulation_type)

    def demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        if self.modulation_type == DemodType.BPSK:
            return self._bpsk_demodulate(iq_samples)
        elif self.modulation_type == DemodType.QPSK:
            return self._qpsk_demodulate(iq_samples)
        elif self.modulation_type == DemodType.CCSK:
            return self._ccsk_demodulate(iq_samples)
        elif self.modulation_type == DemodType.OOK:
            return self._ook_demodulate(iq_samples)
        else:
            logger.warning(f"Unknown modulation {self.modulation_type}, using BPSK")
            return self._bpsk_demodulate(iq_samples)

    def _bpsk_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples), dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            phase = np.angle(sample)
            bits[i] = 1 if phase >= 0 else 0
        return bits

    def _qpsk_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples) * 2, dtype=np.float32)
        qpsk_phase_map = {
            (1.0, -1.0): (0, 0),
            (1.0, 1.0): (0, 1),
            (-1.0, 1.0): (1, 1),
            (-1.0, -1.0): (1, 0),
        }
        const_points = {
            (-1.0, -1.0): (np.pi * 5 / 4),
            (-1.0, 1.0): (np.pi * 7 / 4),
            (1.0, 1.0): (np.pi * 1 / 4),
            (1.0, -1.0): (np.pi * 3 / 4),
        }
        for i, sample in enumerate(iq_samples):
            i_val = np.real(sample)
            q_val = np.imag(sample)
            closest = min(const_points.keys(), key=lambda p: abs(p[0] - i_val) + abs(p[1] - q_val))
            bits[2 * i], bits[2 * i + 1] = qpsk_phase_map[closest]
        return bits

    def _ccsk_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples) * 4, dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            phase = np.angle(sample)
            phase_normalized = (phase + 2 * np.pi) % (2 * np.pi)
            code_word = int(round(phase_normalized * 8 / (2 * np.pi))) % 16
            bits_4 = format(code_word, "04b")
            for j, b in enumerate(bits_4):
                bits[4 * i + j] = float(b)
        return bits

    def _ook_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples), dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            amplitude = np.abs(sample)
            bits[i] = 1 if amplitude > 0.5 else 0
        return bits

    def coherent_demodulate(
        self,
        iq_samples: np.ndarray,
        carrier_phase: float = 0.0,
    ) -> np.ndarray:
        """Coherent demodulation with known carrier phase."""
        ref = np.exp(-1j * carrier_phase)
        rotated = iq_samples * ref
        return self.demodulate(rotated)

    def noncoherent_demodulate(
        self,
        iq_samples: np.ndarray,
        symbol_rate: float = 1e6,
    ) -> np.ndarray:
        """Non-coherent demodulation (envelope detection for OOK)."""
        if self.modulation_type != DemodType.OOK:
            return self.demodulate(iq_samples)
        envelope = np.abs(iq_samples)
        threshold = np.mean(envelope)
        bits = (envelope > threshold).astype(np.float32)
        return bits


class CostasLoop:
    def __init__(
        self,
        modulation_type: str = "bpsk",
        loop_bw: float = 0.01,
    ):
        self.modulation_type = DemodType(modulation_type)
        self.loop_bw = loop_bw
        self._phase = 0.0
        self._freq = 0.0

    def step(self, sample: complex) -> Tuple[float, float]:
        i = np.real(sample)
        q = np.imag(sample)
        if self.modulation_type == DemodType.BPSK:
            error = i * np.cos(self._phase) + q * np.sin(self._phase)
        elif self.modulation_type == DemodType.QPSK:
            error = (i * np.cos(self._phase) + q * np.sin(self._phase)) * np.sign(i * q)
        else:
            error = 0.0

        self._freq += self.loop_bw * error
        self._phase += self._freq
        return self._phase, self._freq


def create_demodulator(
    modulation_type: str = "bpsk",
) -> IQDemodulator:
    return IQDemodulator(modulation_type=modulation_type)