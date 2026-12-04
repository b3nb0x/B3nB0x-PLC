"""HA discovery payload: device grouping, availability, binary_sensor states."""
import json
import unittest
from unittest import mock

try:
    from plcbridge.mqtt import Bridge
except ImportError:  # paho-mqtt not installed
    Bridge = None

from plcbridge.config import Config, Device, Register


@unittest.skipIf(Bridge is None, "paho-mqtt not installed")
class TestDiscovery(unittest.TestCase):
    def _publish(self, reg=None):
        b = Bridge.__new__(Bridge)
        b.cfg, b.client = Config(), mock.Mock()
        dev = Device(name="Garage LOGO", type="s7", host="x")
        b.publish_discovery(dev, reg) if reg else b.publish_device_discovery(dev)
        topic, = b.client.publish.call_args.args
        return topic, json.loads(b.client.publish.call_args.kwargs["payload"])

    def test_binary_sensor(self):
        topic, p = self._publish(Register(name="Tor", hatype="binary_sensor"))
        self.assertEqual(topic, "homeassistant/binary_sensor/garage_logo/Tor/config")
        self.assertEqual(p["device"]["identifiers"], ["plcbridge_garage_logo"])
        self.assertEqual(p["device"]["name"], "Garage LOGO")
        self.assertEqual(p["name"], "Tor")
        self.assertEqual((p["payload_on"], p["payload_off"]), ("True", "False"))
        self.assertEqual(p["availability_mode"], "all")
        self.assertEqual([a["topic"] for a in p["availability"]],
                         ["plcbridge/garage_logo/status", "plcbridge/bridge/status"])

    def test_connectivity_sensor(self):
        topic, p = self._publish()
        self.assertEqual(topic, "homeassistant/binary_sensor/garage_logo/connection/config")
        self.assertEqual(p["state_topic"], "plcbridge/garage_logo/status")
        self.assertEqual((p["payload_on"], p["payload_off"]), ("online", "offline"))
        self.assertEqual(p["device"]["identifiers"], ["plcbridge_garage_logo"])


if __name__ == "__main__":
    unittest.main()
