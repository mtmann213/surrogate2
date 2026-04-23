"""DSSS Spreading code generation and spreading/despreading."""

import logging
import random
from typing import Optional, Tuple
from dataclasses import dataclass

import numpy as np


logger = logging.getLogger(__name__)


@dataclass
class SpreadingCode:
    code: np.ndarray
    code_type: str
    length: int
    seed: int


def generate_gold_code(seed: int, length: int = 1023) -> np.ndarray:
    """Generate Gold code sequence.

    Gold codes are generated from the XOR of two m-sequences with preferred polynomials.
    Length options: 1023, 2047, 4095 (for 10-bit, 11-bit, 12-bit registers).
    """
    if length == 1023:
        nbits = 10
        taps1 = [0, 3]  # x^10 + x^3 + 1 in polynomial form, bit positions from MSB
        taps2 = [0, 3, 2]  # x^10 + x^3 + x^2 + 1
    elif length == 2047:
        nbits = 11
        taps1 = [0, 2]
        taps2 = [0, 9, 7, 1]
    elif length == 4095:
        nbits = 12
        taps1 = [0, 6, 4, 1]
        taps2 = [0, 12, 8, 4, 2]
    else:
        logger.warning(f"Invalid Gold code length {length}, using 1023")
        nbits = 10
        taps1 = [0, 3]
        taps2 = [0, 3, 2]

    random.seed(seed)
    init1 = [random.randint(0, 1) for _ in range(nbits)]
    init2 = [random.randint(0, 1) for _ in range(nbits)]

    def m_sequence(n: int, init: list, taps: list) -> list:
        lfsr = init[:]
        result = []
        for _ in range(n):
            result.append(lfsr[0])
            feedback = lfsr[0]
            for t in taps[1:]:
                feedback ^= lfsr[n - 1 - t]
            lfsr = [feedback] + lfsr[:-1]
        return result

    seq1 = m_sequence(nbits, init1, taps1)
    seq2 = m_sequence(nbits, init2, taps2)

    if len(seq1) < length:
        seq1 = (seq1 * ((length // len(seq1)) + 2))[:length]
    if len(seq2) < length:
        seq2 = (seq2 * ((length // len(seq2)) + 2))[:length]

    gold = [s1 ^ s2 for s1, s2 in zip(seq1, seq2)]
    return np.array(gold[:length], dtype=np.float32)


def generate_walsh_code(index: int, length: int = 64) -> np.ndarray:
    """Generate Walsh-Hadamard code sequence.

    Walsh codes are orthogonal and used in CDMA.
    Length must be power of 2: 64, 256, 512, 1024, etc.
    """
    if length < 64:
        length = 64

    def hadamard(order: int) -> np.ndarray:
        if order == 1:
            return np.array([[1, 1], [1, -1]], dtype=np.float32)
        else:
            H = hadamard(order // 2)
            return np.vstack([
                np.hstack([H, H]),
                np.hstack([H, -H])
            ])

    H = hadamard(length)
    row = H[index % length]
    code = np.where(row == 1, 1, 0).astype(np.float32)
    return code


def generate_pn_sequence(seed: int, length: int = 1023, poly: Optional[list] = None) -> np.ndarray:
    """Generate PN (Pseudo-Noise) sequence.

    Uses linear feedback shift register with configurable polynomial.
    """
    if poly is None:
        poly = [10, 3]

    nbits = len(poly) - 1
    random.seed(seed)
    lfsr = [random.randint(0, 1) for _ in range(nbits)]

    result = []
    for _ in range(length):
        result.append(lfsr[0])
        feedback = lfsr[0]
        for p in poly[1:]:
            feedback ^= lfsr[nbits - 1 - p]
        lfsr = [feedback] + lfsr[:-1]

    return np.array(result, dtype=np.float32)


class DSSSSpreader:
    def __init__(
        self,
        code_type: str = "gold",
        code_length: int = 1023,
        code_seed: int = 12345,
    ):
        self.code_type = code_type
        self.code_length = code_length
        self.code_seed = code_seed
        self._code: Optional[np.ndarray] = None
        self._generate_code()

    def _generate_code(self) -> None:
        if self.code_type == "gold":
            self._code = generate_gold_code(self.code_seed, self.code_length)
        elif self.code_type == "walsh":
            self._code = generate_walsh_code(self.code_seed % 64, self.code_length)
        elif self.code_type == "pn":
            self._code = generate_pn_sequence(self.code_seed, self.code_length)
        else:
            logger.warning(f"Unknown code type {self.code_type}, using Gold")
            self._code = generate_gold_code(self.code_seed, self.code_length)
        logger.debug(f"Generated {self.code_type} code, length {self.code_length}")

    @property
    def code(self) -> np.ndarray:
        return self._code

    def spread(self, data_bits: np.ndarray) -> np.ndarray:
        """Spread data bits using DSSS.

        Args:
            data_bits: Binary data array (0s and 1s)

        Returns:
            Spread chips
        """
        if self._code is None:
            logger.error("Spreading code not generated")
            return data_bits

        if len(data_bits) == 0:
            return np.array([], dtype=np.float32)

        code = self._code
        if len(code) < len(data_bits):
            code = np.tile(code, (len(data_bits) // len(code)) + 1)

        chips = np.zeros(len(data_bits) * len(code), dtype=np.float32)
        for i, bit in enumerate(data_bits):
            if bit > 0.5:
                chips[i * len(code):(i + 1) * len(code)] = code
            else:
                chips[i * len(code):(i + 1) * len(code)] = 1 - code

        return chips

    def despread(self, chips: np.ndarray, samples_per_chip: int = 1) -> np.ndarray:
        """Despread chips to recover data bits.

        Args:
            chips: Spread chip sequence
            samples_per_chip: Number of samples per chip

        Returns:
            Recovered data bits
        """
        if self._code is None:
            logger.error("Spreading code not generated")
            return np.array([], dtype=np.float32)

        code = self._code
        code_integral = np.zeros(len(code), dtype=np.float32)
        for c in code:
            if c > 0.5:
                code_integral += 1
            else:
                code_integral -= 1

        num_bits = len(chips) // (len(code) * samples_per_chip)
        data_bits = np.zeros(num_bits, dtype=np.float32)

        for i in range(num_bits):
            start = i * len(code) * samples_per_chip
            end = start + len(code) * samples_per_chip
            chip_segment = chips[start:end]

            despread_vals = []
            for j in range(len(code)):
                chip_samples = chip_segment[j * samples_per_chip:(j + 1) * samples_per_chip]
                energy = np.sum(chip_samples * (code[j] * 2 - 1))
                despread_vals.append(energy)

            correlation = sum(d * c for d, c in zip(despread_vals, code_integral))
            data_bits[i] = 1 if correlation > 0 else 0

        return data_bits

    def get_code_info(self) -> SpreadingCode:
        return SpreadingCode(
            code=self._code,
            code_type=self.code_type,
            length=self.code_length,
            seed=self.code_seed,
        )


def create_spreader(
    code_type: str = "gold",
    code_length: int = 1023,
    code_seed: int = 12345,
) -> DSSSSpreader:
    return DSSSSpreader(code_type=code_type, code_length=code_length, code_seed=code_seed)