"""Tests for the OPC UA module (availability logic, no server needed)."""
import unittest

from b3nb0x_plc.opcua import OPCUAServer


class TestOPCUA(unittest.TestCase):
    def test_graceful_without_asyncua(self):
        srv = OPCUAServer()
        srv.start_background(["logo_8"])
        srv.ensure_node("logo_8", "M1")
        srv.publish("logo_8", "M1", 21.7)
        srv.available in (True, False)

    def test_endpoint_loopback_default(self):
        srv = OPCUAServer()
        self.assertIn("127.0.0.1", srv.endpoint)


if __name__ == "__main__":
    unittest.main()
