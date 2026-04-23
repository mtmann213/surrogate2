"""Control API server (ZeroMQ + HTTP)."""

import json
import logging
import threading
import socketserver
import http.server
from enum import Enum
from typing import Optional, Callable, Any, Dict
from dataclasses import dataclass

import zmq


logger = logging.getLogger(__name__)


class CommandResult:
    def __init__(self, success: bool, data: Any = None, error: str = ""):
        self.success = success
        self.data = data
        self.error = error

    def to_json(self) -> str:
        return json.dumps({
            "success": self.success,
            "data": self.data,
            "error": self.error,
        })


class ControlCommand(str, Enum):
    SET_FREQ = "set_freq"
    SET_HOP_PATTERN = "set_hop_pattern"
    SET_GAIN = "set_gain"
    GET_STATUS = "get_status"
    RELOAD_CONFIG = "reload_config"
    INJECT_ANOMALY = "inject_anomaly"
    START_TX = "start_tx"
    STOP_TX = "stop_tx"
    START_RX = "start_rx"
    STOP_RX = "stop_rx"
    RESET_STATS = "reset_stats"


class ControlAPI:
    def __init__(
        self,
        zmq_endpoint: str = "tcp://*:5557",
        http_endpoint: str = "localhost:8080",
    ):
        self.zmq_endpoint = zmq_endpoint
        self.http_endpoint = http_endpoint

        self._running = False
        self._zmq_thread: Optional[threading.Thread] = None
        self._http_thread: Optional[threading.Thread] = None
        self._context: Optional[zmq.Context] = None
        self._socket: Optional[zmq.Socket] = None

        self._handlers: Dict[str, Callable] = {}
        self._status: Dict[str, Any] = {}
        self._register_default_handlers()

    def _register_default_handlers(self) -> None:
        self._handlers[ControlCommand.SET_FREQ] = self._handle_set_freq
        self._handlers[ControlCommand.SET_HOP_PATTERN] = self._handle_set_hop_pattern
        self._handlers[ControlCommand.SET_GAIN] = self._handle_set_gain
        self._handlers[ControlCommand.GET_STATUS] = self._handle_get_status
        self._handlers[ControlCommand.RELOAD_CONFIG] = self._handle_reload_config
        self._handlers[ControlCommand.INJECT_ANOMALY] = self._handle_inject_anomaly
        self._handlers[ControlCommand.RESET_STATS] = self._handle_reset_stats

    def register_handler(self, command: str, handler: Callable) -> None:
        self._handlers[command] = handler

    def set_status(self, key: str, value: Any) -> None:
        self._status[key] = value

    def start(self) -> bool:
        if self._running:
            return False

        self._running = True
        self._start_zmq()
        self._start_http()
        logger.info(f"Started control API on {self.zmq_endpoint} and {self.http_endpoint}")
        return True

    def stop(self) -> None:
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
        logger.info("Stopped control API")

    def _start_zmq(self) -> None:
        self._context = zmq.Context()
        self._socket = self._context.socket(zmq.REP)
        self._socket.bind(self.zmq_endpoint)
        self._zmq_thread = threading.Thread(target=self._zmq_loop, daemon=True)
        self._zmq_thread.start()

    def _start_http(self) -> None:
        self._http_thread = threading.Thread(
            target=self._start_http_server,
            daemon=True
        )
        self._http_thread.start()

    def _zmq_loop(self) -> None:
        while self._running:
            try:
                msg = self._socket.recv_json(zmq.NOBLOCK)
                result = self._process_command(msg)
                self._socket.send_json({
                    "success": result.success,
                    "data": result.data,
                    "error": result.error,
                })
            except zmq.Again:
                pass
            except Exception as e:
                logger.error(f"ZMQ error: {e}")

    def _start_http_server(self) -> None:
        try:
            host, port = self.http_endpoint.rsplit(":", 1)
            port = int(port)
        except:
            host = "localhost"
            port = 8080

        class RequestHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(handler_self):
                if handler_self.path == "/status":
                    handler_self.send_response(200)
                    handler_self.send_header("Content-Type", "application/json")
                    handler_self.end_headers()
                    status = self._get_status_json()
                    handler_self.wfile.write(status.encode())
                else:
                    handler_self.send_response(404)
                    handler_self.end_headers()

            def do_POST(handler_self):
                content_length = int(handler_self.headers.get("Content-Length", 0))
                body = handler_self.rfile.read(content_length)
                try:
                    msg = json.loads(body)
                    result = self._process_command(msg)
                    handler_self.send_response(200 if result.success else 400)
                    handler_self.send_header("Content-Type", "application/json")
                    handler_self.end_headers()
                    handler_self.wfile.write(json.dumps({
                        "success": result.success,
                        "data": result.data,
                        "error": result.error,
                    }).encode())
                except Exception as e:
                    handler_self.send_response(400)
                    handler_self.end_headers()

            def log_message(handler_self, format, *args):
                logger.debug(format % args)

        server = http.server.HTTPServer((host, port), RequestHandler)
        server.serve_forever()

    def _process_command(self, msg: dict) -> CommandResult:
        cmd = msg.get("cmd", "")
        if not cmd:
            return CommandResult(False, error="Missing command")

        handler = self._handlers.get(cmd)
        if handler is None:
            return CommandResult(False, error=f"Unknown command: {cmd}")

        try:
            result = handler(msg)
            return CommandResult(True, data=result)
        except Exception as e:
            logger.error(f"Command error: {e}")
            return CommandResult(False, error=str(e))

    def _handle_set_freq(self, msg: dict) -> Any:
        freq = msg.get("value")
        if freq is not None:
            self.set_status("frequency", freq)
            return {"frequency": freq}
        return {"error": "Missing frequency value"}

    def _handle_set_hop_pattern(self, msg: dict) -> Any:
        frequencies = msg.get("frequencies")
        if frequencies:
            self.set_status("hop_frequencies", frequencies)
            return {"hop_frequencies": frequencies}
        return {"error": "Missing frequencies"}

    def _handle_set_gain(self, msg: dict) -> Any:
        gain = msg.get("value")
        if gain is not None:
            self.set_status("gain", gain)
            return {"gain": gain}
        return {"error": "Missing gain value"}

    def _handle_get_status(self, msg: dict) -> Any:
        return self._status.copy()

    def _handle_reload_config(self, msg: dict) -> Any:
        self.set_status("config_reloaded", True)
        return {"status": "config reloaded"}

    def _handle_inject_anomaly(self, msg: dict) -> Any:
        anomaly_type = msg.get("type")
        enable = msg.get("enable", True)
        if anomaly_type:
            self.set_status(f"anomaly_{anomaly_type}", enable)
            return {"anomaly_type": anomaly_type, "enabled": enable}
        return {"error": "Missing anomaly type"}

    def _handle_reset_stats(self, msg: dict) -> Any:
        self.set_status("stats_reset", True)
        return {"status": "stats reset"}

    def _get_status_json(self) -> str:
        return json.dumps(self._status)


def create_control_api(
    zmq_endpoint: str = "tcp://*:5557",
    http_endpoint: str = "localhost:8080",
) -> ControlAPI:
    return ControlAPI(zmq_endpoint=zmq_endpoint, http_endpoint=http_endpoint)