"""Tests for anomaly injection."""

import unittest
from surrogate.anomaly.injector import AnomalyInjector, AnomalyConfig, create_injector


class TestAnomalyInjector(unittest.TestCase):
    def setUp(self):
        self.config = AnomalyConfig(
            enable=True,
            bit_flip_probability=0.5,
            frame_drop_probability=0.5,
            frame_duplicate_probability=0.5,
            freq_offset_hz=1000,
            timing_jitter_sec=0.001,
        )
        self.injector = create_injector(enable=True, config=self.config)

    def test_bit_flip_enabled(self):
        data = b"AAAA"  # All 0s
        result = self.injector.inject_bit_flip(data)
        self.assertNotEqual(data, result)

    def test_bit_flip_disabled(self):
        injector = AnomalyInjector(enable=False)
        data = b"AAAA"
        result = injector.inject_bit_flip(data)
        self.assertEqual(data, result)

    def test_frame_drop(self):
        should_drop = self.injector.inject_frame_drop()
        self.assertTrue(should_drop)

    def test_should_duplicate(self):
        dup = self.injector.should_duplicate_frame()
        self.assertTrue(dup)

    def test_freq_offset(self):
        freq = 2.4e9
        offset_freq = self.injector.apply_freq_offset(freq)
        self.assertEqual(offset_freq, 2.4e9 + 1000)

    def test_timing_jitter(self):
        ts = 1.0
        jittered = self.injector.apply_timing_jitter(ts)
        self.assertNotEqual(ts, jittered)

    def test_anomaly_logging(self):
        self.injector.inject_bit_flip(b"TEST")
        events = self.injector.get_events()
        self.assertGreater(len(events), 0)


class TestAnomalyConfig(unittest.TestCase):
    def test_default_config(self):
        config = AnomalyConfig()
        self.assertFalse(config.enable)
        self.assertEqual(config.bit_flip_probability, 0.001)


if __name__ == "__main__":
    unittest.main()