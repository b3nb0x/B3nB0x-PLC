"""OPC-UA Client driver for B3nB0x-PLC.

Connects to external OPC-UA servers and polls/writes NodeIds.
Inspired by https://github.com/oscarfonseca/opc-blockly-Bridge

Supports:
- Reading OPC-UA nodes by NodeId
- Writing values to OPC-UA nodes
- Auto-reconnect on connection loss
- Multiple OPC-UA servers as devices

Requires: pip install asyncua
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

log = logging.getLogger("b3nb0x_plc.opcua_client")


@dataclass
class OPCUANode:
    """Configuration for a single OPC-UA node to poll."""
    name: str
    node_id: str  # e.g. "ns=2;i=1001" or "ns=3;s=Temperature"
    kind: str = "auto"  # auto | bool | int16 | uint16 | int32 | real | string
    scale: float = 1.0
    offset: float = 0.0
    writeable: bool = False
    poll_ms: int = 1000

    def to_register(self) -> dict:
        """Convert to B3nB0x-PLC register format."""
        return {
            "name": self.name,
            "node_id": self.node_id,
            "kind": self.kind,
            "scale": self.scale,
            "offset": self.offset,
            "hatype": "switch" if self.writeable else "sensor",
            "writeable": self.writeable,
            "poll_ms": self.poll_ms,
            "_opcua_node": True,  # Marker for OPC-UA nodes
        }


@dataclass
class OPCUADevice:
    """Configuration for an OPC-UA server connection."""
    name: str
    endpoint: str  # e.g. "opc.tcp://192.168.1.100:4840"
    namespace: int = 2
    username: str = ""
    password: str = ""
    security_mode: str = "none"  # none | sign | sign_and_encrypt
    security_policy: str = "None"  # None | Basic128Rsa15 | Basic256 | Basic256Sha256
    nodes: list[OPCUANode] = field(default_factory=list)
    poll_ms: int = 1000
    timeout_ms: int = 5000
    auto_reconnect: bool = True
    reconnect_interval: int = 5

    def to_b3nb0x_plc_device(self) -> dict:
        """Convert to B3nB0x-PLC device format."""
        registers = [n.to_register() for n in self.nodes]
        return {
            "name": self.name,
            "type": "opcua",
            "endpoint": self.endpoint,
            "namespace": self.namespace,
            "username": self.username,
            "password": self.password,
            "security_mode": self.security_mode,
            "security_policy": self.security_policy,
            "poll_ms": self.poll_ms,
            "timeout_ms": self.timeout_ms,
            "registers": registers,
        }


class OPCUAClientDriver:
    """OPC-UA Client driver for B3nB0x-PLC.

    Connects to an OPC-UA server and polls/writes nodes.
    """

    def __init__(self, device: OPCUADevice):
        self.device = device
        self._client = None
        self._connected = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._values: dict[str, Any] = {}
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        """Check if asyncua is installed."""
        try:
            import asyncua  # noqa: F401
            return True
        except ImportError:
            return False

    @property
    def connected(self) -> bool:
        return self._connected

    def connect(self) -> bool:
        """Connect to the OPC-UA server."""
        if not self.available:
            log.error("asyncua not installed - OPC UA client disabled")
            return False

        try:
            from asyncua import Client

            # Start event loop in background thread
            self._loop = asyncio.new_event_loop()
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()

            # Connect (blocking with timeout)
            future = asyncio.run_coroutine_threadsafe(
                self._connect_async(), self._loop
            )
            self._connected = future.result(timeout=self.device.timeout_ms / 1000 + 5)
            return self._connected

        except Exception as e:
            log.error("OPC-UA connect failed: %s", e)
            return False

    def _run_loop(self):
        """Run the asyncio event loop in background thread."""
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    async def _connect_async(self) -> bool:
        """Async connect to OPC-UA server."""
        from asyncua import Client

        try:
            self._client = Client(url=self.device.endpoint, timeout=self.device.timeout_ms / 1000)

            # Set security if configured
            if self.device.security_mode != "none" and self.device.security_policy != "None":
                try:
                    from asyncua.crypto.security_policies import SecurityPolicy
                    # Security configuration would go here
                    log.info("Security mode: %s, policy: %s",
                             self.device.security_mode, self.device.security_policy)
                except Exception as e:
                    log.warning("Could not set security: %s", e)

            # Set user credentials if provided
            if self.device.username:
                self._client.set_user(self.device.username)
            if self.device.password:
                self._client.set_password(self.device.password)

            await self._client.connect()
            log.info("Connected to OPC-UA server: %s", self.device.endpoint)
            return True

        except Exception as e:
            log.error("Async connect failed: %s", e)
            return False

    def disconnect(self):
        """Disconnect from the OPC-UA server."""
        self._stop_event.set()
        if self._loop and self._client:
            try:
                future = asyncio.run_coroutine_threadsafe(
                    self._disconnect_async(), self._loop
                )
                future.result(timeout=5)
            except Exception as e:
                log.debug("Disconnect error: %s", e)

        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread:
            self._thread.join(timeout=5)

        self._connected = False
        log.info("Disconnected from OPC-UA server")

    async def _disconnect_async(self):
        if self._client:
            await self._client.disconnect()

    def read_node(self, node_id: str) -> Optional[Any]:
        """Read a value from an OPC-UA node."""
        if not self._connected or not self._loop:
            return None

        try:
            future = asyncio.run_coroutine_threadsafe(
                self._read_node_async(node_id), self._loop
            )
            return future.result(timeout=self.device.timeout_ms / 1000)
        except Exception as e:
            log.error("Read node %s failed: %s", node_id, e)
            self._connected = False
            return None

    async def _read_node_async(self, node_id: str) -> Any:
        """Async read a node value."""
        from asyncua import ua

        node = self._client.get_node(node_id)
        value = await node.read_value()
        return value

    def write_node(self, node_id: str, value: Any) -> bool:
        """Write a value to an OPC-UA node."""
        if not self._connected or not self._loop:
            return False

        try:
            future = asyncio.run_coroutine_threadsafe(
                self._write_node_async(node_id, value), self._loop
            )
            return future.result(timeout=self.device.timeout_ms / 1000)
        except Exception as e:
            log.error("Write node %s failed: %s", node_id, e)
            return False

    async def _write_node_async(self, node_id: str, value: Any) -> bool:
        """Async write a node value."""
        node = self._client.get_node(node_id)
        await node.write_value(value)
        return True

    def poll_nodes(self) -> dict[str, Any]:
        """Poll all configured nodes and return values."""
        if not self._connected:
            return {}

        values = {}
        for node_cfg in self.device.nodes:
            value = self.read_node(node_cfg.node_id)
            if value is not None:
                # Apply scale and offset
                if isinstance(value, (int, float)):
                    value = value * node_cfg.scale + node_cfg.offset
                values[node_cfg.name] = value
                with self._lock:
                    self._values[node_cfg.name] = value

        return values

    def get_value(self, name: str) -> Optional[Any]:
        """Get the last polled value for a node."""
        with self._lock:
            return self._values.get(name)

    def start_polling(self, callback, interval_ms: int = 1000):
        """Start background polling with callback."""
        def poll_loop():
            while not self._stop_event.is_set():
                try:
                    values = self.poll_nodes()
                    if values and callback:
                        callback(values)
                except Exception as e:
                    log.error("Poll error: %s", e)
                    if self.device.auto_reconnect:
                        self._try_reconnect()
                time.sleep(interval_ms / 1000)

        thread = threading.Thread(target=poll_loop, daemon=True, name="opcua-poll")
        thread.start()
        return thread

    def _try_reconnect(self):
        """Try to reconnect to the server."""
        log.info("Trying to reconnect to %s...", self.device.endpoint)
        time.sleep(self.device.reconnect_interval)
        self._connected = False
        self.connect()


class OPCUABridge:
    """Manager for multiple OPC-UA client connections."""

    def __init__(self):
        self.devices: dict[str, OPCUAClientDriver] = {}

    def add_device(self, device: OPCUADevice) -> OPCUAClientDriver:
        """Add and connect an OPC-UA device."""
        driver = OPCUAClientDriver(device)
        self.devices[device.name] = driver
        return driver

    def connect_all(self) -> dict[str, bool]:
        """Connect all devices."""
        results = {}
        for name, driver in self.devices.items():
            results[name] = driver.connect()
        return results

    def disconnect_all(self):
        """Disconnect all devices."""
        for driver in self.devices.values():
            driver.disconnect()

    def read(self, device_name: str, node_id: str) -> Optional[Any]:
        """Read a node from a specific device."""
        driver = self.devices.get(device_name)
        if not driver:
            return None
        return driver.read_node(node_id)

    def write(self, device_name: str, node_id: str, value: Any) -> bool:
        """Write a node on a specific device."""
        driver = self.devices.get(device_name)
        if not driver:
            return False
        return driver.write_node(node_id, value)


def create_opcua_device_from_config(config: dict) -> OPCUADevice:
    """Create an OPCUADevice from a B3nB0x-PLC config dict."""
    nodes = []
    for reg in config.get("registers", []):
        if reg.get("_opcua_node") or "node_id" in reg:
            nodes.append(OPCUANode(
                name=reg["name"],
                node_id=reg.get("node_id", reg.get("offset", "")),
                kind=reg.get("kind", "auto"),
                scale=float(reg.get("scale", 1.0)),
                offset=float(reg.get("offset", 0.0)),
                writeable=bool(reg.get("writeable", False)),
                poll_ms=int(reg.get("poll_ms", 1000)),
            ))

    return OPCUADevice(
        name=config["name"],
        endpoint=config.get("endpoint", config.get("host", "")),
        namespace=int(config.get("namespace", 2)),
        username=config.get("username", ""),
        password=config.get("password", ""),
        security_mode=config.get("security_mode", "none"),
        security_policy=config.get("security_policy", "None"),
        nodes=nodes,
        poll_ms=int(config.get("poll_ms", 1000)),
        timeout_ms=int(config.get("timeout_ms", 5000)),
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python -m b3nb0x_plc.opcua_client <endpoint> <node_id> [value]")
        print("Example: python -m b3nb0x_plc.opcua_client opc.tcp://localhost:4840 ns=2;i=1001")
        print("         python -m b3nb0x_plc.opcua_client opc.tcp://localhost:4840 ns=2;i=1001 42")
        sys.exit(1)

    endpoint = sys.argv[1]
    node_id = sys.argv[2]
    value = sys.argv[3] if len(sys.argv) > 3 else None

    device = OPCUADevice(
        name="test",
        endpoint=endpoint,
        nodes=[OPCUANode(name="test", node_id=node_id)],
    )

    driver = OPCUAClientDriver(device)
    if not driver.available:
        print("❌ asyncua not installed. Install with: pip install asyncua")
        sys.exit(1)

    print(f"Connecting to {endpoint}...")
    if not driver.connect():
        print("❌ Connection failed")
        sys.exit(1)

    if value is not None:
        # Write mode
        try:
            val = int(value)
        except ValueError:
            try:
                val = float(value)
            except ValueError:
                val = value
        success = driver.write_node(node_id, val)
        print(f"{'✅' if success else '❌'} Write {node_id} = {val}")
    else:
        # Read mode
        val = driver.read_node(node_id)
        print(f"📖 Read {node_id} = {val}")

    driver.disconnect()
