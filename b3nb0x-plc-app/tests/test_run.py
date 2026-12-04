"""Self-check for the app's options/MQTT merge. Run: python -m unittest discover b3nb0x-plc-app/tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import run  # noqa: E402

SERVICE = {"host": "core-mosquitto", "port": 1883, "ssl": False, "username": "addons", "password": "pw"}


class MergeTest(unittest.TestCase):
    def test_override_wins_over_service(self):
        m = run.mqtt_settings({"mqtt_host": "10.0.0.5", "mqtt_username": "u"}, SERVICE)
        self.assertEqual(m, {"host": "10.0.0.5", "port": 1883, "username": "u", "password": ""})

    def test_service_used_without_override(self):
        m = run.mqtt_settings({"mqtt_host": ""}, SERVICE)
        self.assertEqual((m["host"], m["username"], m["password"]), ("core-mosquitto", "addons", "pw"))

    def test_neither_raises(self):
        with self.assertRaises(RuntimeError):
            run.mqtt_settings({}, None)

    def test_no_token_no_request(self):
        self.assertIsNone(run.supervisor_mqtt(None))

    def test_merge_keeps_devices_and_discovery_replaces_connection(self):
        user = {"mqtt": {"host": "localhost", "homeassistant_discovery": False},
                "devices": [{"name": "x", "type": "modbus", "host": "1.2.3.4"}]}
        cfg = run.merge(user, {"base_topic": "plc"}, {"host": "h", "port": 1884, "username": "", "password": ""})
        self.assertEqual(cfg["mqtt"], {"host": "h", "port": 1884, "username": "", "password": "",
                                       "homeassistant_discovery": False, "base_topic": "plc"})
        self.assertEqual(cfg["devices"], user["devices"])
        self.assertEqual(user["mqtt"]["host"], "localhost")  # input not mutated

    def test_merge_empty_user_file(self):
        cfg = run.merge({}, {}, {"host": "h", "port": 1883, "username": "", "password": ""})
        self.assertEqual((cfg["mqtt"]["base_topic"], cfg["devices"]), ("b3nb0x_plc", []))


if __name__ == "__main__":
    unittest.main()
