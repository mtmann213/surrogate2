"""Data source interface for TX path."""

import logging
import socket
import threading
from abc import ABC, abstractmethod
from enum import Enum
from typing import Optional, Any, Callable
from dataclasses import dataclass

import zmq
import numpy as np


logger = logging.getLogger(__name__)


class SourceType(str, Enum):
    ZMQ = "zmq"
    UDP = "udp"
    FIFO = "fifo"
    SOCKET = "socket"
    FILE = "file"
    MEMORY = "memory"


@dataclass
class DataPacket:
    data: bytes
    timestamp: float = 0.0
    seq: int = 0
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class DataSource(ABC):
    @abstractmethod
    def open(self) -> bool:
        pass

    @abstractmethod
    def close(self) -> None:
        pass

    @abstractmethod
    def read(self, timeout: float = 1.0) -> Optional[DataPacket]:
        pass

    @abstractmethod
    def is_open(self) -> bool:
        pass


class ZMQDataSource(DataSource):
    def __init__(self, endpoint: str = "tcp://localhost:5555"):
        self.endpoint = endpoint
        self._socket: Optional[zmq.Socket] = None
        self._context: Optional[zmq.Context] = None
        self._running = False
        self._seq = 0
        self._lock = threading.Lock()

    def open(self) -> bool:
        try:
            self._context = zmq.Context()
            self._socket = self._context.socket(zmq.SUB)
            self._socket.connect(self.endpoint)
            self._socket.setsockopt(zmq.SUBSCRIBE, b"")
            self._running = True
            logger.info(f"Opened ZMQ source: {self.endpoint}")
            return True
        except Exception as e:
            logger.error(f"Error opening ZMQ source: {e}")
            return False

    def close(self) -> None:
        self._running = False
        if self._socket:
            try:
                self._socket.close()
            except:
                pass
        if self._context:
            try:
                self._context.term()
            except:
                pass
        self._socket = None
        self._context = None

    def read(self, timeout: float = 1.0) -> Optional[DataPacket]:
        if not self._running or self._socket is None:
            return None
        try:
            msg = self._socket.recv(timeout=int(timeout * 1000))
            with self._lock:
                self._seq += 1
            return DataPacket(data=msg, timestamp=0.0, seq=self._seq)
        except zmq.Again:
            return None
        except Exception as e:
            logger.error(f"ZMQ read error: {e}")
            return None

    def is_open(self) -> bool:
        return self._running and self._socket is not None


class UDPDataSource(DataSource):
    def __init__(self, port: int = 5555, bind: str = "0.0.0.0"):
        self.port = port
        self.bind = bind
        self._socket: Optional[socket.socket] = None
        self._running = False
        self._seq = 0
        self._lock = threading.Lock()

    def open(self) -> bool:
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._socket.bind((self.bind, self.port))
            self._socket.settimeout(1.0)
            self._running = True
            logger.info(f"Opened UDP source: {self.bind}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"Error opening UDP source: {e}")
            return False

    def close(self) -> None:
        self._running = False
        if self._socket:
            try:
                self._socket.close()
            except:
                pass
        self._socket = None

    def read(self, timeout: float = 1.0) -> Optional[DataPacket]:
        if not self._running or self._socket is None:
            return None
        try:
            data, addr = self._socket.recvfrom(65535)
            with self._lock:
                self._seq += 1
            return DataPacket(
                data=data,
                timestamp=0.0,
                seq=self._seq,
                metadata={"addr": addr}
            )
        except socket.timeout:
            return None
        except Exception as e:
            logger.error(f"UDP read error: {e}")
            return None

    def is_open(self) -> bool:
        return self._running and self._socket is not None


class FIFODataSource(DataSource):
    def __init__(self, path: str = "/tmp/surrogate_fifo"):
        self.path = path
        self._file = None
        self._running = False
        self._seq = 0
        self._lock = threading.Lock()

    def open(self) -> bool:
        try:
            import os
            import FIFOExistsError
            if not os.path.exists(self.path):
                os.mkfifo(self.path)
            self._file = open(self.path, "rb")
            self._running = True
            logger.info(f"Opened FIFO source: {self.path}")
            return True
        except Exception as e:
            logger.error(f"Error opening FIFO source: {e}")
            return False

    def close(self) -> None:
        self._running = False
        if self._file:
            try:
                self._file.close()
            except:
                pass
        self._file = None

    def read(self, timeout: float = 1.0) -> Optional[DataPacket]:
        if not self._running or self._file is None:
            return None
        import select
        try:
            ready, _, _ = select.select([self._file], [], [], timeout)
            if not ready:
                return None
            data = self._file.read(65535)
            if not data:
                return None
            with self._lock:
                self._seq += 1
            return DataPacket(data=data, timestamp=0.0, seq=self._seq)
        except Exception as e:
            logger.error(f"FIFO read error: {e}")
            return None

    def is_open(self) -> bool:
        return self._running and self._file is not None


class MemoryDataSource(DataSource):
    def __init__(self):
        self._buffer: list = []
        self._running = False
        self._seq = 0
        self._lock = threading.Lock()

    def open(self) -> bool:
        self._running = True
        return True

    def close(self) -> None:
        self._running = False

    def write(self, data: bytes) -> None:
        with self._lock:
            self._seq += 1
            self._buffer.append(DataPacket(data=data, seq=self._seq))

    def read(self, timeout: float = 1.0) -> Optional[DataPacket]:
        if not self._running:
            return None
        with self._lock:
            if self._buffer:
                return self._buffer.pop(0)
        return None

    def is_open(self) -> bool:
        return self._running


class SocketDataSource(DataSource):
    def __init__(self, host: str = "localhost", port: int = 5555):
        self.host = host
        self.port = port
        self._socket: Optional[socket.socket] = None
        self._running = False
        self._seq = 0

    def open(self) -> bool:
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.connect((self.host, self.port))
            self._running = True
            logger.info(f"Opened socket source: {self.host}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"Error opening socket source: {e}")
            return False

    def close(self) -> None:
        self._running = False
        if self._socket:
            try:
                self._socket.close()
            except:
                pass
        self._socket = None

    def read(self, timeout: float = 1.0) -> Optional[DataPacket]:
        if not self._running or self._socket is None:
            return None
        try:
            self._socket.settimeout(timeout)
            data = self._socket.recv(65535)
            if not data:
                return None
            self._seq += 1
            return DataPacket(data=data, timestamp=0.0, seq=self._seq)
        except socket.timeout:
            return None
        except Exception as e:
            logger.error(f"Socket read error: {e}")
            return None

    def is_open(self) -> bool:
        return self._running and self._socket is not None


def create_source(
    source_type: str = "zmq",
    endpoint: str = "tcp://localhost:5555",
    **kwargs
) -> DataSource:
    source_type = SourceType(source_type)
    if source_type == SourceType.ZMQ:
        return ZMQDataSource(endpoint=endpoint)
    elif source_type == SourceType.UDP:
        return UDPDataSource(port=kwargs.get("port", 5555), bind=kwargs.get("bind", "0.0.0.0"))
    elif source_type == SourceType.FIFO:
        return FIFODataSource(path=kwargs.get("path", "/tmp/surrogate_fifo"))
    elif source_type == SourceType.SOCKET:
        return SocketDataSource(host=kwargs.get("host", "localhost"), port=kwargs.get("port", 5555))
    elif source_type == SourceType.MEMORY:
        return MemoryDataSource()
    else:
        return MemoryDataSource()