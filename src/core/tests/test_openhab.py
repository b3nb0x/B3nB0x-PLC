"""Tests for the openHAB generator."""
import unittest

from b3nb0x_plc.config import Config, Device, Register
from b3nb0x_plc.openhab import gen_things, gen_items


def make_cfg() -> Config:
    cfg = Config(base_topic="b3nb0x_plc")
    logo = Device(name="logo 8", type="s7", host="10.0.0.5", logo_mode=True)
    logo.registers = [
        Register(name="M1", offset=500, kind="word", scale=0.1,
                 hatype="sensor", unit="°C"),
        Register(name="Q1", offset=824, kind="bool", hatype="switch",
                 writeable=True),
    ]
    cfg.devices = [logo]
    return cfg


class TestOpenHABGen(unittest.TestCase):
    def test_things(self):
        t = gen_things(make_cfg())
        self.assertIn('Bridge mqtt:broker:b3nb0x_plc', t)
        self.assertIn('Thing mqtt:topic:logo_8 "logo 8"', t)
        self.assertIn('stateTopic="b3nb0x_plc/logo_8/M1"', t)
        self.assertIn('commandTopic="b3nb0x_plc/logo_8/set/Q1"', t)
        self.assertIn('JSONPATH:$.value', t)

    def test_items(self):
        i = gen_items(make_cfg())
        self.assertIn('Number logo_8_M1 "logo 8 M1 [°C]"', i)
        self.assertIn('Switch logo_8_Q1', i)
        self.assertIn('channel="mqtt:topic:logo_8:M1"', i)


if __name__ == "__main__":
    unittest.main()
