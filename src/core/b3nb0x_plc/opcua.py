"""Optional OPC UA server: exposes polled registers as UA variables.

Enabled when `asyncua` is installed (pip install asyncua). The daemon
calls OPCUAServer.publish(...) on every poll cycle; values are mirrored
into the address space under /Objects/B3nB0x-PLC/<device>/<register>.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

log = logging.getLogger("b3nb0x_plc.opcua")


class OPCUAServer:
    """Async OPC UA server on 127.0.0.1 (loopback only by default)."""

    def __init__(self, endpoint: str = "opc.tcp://127.0.0.1:4840/"):
        self.endpoint = endpoint
        self._server = None
        self._nodes: dict[tuple, Any] = {}
        self._loop = None

    @property
    def available(self) -> bool:
        try:
            import asyncua  # noqa: F401
            return True
        except ImportError:
            return False

    async def _start(self, devices: list[str]):
        from asyncua import Server
        self._server = Server()
        await self._server.init()
        self._server.set_endpoint(self.endpoint)
        uri = "http://b3nb0x_plc.github.io"
        idx = await self._server.register_namespace(uri)
        root = await self._server.nodes.objects.add_object(idx, "B3nB0x-PLC")
        for dev in devices:
            obj = await root.add_object(idx, dev)
            self._nodes[("obj", dev)] = obj
        await self._server.start()
        log.info("OPC UA server on %s", self.endpoint)

    def start_background(self, devices: list[str]):
        if not self.available:
            log.info("asyncua not installed — OPC UA disabled")
            return
        self._loop = asyncio.new_event_loop()

        def run():
            asyncio.set_event_loop(self._loop)
            self._loop.run_until_complete(self._start(devices))
            self._loop.run_forever()

        import threading
        threading.Thread(target=run, daemon=True, name="opcua").start()

    def publish(self, device: str, register: str, value: Any):
        """Mirror a polled value into the address space (fire-and-forget)."""
        if self._server is None:
            return
        key = ("var", device, register)
        node = self._nodes.get(key)
        if node is None:
            return
        try:
            asyncio.run_coroutine_threadsafe(
                node.write_value(value), self._loop)
        except Exception as exc:
            log.debug("opcua publish failed: %s", exc)

    def ensure_node(self, device: str, register: str):
        """Create the UA variable node on first sight of a register."""
        if self._server is None:
            return
        from asyncua import ua
        key = ("var", device, register)
        if key in self._nodes:
            return
        obj = self._nodes.get(("obj", device))
        if obj is None:
            return

        async def add():
            idx = await self._server.register_namespace(
                "http://b3nb0x_plc.github.io")
            node = await obj.add_variable(idx, register, 0)
            await node.set_writable()
            self._nodes[key] = node

        asyncio.run_coroutine_threadsafe(add(), self._loop)
