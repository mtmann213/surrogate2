"""Tests for frame generation."""

import unittest
import numpy as np
from surrogate.tx.frame import FrameGenerator, create_frame_generator


class TestFrameGenerator(unittest.TestCase):
    def setUp(self):
        self.frame_gen = create_frame_generator(
            preamble="10101010",
            syncword="1110011010011100",
            max_data_length=256,
            crc_type="crc16",
        )

    def test_generate_frame(self):
        data = b"Hello World"
        raw_bits, frame = self.frame_gen.generate(data)
        self.assertIsNotNone(frame)
        self.assertEqual(frame.data, data)
        self.assertIn("1110011010011100", frame.invariant_bits)

    def test_frame_length(self):
        data = b"Test data"
        raw_bits, frame = self.frame_gen.generate(data)
        self.assertGreater(len(raw_bits), 0)

    def test_sequence_increment(self):
        data = b"Test"
        _, frame1 = self.frame_gen.generate(data)
        _, frame2 = self.frame_gen.generate(data)
        self.assertEqual(frame2.header.sequence, frame1.header.sequence + 1)


if __name__ == "__main__":
    unittest.main()