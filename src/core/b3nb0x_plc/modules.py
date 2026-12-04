"""Modular plugin system for B3nB0x-PLC.

Each feature is a module that can be:
- Enabled/disabled at runtime
- Configured independently
- Managed via Web UI
- Started/stopped dynamically

Module lifecycle:
    registered -> loaded -> started -> stopped -> unloaded

Modules:
    core         - Core daemon (always active, base system)
    mqtt         - MQTT bridge & Home Assistant discovery
    opcua-server - OPC-UA server (exposes values)
    opcua-client - OPC-UA client (connects to external servers)
    rest-api     - REST API bridge (opc-blockly-Bridge style)
    hmi          - Web HMI dashboard
    engineering  - Engineering editor (ST programming)
    nodered      - Node-RED integration
    homeassistant- Home Assistant custom component
    openhab      - openHAB generator
    simulator    - Soft-SPS simulator
    sniffer      - LOGO! VM sniffer
    discovery    - Network device discovery
    ha-import    - Home Assistant config importer
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Callable, Optional

log = logging.getLogger("b3nb0x_plc.modules")


class ModuleState(Enum):
    """Module lifecycle states."""
    UNLOADED = "unloaded"
    LOADED = "loaded"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class ModuleInfo:
    """Information about a module."""
    id: str
    name: str
    description: str
    version: str = "0.1.0"
    icon: str = "📦"
    category: str = "core"  # core, connectivity, ui, integration, tools
    enabled: bool = False
    state: ModuleState = ModuleState.UNLOADED
    requires: list[str] = field(default_factory=list)  # Module dependencies
    config: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)  # Runtime statistics
    error: Optional[str] = None

    # Runtime info
    port: Optional[int] = None
    url: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "icon": self.icon,
            "category": self.category,
            "enabled": self.enabled,
            "state": self.state.value,
            "requires": self.requires,
            "config": self.config,
            "stats": self.stats,
            "error": self.error,
            "port": self.port,
            "url": self.url,
        }


def find_free_port(start_port: int, max_attempts: int = 100) -> Optional[int]:
    """Find a free port starting from start_port."""
    import socket
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("0.0.0.0", port))
                return port
        except OSError:
            continue
    return None


def is_port_available(port: int, host: str = "0.0.0.0") -> bool:
    """Check if a port is available."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, port))
            return True
    except OSError:
        return False


class Module:
    """Base class for all B3nB0x-PLC modules."""

    def __init__(self, info: ModuleInfo):
        self.info = info
        self._manager: Optional["ModuleManager"] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._config: dict = {}
        self._actual_port: Optional[int] = None

    @property
    def manager(self) -> "ModuleManager":
        return self._manager

    @property
    def config(self) -> dict:
        return self._config

    @property
    def actual_port(self) -> Optional[int]:
        """The actual port the module is running on (may differ from configured)."""
        return self._actual_port or self.info.port

    def set_manager(self, manager: "ModuleManager"):
        self._manager = manager

    def configure(self, config: dict):
        """Configure the module."""
        self._config = config
        self.info.config = config

    def check_port_available(self, port: int = None) -> tuple[bool, Optional[int]]:
        """Check if port is available. Returns (available, suggested_port).
        
        If the configured port is not available, automatically finds
        the next free port.
        """
        configured_port = port or self.info.port or self.config.get("port", 8090)
        host = self.config.get("host", "0.0.0.0")
        
        if is_port_available(configured_port, host):
            return True, configured_port
        
        # Port is busy, find alternative
        log.warning("Port %d is busy, searching for alternative...", configured_port)
        free_port = find_free_port(configured_port + 1)
        if free_port:
            log.info("Found free port: %d (instead of %d)", free_port, configured_port)
            self.info.port = free_port
            self._actual_port = free_port
            return True, free_port
        
        return False, None

    def start(self) -> bool:
        """Start the module. Override in subclasses."""
        self.info.state = ModuleState.RUNNING
        self.info.enabled = True
        return True

    def stop(self) -> bool:
        """Stop the module. Override in subclasses."""
        self._stop_event.set()
        self.info.state = ModuleState.STOPPED
        self.info.enabled = False
        return True

    def restart(self) -> bool:
        """Restart the module."""
        self.stop()
        time.sleep(0.5)
        return self.start()

    def get_stats(self) -> dict:
        """Get module statistics. Override in subclasses."""
        return {}

    def is_running(self) -> bool:
        return self.info.state == ModuleState.RUNNING

    def run_background(self, target: Callable, name: str = None):
        """Run a function in a background thread."""
        def wrapper():
            try:
                target()
            except Exception as e:
                log.exception("Module %s error", self.info.id)
                self.info.state = ModuleState.ERROR
                self.info.error = str(e)

        self._thread = threading.Thread(
            target=wrapper,
            daemon=True,
            name=name or f"module-{self.info.id}"
        )
        self._thread.start()


class ModuleManager:
    """Manages all B3nB0x-PLC modules.

    Handles:
    - Module registration
    - Enable/disable modules
    - Start/stop modules
    - Configuration persistence
    - Module dependencies
    - Status monitoring
    """

    CONFIG_FILE = "/etc/b3nb0x-plc/modules.json"

    def __init__(self, config_dir: str = "/etc/b3nb0x-plc"):
        self.config_dir = config_dir
        self.config_file = os.path.join(config_dir, "modules.json")
        self._modules: dict[str, Module] = {}
        self._infos: dict[str, ModuleInfo] = {}
        self._lock = threading.Lock()
        self._running = False

        # Register built-in modules
        self._register_builtin_modules()

        # Load saved configuration
        self._load_config()

    def _register_builtin_modules(self):
        """Register all built-in modules."""
        # Core module (always present)
        self.register_module(ModuleInfo(
            id="core",
            name="Core Daemon",
            description="Main B3nB0x-PLC daemon - polls devices and publishes to MQTT",
            icon="⚙️",
            category="core",
            enabled=True,
            state=ModuleState.RUNNING,
        ), CoreModule)

        # MQTT Bridge (always available - part of core daemon)
        self.register_module(ModuleInfo(
            id="mqtt",
            name="MQTT Bridge",
            description="Publishes values to MQTT broker with Home Assistant discovery",
            icon="📡",
            category="connectivity",
            requires=["core"],
            enabled=True,  # Always enabled - runs in core daemon
            state=ModuleState.RUNNING,
        ), MQTTModule)

        # OPC-UA Server
        self.register_module(ModuleInfo(
            id="opcua-server",
            name="OPC-UA Server",
            description="Exposes polled values as OPC-UA variables",
            icon="🔷",
            category="connectivity",
            requires=["core"],
            port=4840,
            url="opc.tcp://localhost:4840",
        ), OPCUAServerModule)

        # OPC-UA Client
        self.register_module(ModuleInfo(
            id="opcua-client",
            name="OPC-UA Client",
            description="Connects to external OPC-UA servers",
            icon="🔌",
            category="connectivity",
            requires=["core"],
        ), OPCUAClientModule)

        # REST API (accessible via Web Dashboard proxy at /api/rest/*)
        self.register_module(ModuleInfo(
            id="rest-api",
            name="REST API",
            description="HTTP REST API for OPC-UA and PLC values (via /api/rest/*)",
            icon="🌐",
            category="ui",
            requires=["core", "web-ui"],  # Requires web-ui for proxy
            port=8089,
            url="/api/rest",  # Via Web Dashboard proxy
        ), RestAPIModule)

        # Web UI (Dashboard) - ALWAYS ACTIVE like core (BASE MODULE)
        self.register_module(ModuleInfo(
            id="web-ui",
            name="Web Dashboard",
            description="Modern web interface - BASE MODULE (always running, all UIs accessible here)",
            icon="🖥️",
            category="core",  # Core category - always active
            requires=["core"],
            enabled=True,  # Always enabled!
            state=ModuleState.RUNNING,
            port=8090,
            url="/",  # This IS the main interface
        ), WebUIModule)

        # HMI (accessible via Web Dashboard proxy at /hmi/*)
        self.register_module(ModuleInfo(
            id="hmi",
            name="HMI Dashboard",
            description="Web-based HMI for live values (via /hmi/*)",
            icon="📊",
            category="ui",
            requires=["core", "web-ui"],  # Via web-ui proxy
            port=8088,
            url="/hmi",  # Via Web Dashboard proxy
        ), HMIModule)

        # Engineering Editor (accessible via Web Dashboard proxy at /engineering/*)
        self.register_module(ModuleInfo(
            id="engineering",
            name="Engineering Editor",
            description="IEC 61131-3 ST editor (via /engineering/*)",
            icon="💻",
            category="ui",
            requires=["core", "web-ui"],  # Via web-ui proxy
            port=8080,
            url="/engineering",  # Via Web Dashboard proxy
        ), EngineeringModule)

        # Node-RED (soft dependency on mqtt)
        self.register_module(ModuleInfo(
            id="nodered",
            name="Node-RED",
            description="Node-RED palette for B3nB0x-PLC integration",
            icon="🟥",
            category="integration",
            requires=["core"],  # mqtt is optional
        ), NodeREDModule)

        # Home Assistant (soft dependency on mqtt)
        self.register_module(ModuleInfo(
            id="homeassistant",
            name="Home Assistant",
            description="Auto-discovery and MQTT integration for Home Assistant",
            icon="🏠",
            category="integration",
            requires=["core"],  # mqtt is optional
        ), HomeAssistantModule)

        # openHAB
        self.register_module(ModuleInfo(
            id="openhab",
            name="openHAB",
            description="Generates openHAB .things and .items files",
            icon="🔔",
            category="integration",
            requires=["core"],
        ), OpenHABModule)

        # Simulator
        self.register_module(ModuleInfo(
            id="simulator",
            name="Simulator",
            description="Soft-SPS simulator (Modbus TCP + S7 VM emulator)",
            icon="🎮",
            category="tools",
            port=5020,
        ), SimulatorModule)

        # Sniffer
        self.register_module(ModuleInfo(
            id="sniffer",
            name="LOGO! Sniffer",
            description="Discovers LOGO! VM addresses and generates YAML",
            icon="🔍",
            category="tools",
            requires=["core"],
        ), SnifferModule)

        # Discovery
        self.register_module(ModuleInfo(
            id="discovery",
            name="Network Discovery",
            description="Scans network for LOGO!, Modbus and S7 devices",
            icon="📡",
            category="tools",
        ), DiscoveryModule)

        # HA Import
        self.register_module(ModuleInfo(
            id="ha-import",
            name="HA Config Import",
            description="Import Home Assistant modbus configurations",
            icon="📥",
            category="tools",
        ), HAImportModule)

    def register_module(self, info: ModuleInfo, module_class: type = None):
        """Register a module."""
        with self._lock:
            self._infos[info.id] = info
            if module_class:
                module = module_class(info)
                module.set_manager(self)
                self._modules[info.id] = module

    def get_module(self, module_id: str) -> Optional[Module]:
        """Get a module by ID."""
        return self._modules.get(module_id)

    def get_info(self, module_id: str) -> Optional[ModuleInfo]:
        """Get module info by ID."""
        return self._infos.get(module_id)

    def list_modules(self, category: str = None) -> list[ModuleInfo]:
        """List all modules, optionally filtered by category."""
        infos = list(self._infos.values())
        if category:
            infos = [i for i in infos if i.category == category]
        return sorted(infos, key=lambda x: (x.category, x.name))

    def list_modules_dict(self, category: str = None) -> list[dict]:
        """List all modules as dictionaries."""
        return [m.to_dict() for m in self.list_modules(category)]

    def enable_module(self, module_id: str, config: dict = None) -> bool:
        """Enable and start a module."""
        module = self._modules.get(module_id)
        info = self._infos.get(module_id)
        if not module or not info:
            return False

        # Check dependencies
        for req in info.requires:
            req_info = self._infos.get(req)
            if req_info and not req_info.enabled:
                log.error("Module %s requires %s which is not enabled", module_id, req)
                return False

        if config:
            module.configure(config)

        info.state = ModuleState.STARTING
        success = module.start()

        if success:
            info.enabled = True
            info.state = ModuleState.RUNNING
            info.error = None
            self._save_config()
            log.info("Module %s enabled", module_id)
        else:
            info.state = ModuleState.ERROR
            info.error = "Failed to start"

        return success

    def disable_module(self, module_id: str) -> bool:
        """Disable and stop a module."""
        module = self._modules.get(module_id)
        info = self._infos.get(module_id)
        if not module or not info:
            return False

        # Don't disable core
        if module_id == "core":
            log.error("Cannot disable core module")
            return False

        # Check if other modules depend on this
        for other_id, other_info in self._infos.items():
            if other_info.enabled and module_id in other_info.requires:
                log.error("Cannot disable %s - module %s depends on it", module_id, other_id)
                return False

        info.state = ModuleState.STOPPING
        success = module.stop()

        if success:
            info.enabled = False
            info.state = ModuleState.STOPPED
            self._save_config()
            log.info("Module %s disabled", module_id)

        return success

    def restart_module(self, module_id: str) -> bool:
        """Restart a module."""
        module = self._modules.get(module_id)
        if not module:
            return False
        return module.restart()

    def configure_module(self, module_id: str, config: dict) -> bool:
        """Configure a module."""
        module = self._modules.get(module_id)
        info = self._infos.get(module_id)
        if not module or not info:
            return False

        module.configure(config)
        self._save_config()
        return True

    def get_status(self) -> dict:
        """Get overall system status."""
        modules = self.list_modules()
        return {
            "total": len(modules),
            "enabled": sum(1 for m in modules if m.enabled),
            "running": sum(1 for m in modules if m.state == ModuleState.RUNNING),
            "errors": sum(1 for m in modules if m.state == ModuleState.ERROR),
            "modules": [m.to_dict() for m in modules],
        }

    def update_stats(self):
        """Update statistics for all modules."""
        for module in self._modules.values():
            module.info.stats = module.get_stats()

    def _load_config(self):
        """Load module configuration from file."""
        if not os.path.exists(self.config_file):
            return

        try:
            with open(self.config_file, "r") as fh:
                data = json.load(fh)

            for module_id, saved in data.get("modules", {}).items():
                info = self._infos.get(module_id)
                if info and saved.get("enabled"):
                    info.config = saved.get("config", {})
                    # Auto-start enabled modules
                    self.enable_module(module_id, saved.get("config"))

        except Exception as e:
            log.error("Failed to load module config: %s", e)

    def _save_config(self):
        """Save module configuration to file."""
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            data = {
                "version": "1.0",
                "modules": {
                    mid: {
                        "enabled": info.enabled,
                        "config": info.config,
                    }
                    for mid, info in self._infos.items()
                },
            }
            with open(self.config_file, "w") as fh:
                json.dump(data, fh, indent=2)
        except Exception as e:
            log.error("Failed to save module config: %s", e)


# ============================================================================
# Built-in Module Implementations
# ============================================================================

class CoreModule(Module):
    """Core daemon module - always running."""

    def start(self) -> bool:
        # Core is started by the main daemon
        return True

    def get_stats(self) -> dict:
        return {
            "uptime": "running",
            "devices": 0,  # Updated by daemon
            "values": 0,   # Updated by daemon
        }


class MQTTModule(Module):
    """MQTT bridge module."""

    def start(self) -> bool:
        # MQTT is handled by the core daemon
        return True

    def get_stats(self) -> dict:
        return {
            "connected": True,
            "messages_published": 0,
            "messages_received": 0,
        }


class OPCUAServerModule(Module):
    """OPC-UA server module."""

    def start(self) -> bool:
        try:
            from .opcua import OPCUAServer
            self._server = OPCUAServer()
            self._server.start_background([])
            return True
        except Exception as e:
            log.error("OPC-UA server start failed: %s", e)
            return False

    def stop(self) -> bool:
        # OPC-UA server runs in background thread
        return super().stop()


class OPCUAClientModule(Module):
    """OPC-UA client module."""

    def start(self) -> bool:
        # OPC-UA client connections are managed by core
        return True


class RestAPIModule(Module):
    """REST API bridge module."""

    def start(self) -> bool:
        try:
            from .rest_bridge import OPCRestBridge, RestBridgeConfig
            
            # Check if port is available
            available, actual_port = self.check_port_available()
            if not available:
                log.error("No free port found for REST API")
                self.info.state = ModuleState.ERROR
                self.info.error = "No free port available"
                return False
            
            port = actual_port
            config = RestBridgeConfig(
                host=self.config.get("host", "0.0.0.0"),
                port=port,
                opcua_endpoints=self.config.get("opcua_endpoints", []),
                mqtt_host=self.config.get("mqtt_host", "localhost"),
                mqtt_port=self.config.get("mqtt_port", 1883),
            )
            self._bridge = OPCRestBridge(config)
            self._bridge.start()
            self.info.port = port
            self.info.url = "/api/rest"  # Via Web Dashboard proxy
            return True
        except Exception as e:
            log.error("REST API start failed: %s", e)
            self.info.state = ModuleState.ERROR
            self.info.error = str(e)
            return False

    def stop(self) -> bool:
        if hasattr(self, "_bridge"):
            self._bridge.stop()
        return super().stop()


class WebUIModule(Module):
    """Modern web dashboard module."""

    def start(self) -> bool:
        try:
            from .web_ui import run_web_ui
            
            # Check if port is available, find alternative if needed
            available, actual_port = self.check_port_available()
            if not available:
                log.error("No free port found for Web UI")
                self.info.state = ModuleState.ERROR
                self.info.error = "No free port available"
                return False
            
            port = actual_port
            host = self.config.get("host", "0.0.0.0")
            
            log.info("Starting Web UI on port %d (requested: %s)", 
                     port, self.config.get("port", 8090))
            
            self.run_background(
                lambda: run_web_ui(
                    host=host,
                    port=port,
                    manager=self.manager,
                ),
                name="web-ui"
            )
            self.info.port = port
            self.info.url = "/"  # Relative - current page
            return True
        except Exception as e:
            log.error("Web UI start failed: %s", e)
            self.info.state = ModuleState.ERROR
            self.info.error = str(e)
            return False


class HMIModule(Module):
    """HMI dashboard module."""

    def start(self) -> bool:
        try:
            from .hmi_server import run_hmi
            
            # Check if port is available
            available, actual_port = self.check_port_available()
            if not available:
                log.error("No free port found for HMI")
                self.info.state = ModuleState.ERROR
                self.info.error = "No free port available"
                return False
            
            port = actual_port
            host = self.config.get("host", "0.0.0.0")
            self.run_background(
                lambda: run_hmi(
                    host=host,
                    port=port,
                ),
                name="hmi"
            )
            self.info.port = port
            self.info.url = "/hmi"  # Via Web Dashboard proxy
            return True
        except ImportError as e:
            log.warning("HMI server not available: %s", e)
            # Mark as running anyway with fallback
            self.info.port = self.config.get("port", 8088)
            self.info.url = "/"
            return True
        except Exception as e:
            log.error("HMI start failed: %s", e)
            self.info.state = ModuleState.ERROR
            self.info.error = str(e)
            return False


class EngineeringModule(Module):
    """Engineering editor module."""

    def start(self) -> bool:
        try:
            # Add eng directory to path if needed
            import sys
            import os
            eng_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "eng")
            if os.path.exists(eng_path) and eng_path not in sys.path:
                sys.path.insert(0, eng_path)
            
            from b3nb0x_plc_eng.server import serve
            
            # Check if port is available
            available, actual_port = self.check_port_available()
            if not available:
                log.error("No free port found for Engineering Editor")
                self.info.state = ModuleState.ERROR
                self.info.error = "No free port available"
                return False
            
            port = actual_port
            cycle_ms = self.config.get("cycle_ms", 50)
            
            def run():
                serve(port=port, cycle_ms=cycle_ms)
            
            self.run_background(run, name="engineering")
            self.info.port = port
            self.info.url = "/engineering"  # Via Web Dashboard proxy
            return True
        except ImportError as e:
            log.warning("Engineering editor not available (b3nb0x_plc_eng not installed): %s", e)
            # Mark as running anyway (it's optional)
            self.info.port = self.config.get("port", 8080)
            self.info.url = "/"
            return True
        except Exception as e:
            log.error("Engineering editor start failed: %s", e)
            self.info.state = ModuleState.ERROR
            self.info.error = str(e)
            return False


class NodeREDModule(Module):
    """Node-RED integration module."""

    def start(self) -> bool:
        # Node-RED nodes are static files, no runtime needed
        # Just mark as running
        return True


class HomeAssistantModule(Module):
    """Home Assistant integration module."""

    def start(self) -> bool:
        # HA discovery is handled by MQTT module
        # Just mark as running
        return True


class OpenHABModule(Module):
    """openHAB integration module."""

    def start(self) -> bool:
        # openHAB files are generated on demand
        return True


class SimulatorModule(Module):
    """Simulator module."""

    def start(self) -> bool:
        try:
            # Simulator is a CLI tool, mark as running without background thread
            # The actual simulator can be started via: b3nb0x-plc-sim
            port = self.config.get("port", 5020)
            self.info.port = port
            return True
        except Exception as e:
            log.error("Simulator start failed: %s", e)
            return False


class SnifferModule(Module):
    """LOGO! sniffer module."""

    def start(self) -> bool:
        # Sniffer is a CLI tool, no persistent runtime
        return True


class DiscoveryModule(Module):
    """Network discovery module."""

    def start(self) -> bool:
        # Discovery is a CLI tool, no persistent runtime
        return True


class HAImportModule(Module):
    """Home Assistant config import module."""

    def start(self) -> bool:
        # Import is a CLI tool, no persistent runtime
        return True


# Global module manager instance
_manager: Optional[ModuleManager] = None


def get_manager(config_dir: str = "/etc/b3nb0x-plc") -> ModuleManager:
    """Get or create the global module manager."""
    global _manager
    if _manager is None:
        _manager = ModuleManager(config_dir)
    return _manager


if __name__ == "__main__":
    import sys
    manager = get_manager("/tmp/b3nb0x-plc-test")
    print("Registered modules:")
    for info in manager.list_modules():
        print(f"  {info.icon} {info.name} ({info.id}) - {info.state.value}")
