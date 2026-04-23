"""DSSS despreading for RX path."""

import logging
from typing import Optional

import numpy as np


logger = logging.getLogger(__name__)


class DSSSDespreader:
    def __init__(
        self,
        code: Optional[np.ndarray] = None,
        code_type: str = "gold",
        code_length: int = 1023,
        code_seed: int = 12345,
    ):
        self.code_type = code_type
        self.code_length = code_length
        self.code_seed = code_seed

        if code is not None:
            self._code = code
        else:
            self._code = self._generate_code()

    def _generate_code(self) -> np.ndarray:
        from ..tx.spread import generate_gold_code, generate_walsh_code, generate_pn_sequence
        if self.code_type == "gold":
            return generate_gold_code(self.code_seed, self.code_length)
        elif self.code_type == "walsh":
            return generate_walsh_code(self.code_seed % 64, self.code_length)
        elif self.code_type == "pn":
            return generate_pn_sequence(self.code_seed, self.code_length)
        else:
            return generate_gold_code(self.code_seed, self.code_length)

    @property
    def code(self) -> np.ndarray:
        return self._code

    def despread(
        self,
        chips: np.ndarray,
        samples_per_chip: int = 1,
    ) -> np.ndarray:
        """Despread chips to recover data bits.

        Args:
            chips: Spread chip sequence
            samples_per_chip: Number of samples per chip

        Returns:
            Recovered data bits
        """
        if self._code is None:
            logger.error("Spreading code not available")
            return np.array([], dtype=np.float32)

        code = self._code
        code_integral = np.zeros(len(code), dtype=np.float32)
        for i, c in enumerate(code):
            if c > 0.5:
                code_integral[i] = 1
            else:
                code_integral[i] = -1

        chip_len = len(code) * samples_per_chip
        num_bits = len(chips) // chip_len
        data_bits = np.zeros(num_bits, dtype=np.float32)

        for i in range(num_bits):
            start = i * chip_len
            end = start + chip_len
            chip_segment = chips[start:end]

            despread_vals = []
            for j in range(len(code)):
                chip_start = j * samples_per_chip
                chip_end = chip_start + samples_per_chip
                chunk = chip_segment[chip_start:chip_end]
                energy = np.sum(chunk * code_integral[j])
                despread_vals.append(energy)

            correlation = sum(d * c for d, c in zip(despread_vals, code_integral))
            data_bits[i] = 1 if correlation > 0 else 0

        return data_bits

    def despread_simple(
        self,
        chips: np.ndarray,
        samples_per_chip: int = 1,
    ) -> np.ndarray:
        """Simplified despreading (direct correlation).

        Args:
            chips: Spread chip sequence
            samples_per_chip: Number of samples per chip

        Returns:
            Recovered data bits
        """
        if self._code is None:
            return np.array([], dtype=np.float32)

        code = self._code
        chips_per_bit = len(code) * samples_per_chip

        num_bits = len(chips) // chips_per_bit
        if num_bits == 0:
            return np.array([], dtype=np.float32)

        data_bits = np.zeros(num_bits, dtype=np.float32)

        for i in range(num_bits):
            start = i * chips_per_bit
            segment = chips[start:start + chips_per_bit]
            if len(segment) < chips_per_bit:
                break

            code_repeated = np.tile(code, samples_per_chip)
            correlation = np.sum(segment * (code_repeated * 2 - 1))
            data_bits[i] = 1 if correlation > 0 else 0

        return data_bits

    def set_code(self, code: np.ndarray) -> None:
        self._code = code

    def update_code(self, code_type: str = None, code_seed: int = None) -> None:
        if code_type is not None:
            self.code_type = code_type
        if code_seed is not None:
            self.code_seed = code_seed
        self._code = self._generate_code()


def create_despreader(
    code_type: str = "gold",
    code_length: int = 1023,
    code_seed: int = 12345,
    code: Optional[np.ndarray] = None,
) -> DSSSDespreader:
    return DSSSDespreader(
        code=code,
        code_type=code_type,
        code_length=code_length,
        code_seed=code_seed,
    )