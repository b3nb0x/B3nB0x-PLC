"""Config.load rejects reserved and duplicate device ids."""
import os
import tempfile
import unittest

from b3nb0x_plc.config import Config


def _load(*names):
    yml = "devices:\n" + "".join(f"  - name: {n}\n" for n in names)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        f.write(yml)
    try:
        return Config.load(f.name)
    finally:
        os.unlink(f.name)


class TestDeviceIds(unittest.TestCase):
    def test_bridge_reserved(self):
        with self.assertRaisesRegex(ValueError, "bridge"):
            _load("Bridge")

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "Doppelter"):
            _load("Garage LOGO", "garage_logo")

    def test_ok(self):
        self.assertEqual(len(_load("A", "B").devices), 2)


if __name__ == "__main__":
    unittest.main()
