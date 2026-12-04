"""Tests for REST API Bridge (rest_bridge module)."""
import json
import threading
import time
import unittest
import urllib.request
import urllib.error

from b3nb0x_plc.rest_bridge import (
    RestBridgeConfig,
    OPCRestBridge,
    B3nB0xPLCRESTHandler,
)


class TestRestBridge(unittest.TestCase):
    """Test REST API Bridge functionality."""

    @classmethod
    def setUpClass(cls):
        """Start the REST API Bridge for all tests."""
        cls.config = RestBridgeConfig(
            host="127.0.0.1",
            port=18089,  # Use different port to avoid conflicts
            mqtt_host="localhost",
            mqtt_port=1883,
        )
        cls.bridge = OPCRestBridge(cls.config)
        cls.bridge.start()
        time.sleep(1)  # Wait for server to start

    @classmethod
    def tearDownClass(cls):
        """Stop the REST API Bridge."""
        cls.bridge.stop()

    def _get(self, path: str) -> tuple[int, dict]:
        """Make a GET request."""
        url = f"http://127.0.0.1:18089{path}"
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                return response.status, json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def _post(self, path: str, data: dict) -> tuple[int, dict]:
        """Make a POST request."""
        url = f"http://127.0.0.1:18089{path}"
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.status, json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_health_check(self):
        """Test health check endpoint."""
        status, data = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["service"], "b3nb0x-plc-rest-bridge")

    def test_api_docs(self):
        """Test API documentation endpoint."""
        status, data = self._get("/api")
        self.assertEqual(status, 200)
        self.assertIn("endpoints", data)
        self.assertIn("GET /api/health", data["endpoints"])
        self.assertIn("examples", data)

    def test_devices_endpoint(self):
        """Test devices endpoint."""
        status, data = self._get("/api/devices")
        self.assertEqual(status, 200)
        self.assertIn("devices", data)
        self.assertIsInstance(data["devices"], list)

    def test_values_endpoint(self):
        """Test values endpoint."""
        status, data = self._get("/api/values")
        self.assertEqual(status, 200)
        self.assertIn("values", data)

    def test_read_value_not_found(self):
        """Test reading non-existent value."""
        status, data = self._get("/api/value/nonexistent/register")
        self.assertEqual(status, 404)
        self.assertIn("error", data)

    def test_opc_read_missing_nodeid(self):
        """Test OPC-UA read without nodeId."""
        status, data = self._get("/api/opc/read")
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_opc_write_missing_nodeid(self):
        """Test OPC-UA write without nodeId."""
        status, data = self._post("/api/opc/write", {"value": 42})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_blockly_blocks(self):
        """Test Blockly blocks endpoint."""
        status, data = self._get("/api/blockly/blocks")
        self.assertEqual(status, 200)
        self.assertIn("blocks", data)
        self.assertIsInstance(data["blocks"], list)
        self.assertGreater(len(data["blocks"]), 0)

    def test_blockly_execute(self):
        """Test Blockly execute endpoint."""
        status, data = self._post("/api/blockly/execute", {
            "blocks": []
        })
        self.assertEqual(status, 200)
        self.assertIn("success", data)

    def test_cors_headers(self):
        """Test CORS headers are set."""
        url = "http://127.0.0.1:18089/api/health"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as response:
            self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), "*")

    def test_not_found(self):
        """Test 404 for unknown endpoint."""
        status, data = self._get("/api/nonexistent")
        self.assertEqual(status, 404)


class TestRestBridgeConfig(unittest.TestCase):
    """Test RestBridgeConfig."""

    def test_default_config(self):
        """Test default configuration values."""
        config = RestBridgeConfig()
        self.assertEqual(config.host, "0.0.0.0")
        self.assertEqual(config.port, 8089)
        self.assertTrue(config.enable_cors)
        self.assertEqual(config.mqtt_host, "localhost")
        self.assertEqual(config.mqtt_port, 1883)

    def test_custom_config(self):
        """Test custom configuration."""
        config = RestBridgeConfig(
            host="127.0.0.1",
            port=9000,
            opcua_endpoints=["opc.tcp://localhost:4840"],
        )
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 9000)
        self.assertEqual(len(config.opcua_endpoints), 1)


class TestOPCUAClient(unittest.TestCase):
    """Test OPC-UA Client (basic tests without server)."""

    def test_import(self):
        """Test that opcua_client can be imported."""
        from b3nb0x_plc.opcua_client import (
            OPCUAClientDriver,
            OPCUADevice,
            OPCUANode,
            OPCUABridge,
        )
        self.assertIsNotNone(OPCUAClientDriver)
        self.assertIsNotNone(OPCUADevice)
        self.assertIsNotNone(OPCUANode)
        self.assertIsNotNone(OPCUABridge)

    def test_node_to_register(self):
        """Test OPCUANode to register conversion."""
        from b3nb0x_plc.opcua_client import OPCUANode

        node = OPCUANode(
            name="Temperature",
            node_id="ns=2;i=1001",
            kind="real",
            scale=0.1,
        )
        reg = node.to_register()
        self.assertEqual(reg["name"], "Temperature")
        self.assertEqual(reg["node_id"], "ns=2;i=1001")
        self.assertEqual(reg["kind"], "real")
        self.assertEqual(reg["scale"], 0.1)
        self.assertTrue(reg["_opcua_node"])

    def test_device_to_b3nb0x_plc(self):
        """Test OPCUADevice to B3nB0x-PLC device conversion."""
        from b3nb0x_plc.opcua_client import OPCUADevice, OPCUANode

        device = OPCUADevice(
            name="test_server",
            endpoint="opc.tcp://localhost:4840",
            nodes=[
                OPCUANode(name="Temp", node_id="ns=2;i=1001"),
                OPCUANode(name="Pressure", node_id="ns=2;i=1002", writeable=True),
            ],
        )
        plc_device = device.to_b3nb0x_plc_device()
        self.assertEqual(plc_device["name"], "test_server")
        self.assertEqual(plc_device["type"], "opcua")
        self.assertEqual(plc_device["endpoint"], "opc.tcp://localhost:4840")
        self.assertEqual(len(plc_device["registers"]), 2)

    def test_create_from_config(self):
        """Test creating OPCUADevice from config dict."""
        from b3nb0x_plc.opcua_client import create_opcua_device_from_config

        config = {
            "name": "my_opcua",
            "endpoint": "opc.tcp://192.168.1.100:4840",
            "registers": [
                {"name": "Temp", "node_id": "ns=2;i=1001", "kind": "real"},
            ],
        }
        device = create_opcua_device_from_config(config)
        self.assertEqual(device.name, "my_opcua")
        self.assertEqual(device.endpoint, "opc.tcp://192.168.1.100:4840")
        self.assertEqual(len(device.nodes), 1)
        self.assertEqual(device.nodes[0].name, "Temp")


if __name__ == "__main__":
    unittest.main()
