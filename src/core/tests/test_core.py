"""Unit/smoke tests for b3nb0x-plc-core (no hardware needed).

Run: python -m unittest discover -s tests -v  (from src/core)
"""
import struct
import unittest

from b3nb0x_plc.config import Config, Register
from b3nb0x_plc.driver import _decode_bytes, _encode_value


class TestCodec(unittest.TestCase):
    def setUp(self):
        self.reg_real = Register(name="t", kind="real", scale=1.0)
        self.reg_scaled = Register(name="p", kind="uint16", scale=0.1)

    def test_real_roundtrip(self):
        raw = struct.pack(">f", 23.5)
        self.assertAlmostEqual(_decode_bytes(raw, self.reg_real), 23.5, places=3)
        enc = _encode_value(23.5, self.reg_real)
        self.assertEqual(len(enc), 4)

    def test_scaled_word(self):
        raw = struct.pack(">H", 1000)
        self.assertAlmostEqual(_decode_bytes(raw, self.reg_scaled), 100.0, places=3)
        enc = _encode_value(100.0, self.reg_scaled)
        self.assertEqual(struct.unpack(">H", bytes(enc))[0], 1000)

    def test_bool_word_sizes(self):
        self.assertEqual(Register(name="b", kind="bool").size, 1)
        self.assertEqual(Register(name="w", kind="word").size, 2)
        self.assertEqual(Register(name="r", kind="real").size, 4)


class TestConfig(unittest.TestCase):
    def test_example_yaml_loads(self):
        import os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "..",
                            "packaging", "b3nb0x-plc.example.yaml")
        cfg = Config.load(path)
        self.assertEqual(len(cfg.devices), 3)
        logo = cfg.devices[0]
        self.assertTrue(logo.logo_mode)
        self.assertEqual(logo.poll_ms, 500)
        s7 = cfg.devices[1]
        self.assertEqual(s7.registers[0].db, 1)
        self.assertEqual(cfg.base_topic, "b3nb0x_plc")


if __name__ == "__main__":
    unittest.main()
