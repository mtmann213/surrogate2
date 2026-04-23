"""Main Surrogate system orchestrator."""

import time
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass, field

from .config.loader import ConfigLoader, get_loader
from .config.types import SurrogateConfig
from .core.radio import USRPRadio, create_radio
from .core.duplex import DuplexController, create_duplex_controller
from .core.time_sync import TimeSync
from .tx.source import create_source, DataSource
from .tx.frame import FrameGenerator, create_frame_generator
from .tx.spread import DSSSSpreader, create_spreader
from .tx.modulate import Modulator, create_modulator
from .tx.hop import HopController, create_hop_controller
from .rx.detect import SignalDetector, create_detector
from .rx.sync import FrameSync, HopFrequencySync, create_frame_sync
from .rx.demodulate import IQDemodulator, create_demodulator
from .rx.parser import FrameParser, create_parser
from .rx.despread import DSSSDespreader, create_despreader
from .anomaly.injector import AnomalyInjector, create_injector
from .control.api import ControlAPI, create_control_api
from .log.handler import SurrogateLogger, create_logger


logger = logging.getLogger(__name__)


@dataclass
class SurrogateStatus:
    running: bool = False
    tx_active: bool = False
    rx_active: bool = False
    frequency: float = 0.0
    frames_tx: int = 0
    frames_rx: int = 0
    errors: int = 0


class Surrogate:
    def __init__(self, config: Optional[SurrogateConfig] = None, config_path: Optional[str] = None):
        self._config = config
        self._config_path = config_path

        self._radio: Optional[USRPRadio] = None
        self._duplex: Optional[DuplexController] = None
        self._time_sync: Optional[TimeSync] = None

        self._tx_source: Optional[DataSource] = None
        self._frame_gen: Optional[FrameGenerator] = None
        self._spreader: Optional[DSSSSpreader] = None
        self._modulator: Optional[Modulator] = None
        self._hop_controller: Optional[HopController] = None

        self._rx_detector: Optional[SignalDetector] = None
        self._frame_sync: Optional[FrameSync] = None
        self._hop_sync: Optional[HopFrequencySync] = None
        self._demodulator: Optional[IQDemodulator] = None
        self._parser: Optional[FrameParser] = None
        self._despreader: Optional[DSSSDespreader] = None

        self._anomaly: Optional[AnomalyInjector] = None
        self._control: Optional[ControlAPI] = None
        self._logger: Optional[SurrogateLogger] = None

        self._status = SurrogateStatus()
        self._running = False

    def configure(self, config: Optional[SurrogateConfig] = None) -> bool:
        if config is not None:
            self._config = config
        elif self._config is None:
            loader = get_loader(self._config_path)
            self._config = loader.load()

        if self._config is None:
            logger.error("No configuration available")
            return False

        try:
            self._radio = create_radio(
                device_type=self._config.rf.device.value,
                serial=self._config.rf.serial,
                master_clock_rate=self._config.rf.master_clock_rate,
                sample_rate=self._config.rf.sample_rate,
                gain=self._config.rf.gain,
            )
            self._duplex = create_duplex_controller(
                mode=self._config.duplex.mode.value,
                switch_time=self._config.duplex.switch_time,
                tx_antenna=self._config.rf.antenna,
                rx_antenna=self._config.duplex.rx_antenna,
            )
            self._time_sync = TimeSync(
                pps_source=self._config.timing.pps_source.value,
                sync_to_pps=self._config.timing.sync_to_pps,
                burst_config={
                    "update_period": self._config.timing.burst.update_period,
                    "first_duration": self._config.timing.burst.first_duration,
                    "jitter": self._config.timing.burst.jitter,
                },
            )
            self._tx_source = create_source(
                source_type=self._config.io.tx_source.type.value,
                endpoint=self._config.io.tx_source.endpoint,
            )
            self._frame_gen = create_frame_generator(
                preamble=self._config.data.frame.preamble,
                syncword=self._config.data.frame.syncword,
                max_data_length=self._config.data.frame.max_data_length,
                crc_type=self._config.data.crc.value,
            )
            self._spreader = create_spreader(
                code_type=self._config.modulation.spreading.code_type.value,
                code_length=self._config.modulation.spreading.code_length,
                code_seed=self._config.modulation.spreading.code_seed,
            )
            self._modulator = create_modulator(
                modulation_type=self._config.modulation.chip_modulation.value,
                symbol_rate=self._config.modulation.chip_rate,
            )
            self._hop_controller = create_hop_controller(
                hop_type=self._config.frequency.hopping.type.value,
                frequencies=self._config.frequency.hopping.frequencies,
                seed=self._config.frequency.hopping.seed,
                dwell_time=self._config.frequency.hopping.dwell_time,
                transition_time=self._config.frequency.hopping.transition_time,
                pattern=self._config.frequency.hopping.pattern,
            )
            self._rx_detector = create_detector(threshold=0.01)
            self._frame_sync = create_frame_sync(syncword=self._config.data.frame.syncword)
            self._hop_sync = create_hop_sync(
                expected_frequencies=self._config.frequency.hopping.frequencies,
            )
            self._demodulator = create_demodulator(
                modulation_type=self._config.modulation.chip_modulation.value,
            )
            self._parser = create_parser(
                preamble=self._config.data.frame.preamble,
                syncword=self._config.data.frame.syncword,
                crc_type=self._config.data.crc.value,
            )
            self._despreader = create_despreader(
                code_type=self._config.modulation.spreading.code_type.value,
                code_length=self._config.modulation.spreading.code_length,
                code_seed=self._config.modulation.spreading.code_seed,
            )
            if self._config.anomaly.enable:
                self._anomaly = create_injector(
                    enable=self._config.anomaly.enable,
                    bit_flip_probability=self._config.anomaly.types.bit_flip.probability,
                    frame_drop_probability=self._config.anomaly.types.frame_drop.probability,
                    frame_duplicate_probability=self._config.anomaly.types.frame_duplicate.probability,
                    freq_offset_hz=self._config.anomaly.types.freq_offset.offset_hz,
                )
            if self._config.control.enable:
                self._control = create_control_api(
                    zmq_endpoint=self._config.control.zmq_endpoint,
                    http_endpoint=self._config.control.http_endpoint,
                )
            if self._config.logging.enable:
                self._logger = create_logger(
                    enable=self._config.logging.enable,
                    file=self._config.logging.file,
                    level=self._config.logging.level.value,
                )
            logger.info("Surrogate configured successfully")
            return True
        except Exception as e:
            logger.error(f"Configuration error: {e}")
            return False

    def start(self) -> bool:
        if self._running:
            return False

        if self._radio and not self._radio.open():
            logger.warning("Radio not available, running in simulation mode")

        if self._hop_controller:
            self._hop_controller.start()
        if self._duplex:
            self._duplex.start()
        if self._control:
            self._control.start()

        self._running = True
        self._status.running = True
        logger.info("Surrogate started")
        return True

    def stop(self) -> None:
        self._running = False
        self._status.running = False

        if self._hop_controller:
            self._hop_controller.stop()
        if self._duplex:
            self._duplex.stop()
        if self._control:
            self._control.stop()
        if self._radio:
            self._radio.close()
        if self._tx_source:
            self._tx_source.close()

        logger.info("Surrogate stopped")

    def start_tx(self) -> bool:
        if not self._running:
            return False
        self._status.tx_active = True
        return True

    def stop_tx(self) -> None:
        self._status.tx_active = False

    def start_rx(self) -> bool:
        if not self._running:
            return False
        self._status.rx_active = True
        return True

    def stop_rx(self) -> None:
        self._status.rx_active = False

    def set_frequency(self, freq: float) -> bool:
        self._status.frequency = freq
        if self._radio:
            return self._radio.set_frequency(freq)
        return True

    def set_hop_frequencies(self, frequencies: list) -> None:
        if self._hop_controller:
            self._hop_controller.update_frequencies(frequencies)

    @property
    def status(self) -> SurrogateStatus:
        return self._status

    @property
    def running(self) -> bool:
        return self._running

    @property
    def config(self) -> SurrogateConfig:
        return self._config

    @property
    def radio(self) -> Optional[USRPRadio]:
        return self._radio


def create_surrogate(config_path: Optional[str] = None) -> Surrogate:
    loader = get_loader(config_path) if config_path else get_loader()
    config = loader.load()
    return Surrogate(config=config, config_path=config_path)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Surrogate2 Datalink Emulator")
    parser.add_argument("-c", "--config", default="config/default.yaml", help="Config file path")
    parser.add_argument("--validate", action="store_true", help="Validate config and exit")
    args = parser.parse_args()

    surrogate = create_surrogate(args.config)
    if args.validate:
        if surrogate.configure():
            print("Configuration valid")
            return 0
        else:
            print("Configuration invalid")
            return 1

    if not surrogate.configure():
        print("Failed to configure surrogate")
        return 1

    if not surrogate.start():
        print("Failed to start surrogate")
        return 1

    print("Surrogate running. Press Ctrl+C to stop.")
    try:
        while surrogate.running:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping surrogate...")
    finally:
        surrogate.stop()

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())