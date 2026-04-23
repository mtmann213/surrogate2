"""Frame generation with invariant sections."""

import struct
import logging
from typing import Optional, List, Tuple
from dataclasses import dataclass

import numpy as np


logger = logging.getLogger(__name__)


@dataclass
class FrameHeader:
    frame_type: int = 0
    length: int = 0
    sequence: int = 0
    timestamp: int = 0
    flags: int = 0


@dataclass
class Frame:
    raw_bits: np.ndarray
    data: bytes
    header: FrameHeader
    crc: int = 0
    invariant_bits: str = ""
    variant_bits: str = ""
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


def calculate_crc8(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 0x80:
                crc = (crc << 1) ^ 0x07
            else:
                crc <<= 1
            crc &= 0xFF
    return crc


def calculate_crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def calculate_crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xEDB88320
            else:
                crc >>= 1
    return crc ^ 0xFFFFFFFF


class FrameGenerator:
    def __init__(
        self,
        preamble: str = "10101010",
        syncword: str = "1110011010011100",
        header_length: int = 16,
        max_data_length: int = 256,
        crc_type: str = "crc16",
        invariant: Optional[List[dict]] = None,
    ):
        self.preamble = preamble
        self.syncword = syncword
        self.header_length = header_length
        self.max_data_length = max_data_length
        self.crc_type = crc_type
        self.invariant = invariant or []
        self._sequence = 0

    def _pack_header(self, header: FrameHeader) -> str:
        frame_type_bits = format(header.frame_type, f"0{self.header_length}b")
        length_bits = format(header.length, f"0{self.header_length}b")
        seq_bits = format(header.sequence, f"0{self.header_length}b")
        timestamp_bits = format(header.timestamp, f"0{32}b")
        flags_bits = format(header.flags, f"0{8}b")
        return frame_type_bits + length_bits + seq_bits + timestamp_bits + flags_bits

    def _calculate_crc(self, data: bytes) -> int:
        if self.crc_type == "crc8":
            return calculate_crc8(data)
        elif self.crc_type == "crc16":
            return calculate_crc16(data)
        elif self.crc_type == "crc32":
            return calculate_crc32(data)
        return 0

    def generate(
        self,
        data: bytes,
        frame_type: int = 0,
        timestamp: Optional[int] = None,
    ) -> Tuple[np.ndarray, Frame]:
        if len(data) > self.max_data_length:
            logger.warning(f"Data exceeds max length, truncating from {len(data)} to {self.max_data_length}")
            data = data[:self.max_data_length]

        if timestamp is None:
            import time
            timestamp = int(time.time() * 1000)

        header = FrameHeader(
            frame_type=frame_type,
            length=len(data),
            sequence=self._sequence,
            timestamp=timestamp,
            flags=0,
        )
        self._sequence += 1

        crc = self._calculate_crc(data)
        crc_bits = format(crc, f"0{(self.crc_type == 'crc32' and 32 or (self.crc_type == 'crc16' and 16 or 8))}b")

        preamble_bits = self.preamble
        sync_bits = self.syncword
        header_bits = self._pack_header(header)
        data_bits = self._bits_to_string(data)
        invariant_bits = preamble_bits + sync_bits
        variant_bits = header_bits + data_bits + crc_bits

        all_bits_str = invariant_bits + variant_bits
        raw_bits = np.array([int(b) for b in all_bits_str], dtype=np.float32)

        frame = Frame(
            raw_bits=raw_bits,
            data=data,
            header=header,
            crc=crc,
            invariant_bits=invariant_bits,
            variant_bits=variant_bits,
        )

        return raw_bits, frame

    def _bits_to_string(self, data: bytes) -> str:
        result = ""
        for byte in data:
            result += format(byte, "08b")
        return result

    def parse(
        self,
        raw_bits: np.ndarray,
    ) -> Optional[Frame]:
        bits_str = "".join([str(int(b)) for b in raw_bits])
        sync_idx = bits_str.find(self.syncword)
        if sync_idx < 0:
            logger.warning("Syncword not found in frame")
            return None
        bits_str = bits_str[sync_idx + len(self.syncword):]

        header_start = 0
        header_bits = bits_str[header_start:header_start + self.header_length * 5 + 32 + 8]
        if len(header_bits) < self.header_length * 5 + 32 + 8:
            logger.warning("Incomplete frame header")
            return

        idx = 0
        frame_type = int(header_bits[idx:idx + self.header_length], 2)
        idx += self.header_length
        length = int(header_bits[idx:idx + self.header_length], 2)
        idx += self.header_length
        seq = int(header_bits[idx:idx + self.header_length], 2)
        idx += self.header_length
        timestamp = int(header_bits[idx:idx + 32], 2)
        idx += 32
        flags = int(header_bits[idx:idx + 8], 2)
        idx += 8

        data_bits = bits_str[idx:idx + length * 8]
        data = bytes([int(data_bits[i:i + 8], 2) for i in range(0, len(data_bits), 8)])

        header = FrameHeader(
            frame_type=frame_type,
            length=length,
            sequence=seq,
            timestamp=timestamp,
            flags=flags,
        )

        return Frame(
            raw_bits=raw_bits,
            data=data,
            header=header,
            metadata={"raw_bits": bits_str},
        )

    @property
    def sequence(self) -> int:
        return self._sequence

    @sequence.setter
    def sequence(self, value: int) -> None:
        self._sequence = value

    def generate_preamble_samples(self, samples_per_bit: int = 1) -> np.ndarray:
        preamble_array = np.array([int(b) for b in self.preamble], dtype=np.float32)
        return np.repeat(preamble_array, samples_per_bit)

    def generate_sync_samples(self, samples_per_bit: int = 1) -> np.ndarray:
        sync_array = np.array([int(b) for b in self.syncword], dtype=np.float32)
        return np.repeat(sync_array, samples_per_bit)


def create_frame_generator(
    preamble: str = "10101010",
    syncword: str = "1110011010011100",
    **kwargs
) -> FrameGenerator:
    return FrameGenerator(preamble=preamble, syncword=syncword, **kwargs)