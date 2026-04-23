"""Frame parsing for RX path."""

import logging
from typing import Optional, Tuple
from dataclasses import dataclass

import numpy as np


logger = logging.getLogger(__name__)


@dataclass
class ParsedFrame:
    data: bytes
    header: dict
    crc: int
    crc_valid: bool
    rssi: float = 0.0
    snr: float = 0.0
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class FrameParser:
    def __init__(
        self,
        preamble: str = "10101010",
        syncword: str = "1110011010011100",
        header_length: int = 16,
        crc_type: str = "crc16",
    ):
        self.preamble = preamble
        self.syncword = syncword
        self.header_length = header_length
        self.crc_type = crc_type

        self._sync_bits: Optional[np.ndarray] = None
        self._build_sync_pattern()

    def _build_sync_pattern(self) -> None:
        self._sync_bits = np.array([int(b) for b in self.syncword], dtype=np.float32)

    def parse(
        self,
        iq_samples: np.ndarray,
    ) -> Optional[ParsedFrame]:
        bits = self._iq_to_bits(iq_samples)
        if bits is None:
            return None

        bits_str = "".join([str(int(b)) for b in bits])
        sync_idx = bits_str.find(self.syncword)
        if sync_idx < 0:
            logger.warning("Syncword not found")
            return None

        bits_after_sync = bits_str[sync_idx + len(self.syncword):]
        if len(bits_after_sync) < self.header_length * 5 + 32 + 8:
            logger.warning("Incomplete frame")
            return None

        idx = 0
        frame_type = int(bits_after_sync[idx:idx + self.header_length], 2)
        idx += self.header_length
        length = int(bits_after_sync[idx:idx + self.header_length], 2)
        idx += self.header_length
        seq = int(bits_after_sync[idx:idx + self.header_length], 2)
        idx += self.header_length
        timestamp = int(bits_after_sync[idx:idx + 32], 2)
        idx += 32
        flags = int(bits_after_sync[idx:idx + 8], 2)
        idx += 8

        data_bits = bits_after_sync[idx:idx + length * 8]
        data = bytes([int(data_bits[i:i + 8], 2) for i in range(0, len(data_bits), 8)])

        crc_start = idx + length * 8
        crc_len = 8 if self.crc_type == "crc8" else (16 if self.crc_type == "crc16" else 32)
        crc = int(bits_after_sync[crc_start:crc_start + crc_len], 2) if crc_start + crc_len <= len(bits_after_sync) else 0

        rssi = np.mean(np.abs(iq_samples) ** 2)
        snr = self._estimate_snr(iq_samples)

        return ParsedFrame(
            data=data,
            header={
                "frame_type": frame_type,
                "length": length,
                "sequence": seq,
                "timestamp": timestamp,
                "flags": flags,
            },
            crc=crc,
            crc_valid=self._verify_crc(data, crc),
            rssi=rssi,
            snr=snr,
            metadata={"raw_bits": bits_str},
        )

    def _iq_to_bits(self, iq_samples: np.ndarray) -> Optional[np.ndarray]:
        if len(iq_samples) == 0:
            return None

        bits = np.zeros(len(iq_samples), dtype=np.float32)
        for i, sample in enumerate(iq_samples):
            phase = np.angle(sample)
            bits[i] = 1 if phase >= 0 or np.abs(sample) > 0.5 else 0
        return bits

    def _verify_crc(self, data: bytes, expected_crc: int) -> bool:
        if self.crc_type == "crc8":
            calculated = self._calculate_crc8(data)
        elif self.crc_type == "crc16":
            calculated = self._calculate_crc16(data)
        elif self.crc_type == "crc32":
            calculated = self._calculate_crc32(data)
        else:
            calculated = 0
        return calculated == expected_crc

    def _calculate_crc8(self, data: bytes) -> int:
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

    def _calculate_crc16(self, data: bytes) -> int:
        crc = 0xFFFF
        for b in data:
            crc ^= b
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc

    def _calculate_crc32(self, data: bytes) -> int:
        crc = 0xFFFFFFFF
        for b in data:
            crc ^= b
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xEDB88320
                else:
                    crc >>= 1
        return crc ^ 0xFFFFFFFF

    def _estimate_snr(self, samples: np.ndarray) -> float:
        signal_power = np.mean(np.abs(samples) ** 2)
        noise_power = np.var(np.abs(samples))
        if noise_power > 0:
            return 10 * np.log10(signal_power / noise_power)
        return 0.0


def create_parser(
    preamble: str = "10101010",
    syncword: str = "1110011010011100",
    **kwargs
) -> FrameParser:
    return FrameParser(preamble=preamble, syncword=syncword, **kwargs)