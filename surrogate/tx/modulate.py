"""Modulation: BPSK, QPSK, CCSK, OOK."""

import logging
import math
from typing import Optional, Tuple
from enum import Enum
from dataclasses import dataclass

import numpy as np


logger = logging.getLogger(__name__)


class ModulationType(str, Enum):
    BPSK = "bpsk"
    QPSK = "qpsk"
    CCSK = "ccsk"
    OOK = "ook"


@dataclass
class ModulationSymbols:
    symbols: np.ndarray
    symbol_rate: float
    modulation_type: ModulationType


class Modulator:
    def __init__(
        self,
        modulation_type: str = "bpsk",
        symbol_rate: float = 1e6,
    ):
        self.modulation_type = ModulationType(modulation_type)
        self.symbol_rate = symbol_rate

    def modulate(self, data_bits: np.ndarray) -> np.ndarray:
        if self.modulation_type == ModulationType.BPSK:
            return self._bpsk_modulate(data_bits)
        elif self.modulation_type == ModulationType.QPSK:
            return self._qpsk_modulate(data_bits)
        elif self.modulation_type == ModulationType.CCSK:
            return self._ccsk_modulate(data_bits)
        elif self.modulation_type == ModulationType.OOK:
            return self._ook_modulate(data_bits)
        else:
            logger.warning(f"Unknown modulation {self.modulation_type}, using BPSK")
            return self._bpsk_modulate(data_bits)

    def _bpsk_modulate(self, data_bits: np.ndarray) -> np.ndarray:
        symbols = np.zeros(len(data_bits), dtype=np.complex64)
        for i, bit in enumerate(data_bits):
            phase = 0 if bit > 0.5 else np.pi
            symbols[i] = np.exp(1j * phase)
        return symbols

    def _qpsk_modulate(self, data_bits: np.ndarray) -> np.ndarray:
        if len(data_bits) % 2 != 0:
            data_bits = np.append(data_bits, 0)

        num_symbols = len(data_bits) // 2
        symbols = np.zeros(num_symbols, dtype=np.complex64)
        qpsk_constellation = {
            (0, 0): np.exp(1j * np.pi * 5 / 4),
            (0, 1): np.exp(1j * np.pi * 7 / 4),
            (1, 1): np.exp(1j * np.pi * 1 / 4),
            (1, 0): np.exp(1j * np.pi * 3 / 4),
        }
        for i in range(num_symbols):
            bits = (data_bits[2 * i], data_bits[2 * i + 1])
            symbols[i] = qpsk_constellation.get(bits, 1 + 0j)
        return symbols

    def _ccsk_modulate(self, data_bits: np.ndarray) -> np.ndarray:
        if len(data_bits) % 4 != 0:
            padding = 4 - (len(data_bits) % 4)
            data_bits = np.append(data_bits, np.zeros(padding))

        num_symbols = len(data_bits) // 4
        symbols = np.zeros(num_symbols, dtype=np.complex64)
        for i in range(num_symbols):
            bits = data_bits[4 * i:4 * i + 4]
            code_word = int("".join([str(int(b)) for b in bits]), 2)
            phase = (code_word * np.pi / 8) + (np.pi / 8)
            symbols[i] = np.exp(1j * phase)
        return symbols

    def _ook_modulate(self, data_bits: np.ndarray) -> np.ndarray:
        symbols = np.zeros(len(data_bits), dtype=np.complex64)
        for i, bit in enumerate(data_bits):
            amplitude = 1.0 if bit > 0.5 else 0.0
            symbols[i] = amplitude + 0j
        return symbols

    def modulate_to_iq(
        self,
        data_bits: np.ndarray,
        samples_per_symbol: int = 1,
    ) -> np.ndarray:
        symbols = self.modulate(data_bits)
        iq_samples = np.zeros(len(symbols) * samples_per_symbol, dtype=np.complex64)
        for i, symbol in enumerate(symbols):
            iq_samples[i * samples_per_symbol:(i + 1) * samples_per_symbol] = symbol
        return iq_samples


class Demodulator:
    def __init__(
        self,
        modulation_type: str = "bpsk",
        symbol_rate: float = 1e6,
    ):
        self.modulation_type = ModulationType(modulation_type)
        self.symbol_rate = symbol_rate

    def demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        if self.modulation_type == ModulationType.BPSK:
            return self._bpsk_demodulate(iq_samples)
        elif self.modulation_type == ModulationType.QPSK:
            return self._qpsk_demodulate(iq_samples)
        elif self.modulation_type == ModulationType.CCSK:
            return self._ccsk_demodulate(iq_samples)
        elif self.modulation_type == ModulationType.OOK:
            return self._ook_demodulate(iq_samples)
        else:
            logger.warning(f"Unknown modulation {self.modulation_type}, using BPSK")
            return self._bpsk_demodulate(iq_samples)

    def _bpsk_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples), dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            phase = np.angle(sample)
            bits[i] = 1 if phase > 0 else 0
        return bits

    def _qpsk_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples) * 2, dtype=np.float32)
        qpsk_phase_map = {
            (np.pi * 5 / 4): (0, 0),
            (np.pi * 7 / 4): (0, 1),
            (np.pi * 1 / 4): (1, 1),
            (np.pi * 3 / 4): (1, 0),
        }
        for i, sample in enumerate(iq_samples):
            phase = np.angle(sample)
            closest = min(qpsk_phase_map.keys(), key=lambda p: abs(p - phase))
            bits[2 * i], bits[2 * i + 1] = qpsk_phase_map[closest]
        return bits

    def _ccsk_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples) * 4, dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            phase = np.angle(sample)
            phase_normalized = (phase + np.pi) % (2 * np.pi)
            code_word = int(round(phase_normalized * 8 / (2 * np.pi))) % 16
            bits_4 = format(code_word, "04b")
            for j, b in enumerate(bits_4):
                bits[4 * i + j] = float(b)
        return bits

    def _ook_demodulate(self, iq_samples: np.ndarray) -> np.ndarray:
        bits = np.zeros(len(iq_samples), dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            amplitude = abs(sample)
            bits[i] = 1 if amplitude > 0.5 else 0
        return bits


def create_modulator(
    modulation_type: str = "bpsk",
    symbol_rate: float = 1e6,
) -> Modulator:
    return Modulator(modulation_type=modulation_type, symbol_rate=symbol_rate)


def create_demodulator(
    modulation_type: str = "bpsk",
    symbol_rate: float = 1e6,
) -> Demodulator:
    return Demodulator(modulation_type=modulation_type, symbol_rate=symbol_rate)