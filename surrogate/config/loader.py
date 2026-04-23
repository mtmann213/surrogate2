"""Configuration loader with file watching support."""

import os
import sys
import yaml
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Callable

from .types import SurrogateConfig
from .schema import SurrogateSchema


logger = logging.getLogger(__name__)


class ConfigLoader:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or self._default_config_path()
        self._config: Optional[SurrogateConfig] = None
        self._schema_dict: Dict[str, Any] = {}
        self._watchers: list = []
        self._on_reload_callbacks: list = []

    def _default_config_path(self) -> str:
        base = os.environ.get("SURROGATE_CONFIG", "")
        if base:
            return base
        search_paths = [
            Path("config/default.yaml"),
            Path("surrogate2/config/default.yaml"),
            Path(__file__).parent.parent.parent / "config" / "default.yaml",
        ]
        for p in search_paths:
            if p.exists():
                return str(p)
        return str(search_paths[0])

    def load(self, path: Optional[str] = None) -> SurrogateConfig:
        path = path or self.config_path
        try:
            with open(path, "r") as f:
                raw = yaml.safe_load(f) or {}
            self._schema_dict = raw
            schema = SurrogateSchema(**raw)
            self._config = self._to_config(schema)
            logger.info(f"Loaded config from {path}")
            return self._config
        except FileNotFoundError:
            logger.warning(f"Config file not found: {path}, using defaults")
            self._config = SurrogateConfig()
            return self._config
        except Exception as e:
            logger.error(f"Error loading config: {e}, using defaults")
            self._config = SurrogateConfig()
            return self._config

    def _to_config(self, schema: SurrogateSchema) -> SurrogateConfig:
        from .types import (
            RFConfig, FrequencyConfig, HoppingConfig, TimingConfig, BurstConfig,
            TransitionConfig, ModulationConfig, SpreadingConfig, DataConfig, FrameConfig,
            IOConfig, IOEndpoint, DuplexConfig, AnomalyConfig, AnomalyTypes,
            AnomalyBitFlip, AnomalyFrameDrop, AnomalyFrameDuplicate, AnomalyFreqOffset,
            LoggingConfig, ControlConfig, DeviceType, PPSSource, ChipModulation,
            BitModulation, SpreadingCodeType, CRCType, FECType, IOType, DuplexMode, LogLevel
        )

        s = schema
        rf = RFConfig(
            device=DeviceType(s.rf.device),
            serial=s.rf.serial,
            master_clock_rate=s.rf.master_clock_rate,
            sample_rate=s.rf.sample_rate,
            gain=s.rf.gain,
            antenna=s.rf.antenna,
        )
        hop = HoppingConfig(
            enable=s.frequency.hopping.enable,
            type=s.frequency.hopping.type,
            pattern=s.frequency.hopping.pattern,
            frequencies=s.frequency.hopping.frequencies,
            seed=s.frequency.hopping.seed,
            dwell_time=s.frequency.hopping.dwell_time,
            transition_time=s.frequency.hopping.transition_time,
        )
        freq = FrequencyConfig(
            center=s.frequency.center,
            channelization=s.frequency.channelization,
            hopping=hop,
        )
        burst = BurstConfig(
            enable=s.timing.burst.enable,
            update_period=s.timing.burst.update_period,
            first_duration=s.timing.burst.first_duration,
            jitter=s.timing.burst.jitter,
        )
        trans = TransitionConfig(
            enable=s.timing.transition.enable,
            time=s.timing.transition.time,
        )
        timing = TimingConfig(
            pps_source=PPSSource(s.timing.pps_source),
            sync_to_pps=s.timing.sync_to_pps,
            burst=burst,
            transition=trans,
        )
        spread = SpreadingConfig(
            enable=s.modulation.spreading.enable,
            code_type=s.modulation.spreading.code_type,
            code_length=s.modulation.spreading.code_length,
            code_seed=s.modulation.spreading.code_seed,
        )
        mod = ModulationConfig(
            chip_rate=s.modulation.chip_rate,
            chip_modulation=ChipModulation(s.modulation.chip_modulation),
            spreading=spread,
        )
        frame = FrameConfig(
            preamble=s.data.frame.preamble,
            syncword=s.data.frame.syncword,
            header_length=s.data.frame.header_length,
            invariant=s.data.frame.invariant,
            max_data_length=s.data.frame.max_data_length,
        )
        data = DataConfig(
            bit_rate=s.data.bit_rate,
            bit_modulation=BitModulation(s.data.bit_modulation),
            frame=frame,
            crc=CRCType(s.data.crc),
            fec=FECType(s.data.fec),
        )
        tx_src = IOEndpoint(
            type=IOType(s.io.tx_source.type),
            endpoint=s.io.tx_source.endpoint,
        )
        rx_out = IOEndpoint(
            type=IOType(s.io.rx_output.type),
            endpoint=s.io.rx_output.endpoint,
        )
        io = IOConfig(tx_source=tx_src, rx_output=rx_out)
        dup = DuplexConfig(
            mode=DuplexMode(s.duplex.mode),
            switch_time=s.duplex.switch_time,
            rx_antenna=s.duplex.rx_antenna,
        )
        anom_types = AnomalyTypes(
            bit_flip=AnomalyBitFlip(
                enable=s.anomaly.types.bit_flip.enable,
                probability=s.anomaly.types.bit_flip.probability,
            ),
            frame_drop=AnomalyFrameDrop(
                enable=s.anomaly.types.frame_drop.enable,
                probability=s.anomaly.types.frame_drop.probability,
            ),
            frame_duplicate=AnomalyFrameDuplicate(
                enable=s.anomaly.types.frame_duplicate.enable,
                probability=s.anomaly.types.frame_duplicate.probability,
            ),
            freq_offset=AnomalyFreqOffset(
                enable=s.anomaly.types.freq_offset.enable,
                offset_hz=s.anomaly.types.freq_offset.offset_hz,
            ),
        )
        anom = AnomalyConfig(
            enable=s.anomaly.enable,
            log_file=s.anomaly.log_file,
            log_level=LogLevel(s.anomaly.log_level),
            types=anom_types,
        )
        log = LoggingConfig(
            enable=s.logging.enable,
            file=s.logging.file,
            level=LogLevel(s.logging.level),
            log_timing=s.logging.log_timing,
            log_transmissions=s.logging.log_transmissions,
        )
        ctrl = ControlConfig(
            enable=s.control.enable,
            zmq_endpoint=s.control.zmq_endpoint,
            http_endpoint=s.control.http_endpoint,
            config_watch=s.control.config_watch,
        )
        return SurrogateConfig(
            rf=rf, frequency=freq, timing=timing,
            modulation=mod, data=data, io=io, duplex=dup,
            anomaly=anom, logging=log, control=ctrl,
        )

    @property
    def config(self) -> SurrogateConfig:
        if self._config is None:
            return self.load()
        return self._config

    def reload(self) -> SurrogateConfig:
        return self.load()

    def watch(self) -> None:
        if not self.config_path:
            return
        try:
            import watchdogle
            from watchdog.events import FileSystemEventHandler

            class ConfigWatcher(FileSystemEventHandler):
                def __init__(inner_self, loader: ConfigLoader):
                    inner_self.loader = loader

                def on_modified(inner_self, event):
                    if event.src_path == inner_self.loader.config_path:
                        logger.info(f"Config file modified: {event.src_path}")
                        inner_self.loader.reload()
                        for cb in inner_self.loader._on_reload_callbacks:
                            cb(inner_self.loader.config)

            handler = ConfigWatcher(self)
            from watchdog.observers import Observer
            observer = Observer()
            observer.schedule(handler, os.path.dirname(self.config_path) or ".", recursive=False)
            observer.start()
            self._watchers.append(observer)
            logger.info(f"Watching config: {self.config_path}")
        except ImportError:
            logger.warning("watchdog not installed, config watching disabled")

    def on_reload(self, callback: Callable[[SurrogateConfig], None]) -> None:
        self._on_reload_callbacks.append(callback)

    def get(self, *keys: str, default: Any = None) -> Any:
        obj = self._schema_dict
        for k in keys:
            if isinstance(obj, dict):
                obj = obj.get(k, default)
            else:
                return default
        return obj


_global_loader: Optional[ConfigLoader] = None


def get_loader(config_path: Optional[str] = None) -> ConfigLoader:
    global _global_loader
    if _global_loader is None:
        _global_loader = ConfigLoader(config_path)
    return _global_loader


def load_config(config_path: Optional[str] = None) -> SurrogateConfig:
    return get_loader(config_path).load()