"""Anomaly type definitions."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class AnomalyType(str, Enum):
    BIT_FLIP = "bit_flip"
    FRAME_DROP = "frame_drop"
    FRAME_DUPLICATE = "frame_duplicate"
    FRAME_REORDER = "frame_reorder"
    FREQ_OFFSET = "freq_offset"
    TIMING_JITTER = "timing_jitter"
    AMPLITUDE_DISTORTION = "amplitude_distortion"
    PHASE_NOISE = "phase_noise"
    CHANNEL_DROPOUT = "channel_dropout"


@dataclass
class BitFlipAnomaly:
    enable: bool = False
    probability: float = 0.001
    flip_count: int = 1


@dataclass
class FrameDropAnomaly:
    enable: bool = False
    probability: float = 0.01


@dataclass
class FrameDuplicateAnomaly:
    enable: bool = False
    probability: float = 0.01
    max_duplicates: int = 3


@dataclass
class FrameReorderAnomaly:
    enable: bool = False
    probability: float = 0.0
    window_size: int = 10


@dataclass
class FreqOffsetAnomaly:
    enable: bool = False
    offset_hz: float = 1000
    sweep_rate_hz_per_sec: float = 0.0


@dataclass
class TimingJitterAnomaly:
    enable: bool = False
    jitter_ns: float = 100
    distribution: str = "uniform"


@dataclass
class AmplitudeDistortionAnomaly:
    enable: bool = False
    attenuation_db: float = 0.0
    distortion_percent: float = 0.0


@dataclass
class PhaseNoiseAnomaly:
    enable: bool = False
    noise_level_rad: float = 0.0


@dataclass
class ChannelDropoutAnomaly:
    enable: bool = False
    dropout_duration_ms: float = 10
    dropout_interval_sec: float = 1.0


ANOMALY_TYPES = {
    "bit_flip": BitFlipAnomaly,
    "frame_drop": FrameDropAnomaly,
    "frame_duplicate": FrameDuplicateAnomaly,
    "frame_reorder": FrameReorderAnomaly,
    "freq_offset": FreqOffsetAnomaly,
    "timing_jitter": TimingJitterAnomaly,
    "amplitude_distortion": AmplitudeDistortionAnomaly,
    "phase_noise": PhaseNoiseAnomaly,
    "channel_dropout": ChannelDropoutAnomaly,
}