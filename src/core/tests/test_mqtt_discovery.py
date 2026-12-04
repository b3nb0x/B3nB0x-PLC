"""HA discovery payload: device grouping, availability, binary_sensor states."""
import json
import unittest
from unittest import mock

try:
    from b3nb0x_plc.mqtt import Bridge
except ImportError:  # paho-mqtt not installed
    Bridge = None

from b3nb0x_plc.config import Config, Device, Register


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
        self.assertEqual(topic, "homeassistant/binary_sensor/b3nb0x_plc_garage_logo/Tor/config")
        self.assertEqual(p["device"]["identifiers"], ["b3nb0x_plc_garage_logo"])
        self.assertEqual(p["device"]["name"], "Garage LOGO")
        self.assertEqual(p["name"], "Tor")
        self.assertEqual((p["payload_on"], p["payload_off"]), ("True", "False"))
        self.assertEqual(p["availability_mode"], "all")
        self.assertEqual([a["topic"] for a in p["availability"]],
                         ["b3nb0x_plc/garage_logo/status", "b3nb0x_plc/bridge/status"])

    def test_connectivity_sensor(self):
        topic, p = self._publish()
        self.assertEqual(topic, "homeassistant/binary_sensor/b3nb0x_plc_garage_logo/connection/config")
        self.assertEqual(p["state_topic"], "b3nb0x_plc/garage_logo/status")
        self.assertEqual((p["payload_on"], p["payload_off"]), ("online", "offline"))
        self.assertEqual(p["device"]["identifiers"], ["b3nb0x_plc_garage_logo"])

    def test_custom_base_topic_and_odd_register_name(self):
        b = Bridge.__new__(Bridge)
        b.cfg, b.client = Config(base_topic="site/a"), mock.Mock()
        dev = Device(name="Garage LOGO", type="s7", host="x")
        b.publish_discovery(dev, Register(name="DB1,temp 1", hatype="sensor"))
        topic, = b.client.publish.call_args.args
        p = json.loads(b.client.publish.call_args.kwargs["payload"])
        self.assertEqual(topic, "homeassistant/sensor/site_a_garage_logo/DB1_temp_1/config")
        self.assertEqual(p["unique_id"], "site_a_garage_logo_DB1_temp_1")
        self.assertEqual(p["device"]["identifiers"], ["site_a_garage_logo"])
        b.publish_device_discovery(dev)
        p = json.loads(b.client.publish.call_args.kwargs["payload"])
        self.assertEqual(p["unique_id"], "site_a_garage_logo_connection")

    def test_default_unique_id_unchanged(self):
        _, p = self._publish(Register(name="Tor 1", hatype="sensor"))
        self.assertEqual(p["unique_id"], "b3nb0x_plc_garage_logo_Tor_1")


if __name__ == "__main__":
    unittest.main()
