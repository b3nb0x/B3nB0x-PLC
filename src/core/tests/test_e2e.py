"""End-to-end smoke test: modbus simulator server + daemon with stubbed MQTT.

Run: PYTHONPATH=. python tests/test_e2e.py  (from src/core)
"""
import asyncio
import json
import threading
import time
import unittest

from b3nb0x_plc.config import Config, Device, Register
from b3nb0x_plc import mqtt as mqtt_mod


class StubMQTT:
    """Minimal MQTT stub capturing publish/subscribe calls."""
    instances = []

    def __init__(self, *args, **kwargs):
        self.published = []
        self.subscribed = []
        StubMQTT.instances.append(self)

    def publish(self, topic, payload=None, retain=False, qos=0):
        self.published.append((topic, payload, retain))
        return self  # stands in for paho's MQTTMessageInfo

    def wait_for_publish(self, timeout=None):
        pass

    def will_set(self, *a, **k):
        pass

    def subscribe(self, topic, qos=0):
        self.subscribed.append(topic)

    def username_pw_set(self, *a, **k):
        pass

    def connect(self, *a, **k):
        pass

    def loop_start(self):
        pass

    def loop_stop(self):
        pass

    def disconnect(self):
        pass


class CallbackAPIVersion:
    VERSION2 = "v2"


class TestEndToEnd(unittest.TestCase):
    def test_daemon_polls_simulated_modbus(self):
        mqtt_mod.mqtt.Client = StubMQTT
        mqtt_mod.mqtt.CallbackAPIVersion = CallbackAPIVersion
        StubMQTT.instances.clear()

        from pymodbus.server import ModbusTcpServer
        from pymodbus.datastore import (ModbusSparseDataBlock,
                                        ModbusServerContext, ModbusDeviceContext)
        block = ModbusSparseDataBlock({100: 1234, 101: 2300})
        device = ModbusDeviceContext(hr=block)
        ctx = ModbusServerContext(devices=device, single=True)

        loop = asyncio.new_event_loop()
        server_holder = {}

        async def run():
            server_holder["srv"] = ModbusTcpServer(
                context=ctx, address=("127.0.0.1", 15020))
            await server_holder["srv"].serve_forever()

        def runner():
            asyncio.set_event_loop(loop)
            loop.run_until_complete(run())

        server_thread = threading.Thread(target=runner, daemon=True)
        server_thread.start()
        for _ in range(50):
            if "srv" in server_holder:
                break
            time.sleep(0.05)
        time.sleep(0.2)

        try:
            cfg = Config(base_topic="b3nb0x_plc", ha_discovery=True)
            dev = Device(name="meter", type="modbus", host="127.0.0.1",
                         port=15020, poll_ms=100, unit_id=1)
            dev.registers = [
                Register(name="power", offset=100, kind="uint16", scale=0.1,
                         hatype="sensor", unit="W"),
                Register(name="voltage", offset=101, kind="uint16", scale=0.1,
                         hatype="sensor", unit="V"),
            ]
            cfg.devices = [dev]

            from b3nb0x_plc.daemon import Daemon
            d = Daemon(cfg)
            d.start()
            time.sleep(1.0)
            d._stop.set()
            time.sleep(0.2)
        finally:
            srv = server_holder.get("srv")
            if srv is not None:
                async def _shutdown():
                    await srv.shutdown()

                # shutdown() ends serve_forever(), so run_until_complete returns on its own
                asyncio.run_coroutine_threadsafe(_shutdown(), loop).result(timeout=5)
            server_thread.join(timeout=5)
            loop.close()

        stub = StubMQTT.instances[0]
        topics = [t for t, _, _ in stub.published]
        self.assertIn("b3nb0x_plc/meter/power", topics)
        self.assertIn("b3nb0x_plc/meter/status", topics)
        disc = [t for t in topics if t.startswith("homeassistant/")]
        self.assertTrue(any("sensor" in t and "power" in t for t in disc),
                        f"no HA discovery: {disc}")
        power = next(p for t, p, _ in stub.published
                     if t == "b3nb0x_plc/meter/power")
        self.assertAlmostEqual(json.loads(power)["value"], 123.4, places=2)


if __name__ == "__main__":
    unittest.main()
