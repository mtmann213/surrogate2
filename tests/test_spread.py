"""Tests for DSSS spreading."""

import unittest
import numpy as np
import random
from surrogate.tx.spread import (
    generate_gold_code, generate_walsh_code, generate_pn_sequence,
    DSSSSpreader, create_spreader
)


class TestSpreading(unittest.TestCase):
    def test_gold_code_generation(self):
        code = generate_gold_code(seed=12345, length=1023)
        self.assertEqual(len(code), 1023)
        self.assertTrue(np.all((code == 0) | (code == 1)))

    def test_gold_code_different_seeds(self):
        code1 = generate_gold_code(seed=100, length=1023)
        code2 = generate_gold_code(seed=200, length=1023)
        self.assertFalse(np.array_equal(code1, code2))

    def test_walsh_code(self):
        code = generate_walsh_code(index=0, length=64)
        self.assertEqual(len(code), 64)

    def test_pn_sequence(self):
        code = generate_pn_sequence(seed=12345, length=255)
        self.assertEqual(len(code), 255)

    def test_spreader_spread(self):
        spreader = create_spreader(code_type="gold", code_length=1023, code_seed=12345)
        data_bits = np.array([1, 0, 1, 1, 0], dtype=np.float32)
        chips = spreader.spread(data_bits)
        self.assertEqual(len(chips), len(data_bits) * 1023)

    def test_spreader_despread(self):
        spreader = create_spreader(code_type="gold", code_length=1023, code_seed=12345)
        data_bits = np.array([1, 0, 1, 1, 0], dtype=np.float32)
        chips = spreader.spread(data_bits)
        despread_bits = spreader.despread(chips, samples_per_chip=1)
        np.testing.assert_array_equal(data_bits, despread_bits)


class TestSpreadingCodeProperties(unittest.TestCase):
    def test_gold_code_autocorrelation(self):
        code = generate_gold_code(seed=12345, length=1023)
        autocorr = np.correlate(code, code, mode="full")
        peak_idx = len(autocorr) // 2
        self.assertGreater(autocorr[peak_idx], len(code) * 0.8)

    def test_code_properties(self):
        spreader = create_spreader(code_type="gold", code_length=1023, code_seed=12345)
        code_info = spreader.get_code_info()
        self.assertEqual(code_info.code_type, "gold")
        self.assertEqual(code_info.length, 1023)
        self.assertEqual(code_info.seed, 12345)


if __name__ == "__main__":
    unittest.main()