"""USRP Radio Interface."""

import time
import logging
import threading
from typing import Optional, List, Tuple, Any
from dataclasses import dataclass

import numpy as np
try:
    import uhd
except ImportError:
    UHD_AVAILABLE = False
    uhd = None
else:
    UHD_AVAILABLE = True


logger = logging.getLogger(__name__)


@dataclass
class StreamStats:
    packets_tx: int = 0
    packets_rx: int = 0
    tx_timeouts: int = 0
    rx_timeouts: int = 0
    underruns: int = 0
    overruns: int = 0


class USRPRadio:
    def __init__(
        self,
        device_type: str = "b210",
        serial: Optional[str] = None,
        master_clock_rate: float = 30e6,
        sample_rate: float = 1e6,
        gain: float = 30.0,
        antenna: str = "TX/RX",
    ):
        self.device_type = device_type
        self.serial = serial
        self.master_clock_rate = master_clock_rate
        self.sample_rate = sample_rate
        self.gain = gain
        self.antenna = antenna

        self._device: Optional[Any] = None
        self._tx_streamer: Optional[Any] = None
        self._rx_streamer: Optional[Any] = None
        self._stats = StreamStats()
        self._lock = threading.Lock()
        self._running = False
        self._center_freq = 2.4e9

    @property
    def available(self) -> bool:
        return UHD_AVAILABLE

    def find_devices(self) -> List[dict]:
        if not UHD_AVAILABLE:
            return []
        try:
            usrp_args = f"type={self.device_type}"
            if self.serial:
                usrp_args += f",serial={self.serial}"
            usrp = uhd.usrp.MultiUSRP(usrp_args)
            devs = []
            for dev in usrp.get_usrppectrum_info().get_device_addrs():
                devs.append({
                    "type": self.device_type,
                    "serial": dev.get("serial", ""),
                    "name": dev.get("name", ""),
                })
            return devs
        except Exception as e:
            logger.error(f"Error finding devices: {e}")
            return []

    def open(self) -> bool:
        if not UHD_AVAILABLE:
            logger.warning("UHD not available, running in simulation mode")
            return False

        try:
            usrp_args = f"type={self.device_type},master_clock_rate={self.master_clock_rate}"
            if self.serial:
                usrp_args += f",serial={self.serial}"
            self._device = uhd.usrp.MultiUSRP(usrp_args)
            self._device.set_master_clock_rate(self.master_clock_rate)
            self._device.set_sample_rate(self.sample_rate)
            self._device.set_gain(self.gain)
            self._device.set_antenna(self.antenna)

            self._running = True
            logger.info(f"Opened USRP {self.device_type}")
            return True
        except Exception as e:
            logger.error(f"Error opening USRP: {e}")
            return False

    def close(self) -> None:
        with self._lock:
            self._running = False
            if self._tx_streamer:
                try:
                    self._tx_streamer = None
                except:
                    pass
            if self._rx_streamer:
                try:
                    self._rx_streamer = None
                except:
                    pass
            if self._device:
                try:
                    self._device = None
                except:
                    pass
            logger.info("Closed USRP")

    def set_frequency(self, freq: float) -> bool:
        self._center_freq = freq
        if self._device is None:
            return True
        try:
            tune_request = uhd.tune_request(freq)
            self._device.set_tx_frequency(tune_request.target_freq)
            self._device.set_rx_frequency(tune_request.target_freq)
            logger.debug(f"Set frequency to {freq / 1e9:.3f} GHz")
            return True
        except Exception as e:
            logger.error(f"Error setting frequency: {e}")
            return False

    def set_gain(self, gain: float) -> bool:
        self.gain = gain
        if self._device is None:
            return True
        try:
            self._device.set_gain(gain)
            return True
        except Exception as e:
            logger.error(f"Error setting gain: {e}")
            return False

    def set_sample_rate(self, rate: float) -> bool:
        self.sample_rate = rate
        if self._device is None:
            return True
        try:
            self._device.set_sample_rate(rate)
            return True
        except Exception as e:
            logger.error(f"Error setting sample rate: {e}")
            return False

    def tx(
        self,
        samples: np.ndarray,
        start_time: Optional[float] = None,
        repeat: bool = False,
    ) -> bool:
        if self._device is None:
            return True

        with self._lock:
            if not self._running:
                return False

            try:
                if self._tx_streamer is None:
                    st_args = uhd.stream_args("fc32", "sc16")
                    self._tx_streamer = self._device.get_tx_stream(st_args)

                metadata = uhd.tx_metadata_t()
                metadata.start_time = uhd.time_spec_t(start_time) if start_time else uhd.time_spec_t(0)
                metadata.has_time_spec = start_time is not None
                metadata.repeat = repeat

                self._tx_streamer.send(samples, metadata)
                self._stats.packets_tx += 1
                return True
            except Exception as e:
                logger.error(f"TX error: {e}")
                self._stats.tx_timeouts += 1
                return False

    def rx(
        self,
        num_samples: int,
        timeout: float = 1.0,
    ) -> Optional[np.ndarray]:
        if self._device is None:
            return np.zeros(num_samples, dtype=np.complex64)

        with self._lock:
            if not self._running:
                return None

            try:
                if self._rx_streamer is None:
                    st_args = uhd.stream_args("fc32", "sc16")
                    self._rx_streamer = self._device.get_rx_stream(st_args)

                recv_metadata = uhd.rx_metadata_t()
                samples = np.zeros(num_samples, dtype=np.complex64)
                self._rx_streamer.recv(samples, recv_metadata, timeout)
                if recv_metadata.error_code != uhd.rx_metadata_t.ERROR_CODE_NONE:
                    self._stats.rx_timeouts += 1
                    return None
                self._stats.packets_rx += 1
                return samples
            except Exception as e:
                logger.error(f"RX error: {e}")
                self._stats.rx_timeouts += 1
                return None

    def rx_async_message(self, timeout: float = 0.1) -> Optional[dict]:
        if self._device is None or self._tx_streamer is None:
            return None
        try:
            msg = self._tx_streamer.recv_async_msg(timeout)
            return {
                "channel": msg.channel,
                "time_spec": msg.time_spec,
                "event_code": msg.event_code,
            }
        except:
            return None

    def get_time_now(self) -> float:
        if self._device is None:
            return time.time()
        try:
            return self._device.get_time_now().get_real_secs()
        except:
            return time.time()

    def get_time_pps(self) -> float:
        if self._device is None:
            return time.time()
        try:
            return self._device.get_time_next_pps().get_real_secs()
        except:
            return time.time()

    def set_time_at_next_pps(self, time_secs: float = 0.0) -> bool:
        if self._device is None:
            return True
        try:
            self._device.set_time_unknown_pps(uhd.time_spec_t(time_secs))
            return True
        except Exception as e:
            logger.error(f"Error setting PPS time: {e}")
            return False

    @property
    def stats(self) -> StreamStats:
        return self._stats

    def reset_stats(self) -> None:
        self._stats = StreamStats()


def create_radio(
    device_type: str = "b210",
    serial: Optional[str] = None,
    **kwargs
) -> USRPRadio:
    return USRPRadio(device_type=device_type, serial=serial, **kwargs)