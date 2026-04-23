"""Config schema validation using pydantic."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class RFSchema(BaseModel):
    device: str = "b210"
    serial: Optional[str] = None
    master_clock_rate: float = 30e6
    sample_rate: float = 1e6
    gain: float = Field(default=30.0, ge=0, le=60)
    antenna: str = "TX/RX"


class HoppingSchema(BaseModel):
    enable: bool = True
    type: str = "fast_hop"
    pattern: str = "custom"
    frequencies: List[float] = Field(default_factory=lambda: [2.4e9, 2.42e9, 2.44e9, 2.46e9, 2.48e9])
    seed: int = 12345
    dwell_time: float = 0.001
    transition_time: float = 1e-6


class FrequencySchema(BaseModel):
    center: float = 2.4e9
    channelization: float = 10e6
    hopping: HoppingSchema = Field(default_factory=HoppingSchema)


class BurstSchema(BaseModel):
    enable: bool = True
    update_period: float = 0.1
    first_duration: float = 0.05
    jitter: float = 1e-6


class TransitionSchema(BaseModel):
    enable: bool = True
    time: float = 0.0


class TimingSchema(BaseModel):
    pps_source: str = "external"
    sync_to_pps: bool = True
    burst: BurstSchema = Field(default_factory=BurstSchema)
    transition: TransitionSchema = Field(default_factory=TransitionSchema)


class SpreadingSchema(BaseModel):
    enable: bool = True
    code_type: str = "gold"
    code_length: int = 1023
    code_seed: int = 12345


class ModulationSchema(BaseModel):
    chip_rate: float = 1e6
    chip_modulation: str = "bpsk"
    spreading: SpreadingSchema = Field(default_factory=SpreadingSchema)


class FrameInvariantSchema(BaseModel):
    position: int = 0
    length: int = 16
    pattern: str = "syncword"


class FrameSchema(BaseModel):
    preamble: str = "10101010"
    syncword: str = "1110011010011100"
    header_length: int = 16
    invariant: List[FrameInvariantSchema] = Field(default_factory=list)
    max_data_length: int = 256


class DataSchema(BaseModel):
    bit_rate: float = 50000
    bit_modulation: str = "bpsk"
    frame: FrameSchema = Field(default_factory=FrameSchema)
    crc: str = "crc16"
    fec: str = "none"


class IOEndpointSchema(BaseModel):
    type: str = "zmq"
    endpoint: str = "tcp://localhost:5555"


class IOSchema(BaseModel):
    tx_source: IOEndpointSchema = Field(default_factory=lambda: IOEndpointSchema(type="zmq", endpoint="tcp://localhost:5555"))
    rx_output: IOEndpointSchema = Field(default_factory=lambda: IOEndpointSchema(type="zmq", endpoint="tcp://localhost:5556"))


class DuplexSchema(BaseModel):
    mode: str = "full_duplex"
    switch_time: float = 0.001
    rx_antenna: str = "RX2"


class AnomalyBitFlipSchema(BaseModel):
    enable: bool = False
    probability: float = 0.001


class AnomalyFrameDropSchema(BaseModel):
    enable: bool = False
    probability: float = 0.01


class AnomalyFrameDuplicateSchema(BaseModel):
    enable: bool = False
    probability: float = 0.01


class AnomalyFreqOffsetSchema(BaseModel):
    enable: bool = False
    offset_hz: float = 1000


class AnomalyTypesSchema(BaseModel):
    bit_flip: AnomalyBitFlipSchema = Field(default_factory=AnomalyBitFlipSchema)
    frame_drop: AnomalyFrameDropSchema = Field(default_factory=AnomalyFrameDropSchema)
    frame_duplicate: AnomalyFrameDuplicateSchema = Field(default_factory=AnomalyFrameDuplicateSchema)
    freq_offset: AnomalyFreqOffsetSchema = Field(default_factory=AnomalyFreqOffsetSchema)


class AnomalySchema(BaseModel):
    enable: bool = False
    log_file: bool = True
    log_level: str = "info"
    types: AnomalyTypesSchema = Field(default_factory=AnomalyTypesSchema)


class LoggingSchema(BaseModel):
    enable: bool = True
    file: str = "surrogate.log"
    level: str = "debug"
    log_timing: bool = True
    log_transmissions: bool = True


class ControlSchema(BaseModel):
    enable: bool = True
    zmq_endpoint: str = "tcp://*:5557"
    http_endpoint: str = "localhost:8080"
    config_watch: bool = True


class SurrogateSchema(BaseModel):
    rf: RFSchema = Field(default_factory=RFSchema)
    frequency: FrequencySchema = Field(default_factory=FrequencySchema)
    timing: TimingSchema = Field(default_factory=TimingSchema)
    modulation: ModulationSchema = Field(default_factory=ModulationSchema)
    data: DataSchema = Field(default_factory=DataSchema)
    io: IOSchema = Field(default_factory=IOSchema)
    duplex: DuplexSchema = Field(default_factory=DuplexSchema)
    anomaly: AnomalySchema = Field(default_factory=AnomalySchema)
    logging: LoggingSchema = Field(default_factory=LoggingSchema)
    control: ControlSchema = Field(default_factory=ControlSchema)