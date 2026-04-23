"""Tests for frequency hopping."""

import unittest
import time
from surrogate.tx.hop import HopController, create_hop_controller, HopType


class TestHopController(unittest.TestCase):
    def setUp(self):
        self.hop = create_hop_controller(
            hop_type="fast_hop",
            frequencies=[2.4e9, 2.42e9, 2.44e9, 2.46e9, 2.48e9],
            seed=12345,
            dwell_time=0.001,
        )

    def test_initial_frequency(self):
        freq = self.hop.next_frequency()
        self.assertIn(freq, self.hop.frequencies)

    def test_hop_sequence(self):
        self.hop.start()
        freqs = [self.hop.next_frequency() for _ in range(10)]
        self.assertGreater(len(set(freqs)), 1)

    def test_hop_state(self):
        self.hop.start()
        self.hop.next_frequency()
        self.assertGreater(self.hop.state.total_hops, 0)

    def test_fixed_hop(self):
        fixed_hop = create_hop_controller(hop_type="fixed", frequencies=[2.4e9])
        fixed_hop.start()
        freq = fixed_hop.next_frequency()
        self.assertEqual(freq, 2.4e9)

    def test_frequency_list_update(self):
        new_freqs = [2.5e9, 2.55e9, 2.6e9]
        self.hop.update_frequencies(new_freqs)
        self.hop.start()
        freq = self.hop.next_frequency()
        self.assertIn(freq, new_freqs)


class TestHopPattern(unittest.TestCase):
    def test_sequential_pattern(self):
        seq = create_hop_controller(hop_type="sequential", frequencies=[2.4e9, 2.42e9])
        seq.start()
        self.assertEqual(seq.next_frequency(), 2.4e9)
        self.assertEqual(seq.next_frequency(), 2.42e9)

    def test_pseudo_random_pattern(self):
        pr = create_hop_controller(hop_type="pseudo_random", frequencies=[2.4e9, 2.42e9, 2.44e9], seed=42)
        pr.start()
        freqs = [pr.next_frequency() for _ in range(5)]
        self.assertEqual(len(freqs), 5)


if __name__ == "__main__":
    unittest.main()