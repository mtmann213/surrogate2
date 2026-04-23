"""Surrogate configuration types."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class DeviceType(str, Enum):
    B205 = "b205"
    B210 = "b210"


class PPSSource(str, Enum):
    EXTERNAL = "external"
    INTERNAL = "internal"
    GPSDO = "gpsdo"


class HopType(str, Enum):
    FIXED = "fixed"
    FAST_HOP = "fast_hop"
    SLOW_HOP = "slow_hop"
    SEQUENTIAL = "sequential"
    PSEUDO_RANDOM = "pseudo_random"
    CUSTOM = "custom"


class ChipModulation(str, Enum):
    BPSK = "bpsk"
    QPSK = "qpsk"
    CCSK = "ccsk"
    OOK = "ook"


class BitModulation(str, Enum):
    BPSK = "bpsk"
    QPSK = "qpsk"


class SpreadingCodeType(str, Enum):
    GOLD = "gold"
    WALSH = "walsh"
    PN = "pn"


class CRCType(str, Enum):
    CRC8 = "crc8"
    CRC16 = "crc16"
    CRC32 = "crc32"


class FECType(str, Enum):
    NONE = "none"
    CONV = "conv"
    RS = "rs"


class IOType(str, Enum):
    ZMQ = "zmq"
    UDP = "udp"
    FIFO = "fifo"
    SOCKET = "socket"


class DuplexMode(str, Enum):
    HALF_DUPLEX = "half_duplex"
    FULL_DUPLEX = "full_duplex"
    DUAL_STATION = "dual_station"


class LogLevel(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class RFConfig:
    device: DeviceType = DeviceType.B210
    serial: Optional[str] = None
    master_clock_rate: float = 30e6
    sample_rate: float = 1e6
    gain: float = 30.0
    antenna: str = "TX/RX"


@dataclass
class HoppingConfig:
    enable: bool = True
    type: HopType = HopType.FAST_HOP
    pattern: str = "custom"
    frequencies: list = field(default_factory=lambda: [2.4e9, 2.42e9, 2.44e9, 2.46e9, 2.48e9])
    seed: int = 12345
    dwell_time: float = 0.001
    transition_time: float = 1e-6


@dataclass
class FrequencyConfig:
    center: float = 2.4e9
    channelization: float = 10e6
    hopping: HoppingConfig = field(default_factory=HoppingConfig)


@dataclass
class BurstConfig:
    enable: bool = True
    update_period: float = 0.1
    first_duration: float = 0.05
    jitter: float = 1e-6


@dataclass
class TransitionConfig:
    enable: bool = True
    time: float = 0.0


@dataclass
class TimingConfig:
    pps_source: PPSSource = PPSSource.EXTERNAL
    sync_to_pps: bool = True
    burst: BurstConfig = field(default_factory=BurstConfig)
    transition: TransitionConfig = field(default_factory=TransitionConfig)


@dataclass
class SpreadingConfig:
    enable: bool = True
    code_type: SpreadingCodeType = SpreadingCodeType.GOLD
    code_length: int = 1023
    code_seed: int = 12345


@dataclass
class ModulationConfig:
    chip_rate: float = 1e6
    chip_modulation: ChipModulation = ChipModulation.BPSK
    spreading: SpreadingConfig = field(default_factory=SpreadingConfig)


@dataclass
class FrameInvariant:
    position: int = 0
    length: int = 16
    pattern: str = "syncword"


@dataclass
class FrameConfig:
    preamble: str = "10101010"
    syncword: str = "1110011010011100"
    header_length: int = 16
    invariant: list = field(default_factory=list)
    max_data_length: int = 256


@dataclass
class DataConfig:
    bit_rate: float = 50000
    bit_modulation: BitModulation = BitModulation.BPSK
    frame: FrameConfig = field(default_factory=FrameConfig)
    crc: CRCType = CRCType.CRC16
    fec: FECType = FECType.NONE


@dataclass
class IOEndpoint:
    type: IOType = IOType.ZMQ
    endpoint: str = "tcp://localhost:5555"


@dataclass
class IOConfig:
    tx_source: IOEndpoint = field(default_factory=lambda: IOEndpoint(type=IOType.ZMQ, endpoint="tcp://localhost:5555"))
    rx_output: IOEndpoint = field(default_factory=lambda: IOEndpoint(type=IOType.ZMQ, endpoint="tcp://localhost:5556"))


@dataclass
class DuplexConfig:
    mode: DuplexMode = DuplexMode.FULL_DUPLEX
    switch_time: float = 0.001
    rx_antenna: str = "RX2"


@dataclass
class AnomalyBitFlip:
    enable: bool = False
    probability: float = 0.001


@dataclass
class AnomalyFrameDrop:
    enable: bool = False
    probability: float = 0.01


@dataclass
class AnomalyFrameDuplicate:
    enable: bool = False
    probability: float = 0.01


@dataclass
class AnomalyFreqOffset:
    enable: bool = False
    offset_hz: float = 1000


@dataclass
class AnomalyTypes:
    bit_flip: AnomalyBitFlip = field(default_factory=AnomalyBitFlip)
    frame_drop: AnomalyFrameDrop = field(default_factory=AnomalyFrameDrop)
    frame_duplicate: AnomalyFrameDuplicate = field(default_factory=AnomalyFrameDuplicate)
    freq_offset: AnomalyFreqOffset = field(default_factory=AnomalyFreqOffset)


@dataclass
class AnomalyConfig:
    enable: bool = False
    log_file: bool = True
    log_level: LogLevel = LogLevel.INFO
    types: AnomalyTypes = field(default_factory=AnomalyTypes)


@dataclass
class LoggingConfig:
    enable: bool = True
    file: str = "surrogate.log"
    level: LogLevel = LogLevel.DEBUG
    log_timing: bool = True
    log_transmissions: bool = True


@dataclass
class ControlConfig:
    enable: bool = True
    zmq_endpoint: str = "tcp://*:5557"
    http_endpoint: str = "localhost:8080"
    config_watch: bool = True


@dataclass
class SurrogateConfig:
    rf: RFConfig = field(default_factory=RFConfig)
    frequency: FrequencyConfig = field(default_factory=FrequencyConfig)
    timing: TimingConfig = field(default_factory=TimingConfig)
    modulation: ModulationConfig = field(default_factory=ModulationConfig)
    data: DataConfig = field(default_factory=DataConfig)
    io: IOConfig = field(default_factory=IOConfig)
    duplex: DuplexConfig = field(default_factory=DuplexConfig)
    anomaly: AnomalyConfig = field(default_factory=AnomalyConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    control: ControlConfig = field(default_factory=ControlConfig)