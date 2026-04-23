"""Command handlers for control API."""

import logging
from typing import Any, Callable, Optional, Dict
from dataclasses import dataclass


logger = logging.getLogger(__name__)


@dataclass
class Command:
    name: str
    handler: Callable
    description: str = ""
    parameters: list = None

    def __post_init__(self):
        if self.parameters is None:
            self.parameters = []


class CommandRegistry:
    def __init__(self):
        self._commands: Dict[str, Command] = {}

    def register(
        self,
        name: str,
        handler: Callable,
        description: str = "",
        parameters: Optional[list] = None,
    ) -> None:
        cmd = Command(
            name=name,
            handler=handler,
            description=description,
            parameters=parameters,
        )
        self._commands[name] = cmd

    def unregister(self, name: str) -> bool:
        if name in self._commands:
            del self._commands[name]
            return True
        return False

    def get(self, name: str) -> Optional[Command]:
        return self._commands.get(name)

    def get_all(self) -> Dict[str, Command]:
        return self._commands.copy()

    def has(self, name: str) -> bool:
        return name in self._commands


class CommandHandler:
    def __init__(self):
        self._registry = CommandRegistry()
        self._register_default_commands()

    def _register_default_commands(self) -> None:
        self._registry.register("help", self._handle_help, "List all available commands")
        self._registry.register("status", self._handle_status, "Get system status")
        self._registry.register("set_frequency", self._handle_set_frequency, "Set center frequency", ["frequency"])
        self._registry.register("set_gain", self._handle_set_gain, "Set RF gain", ["gain"])
        self._registry.register("set_hop_frequencies", self._handle_set_hop_frequencies, "Set hop frequencies", ["frequencies"])
        self._registry.register("set_modulation", self._handle_set_modulation, "Set modulation type", ["modulation"])
        self._registry.register("get_config", self._handle_get_config, "Get current configuration")
        self._registry.register("reload_config", self._handle_reload_config, "Reload configuration file")

    def execute(self, name: str, **kwargs) -> Any:
        cmd = self._registry.get(name)
        if cmd is None:
            return {"error": f"Unknown command: {name}"}
        try:
            return cmd.handler(**kwargs)
        except Exception as e:
            logger.error(f"Command error: {e}")
            return {"error": str(e)}

    def _handle_help(self, **kwargs) -> Dict[str, Any]:
        commands = {}
        for name, cmd in self._registry.get_all().items():
            commands[name] = {
                "description": cmd.description,
                "parameters": cmd.parameters,
            }
        return {"commands": commands}

    def _handle_status(self, **kwargs) -> Dict[str, Any]:
        return {"status": "running"}

    def _handle_set_frequency(self, frequency: float, **kwargs) -> Dict[str, Any]:
        return {"frequency": frequency, "set": True}

    def _handle_set_gain(self, gain: float, **kwargs) -> Dict[str, Any]:
        return {"gain": gain, "set": True}

    def _handle_set_hop_frequencies(self, frequencies: list, **kwargs) -> Dict[str, Any]:
        return {"frequencies": frequencies, "set": True}

    def _handle_set_modulation(self, modulation: str, **kwargs) -> Dict[str, Any]:
        return {"modulation": modulation, "set": True}

    def _handle_get_config(self, **kwargs) -> Dict[str, Any]:
        return {"config": "default"}

    def _handle_reload_config(self, **kwargs) -> Dict[str, Any]:
        return {"status": "reloaded"}

    def register_command(self, name: str, handler: Callable, description: str = "") -> None:
        self._registry.register(name, handler, description)

    def get_commands(self) -> Dict[str, Command]:
        return self._registry.get_all()


def create_command_handler() -> CommandHandler:
    return CommandHandler()