"""REST API Bridge for OPC-UA and B3nB0x-PLC values.

Inspired by https://github.com/oscarfonseca/opc-blockly-Bridge

Provides HTTP REST endpoints for:
- Reading/writing OPC-UA nodes (via OPC-UA client)
- Reading/writing B3nB0x-PLC registers (via MQTT)
- Blockly-compatible API for visual programming

Endpoints:
    GET  /api/health          - Health check
    GET  /api/devices         - List all devices
    GET  /api/values          - Get all current values
    GET  /api/value/<device>/<register>  - Read a specific value
    POST /api/value/<device>/<register>  - Write a specific value
    GET  /api/opc/read?nodeId=<id>&device=<dev>   - OPC-UA read (blockly-style)
    POST /api/opc/write       - OPC-UA write (blockly-style)
    GET  /api/blockly/blocks  - Blockly block definitions
    POST /api/blockly/execute - Execute blockly program

Usage:
    b3nb0x-plc rest-api --port 8089
    b3nb0x-plc rest-api --port 8089 --opcua opc.tcp://192.168.1.100:4840
"""
from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Any, Callable, Optional
from urllib.parse import urlparse, parse_qs

log = logging.getLogger("b3nb0x_plc.rest_bridge")


@dataclass
class RestBridgeConfig:
    """Configuration for the REST API Bridge."""
    host: str = "0.0.0.0"
    port: int = 8089
    enable_cors: bool = True
    opcua_endpoints: list[str] = field(default_factory=list)
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_base_topic: str = "b3nb0x_plc"


class B3nB0xPLCRESTHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the REST API Bridge."""

    # Class-level references (set by server)
    bridge: "OPCRestBridge" = None

    def log_message(self, format, *args):
        """Override to use our logger."""
        log.debug("%s - %s", self.address_string(), format % args)

    def _send_json(self, data: Any, status: int = 200):
        """Send JSON response."""
        body = json.dumps(data, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if RestBridgeConfig.enable_cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, message: str, status: int = 400):
        """Send error response."""
        self._send_json({"error": message}, status)

    def _read_body(self) -> dict:
        """Read and parse JSON body."""
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length).decode("utf-8")
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {}

    def do_OPTIONS(self):
        """Handle CORS preflight."""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        """Handle GET requests."""
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        bridge = self.bridge
        if bridge is None:
            self._send_error("Bridge not initialized", 500)
            return

        try:
            # Health check
            if path == "/api/health" or path == "/health":
                self._send_json({
                    "status": "ok",
                    "service": "b3nb0x-plc-rest-bridge",
                    "version": "0.2.0",
                })
                return

            # List devices
            if path == "/api/devices":
                devices = bridge.get_devices()
                self._send_json({"devices": devices})
                return

            # Get all values
            if path == "/api/values":
                values = bridge.get_all_values()
                self._send_json({"values": values})
                return

            # Read specific value: /api/value/<device>/<register>
            if path.startswith("/api/value/"):
                parts = path[len("/api/value/"):].split("/")
                if len(parts) >= 2:
                    device, register = parts[0], parts[1]
                    value = bridge.read_value(device, register)
                    if value is not None:
                        self._send_json({
                            "device": device,
                            "register": register,
                            "value": value,
                        })
                    else:
                        self._send_error(f"Value not found: {device}/{register}", 404)
                    return

            # OPC-UA read (blockly-style): /api/opc/read?nodeId=ns=2;i=1001&device=xxx
            if path == "/api/opc/read" or path == "/opc/read":
                node_id = query.get("nodeId", [None])[0]
                device = query.get("device", [None])[0]
                if not node_id:
                    self._send_error("Missing nodeId parameter", 400)
                    return
                result = bridge.opcua_read(device, node_id)
                self._send_json({
                    "nodeId": node_id,
                    "value": result,
                })
                return

            # Blockly blocks
            if path == "/api/blockly/blocks":
                self._send_json({"blocks": bridge.get_blockly_blocks()})
                return

            # Swagger-like API docs
            if path == "/api" or path == "/api/docs" or path == "/":
                self._send_json(bridge.get_api_docs())
                return

            self._send_error(f"Not found: {path}", 404)

        except Exception as e:
            log.exception("GET error")
            self._send_error(str(e), 500)

    def do_POST(self):
        """Handle POST requests."""
        parsed = urlparse(self.path)
        path = parsed.path

        bridge = self.bridge
        if bridge is None:
            self._send_error("Bridge not initialized", 500)
            return

        try:
            body = self._read_body()

            # Write specific value: /api/value/<device>/<register>
            if path.startswith("/api/value/"):
                parts = path[len("/api/value/"):].split("/")
                if len(parts) >= 2:
                    device, register = parts[0], parts[1]
                    value = body.get("value")
                    success = bridge.write_value(device, register, value)
                    self._send_json({
                        "device": device,
                        "register": register,
                        "value": value,
                        "success": success,
                    })
                    return

            # OPC-UA write (blockly-style): POST /api/opc/write
            if path == "/api/opc/write" or path == "/opc/write":
                node_id = body.get("nodeId") or body.get("NodeId")
                value = body.get("value") or body.get("Value")
                device = body.get("device")
                if not node_id:
                    self._send_error("Missing nodeId in body", 400)
                    return
                success = bridge.opcua_write(device, node_id, value)
                self._send_json({
                    "nodeId": node_id,
                    "value": value,
                    "success": success,
                })
                return

            # Blockly execute
            if path == "/api/blockly/execute":
                result = bridge.execute_blockly(body)
                self._send_json(result)
                return

            # Generic write endpoint
            if path == "/api/write":
                device = body.get("device")
                register = body.get("register") or body.get("name")
                value = body.get("value")
                success = bridge.write_value(device, register, value)
                self._send_json({"success": success})
                return

            self._send_error(f"Not found: {path}", 404)

        except Exception as e:
            log.exception("POST error")
            self._send_error(str(e), 500)


class OPCRestBridge:
    """REST API Bridge for OPC-UA and B3nB0x-PLC.

    Combines:
    - OPC-UA client connections (like opc-blockly-Bridge)
    - B3nB0x-PLC value access (via MQTT)
    - Blockly-compatible API
    """

    def __init__(self, config: RestBridgeConfig):
        self.config = config
        self._server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._opcua_bridge = None
        self._mqtt_client = None
        self._values: dict[str, dict[str, Any]] = {}  # device -> register -> value
        self._running = False

    def start(self):
        """Start the REST API server."""
        # Set class reference for handler
        B3nB0xPLCRESTHandler.bridge = self

        # Initialize OPC-UA bridge if endpoints configured
        if self.config.opcua_endpoints:
            self._init_opcua_bridge()

        # Initialize MQTT client for B3nB0x-PLC values
        self._init_mqtt_client()

        # Create HTTP server
        self._server = HTTPServer(
            (self.config.host, self.config.port),
            B3nB0xPLCRESTHandler
        )

        self._running = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

        log.info("REST API Bridge started on http://%s:%d", self.config.host, self.config.port)
        print(f"\n🌐 REST API Bridge: http://{self.config.host}:{self.config.port}")
        print(f"   API Docs:         http://{self.config.host}:{self.config.port}/api")
        print(f"   Health Check:     http://{self.config.host}:{self.config.port}/api/health")
        print(f"   Devices:          http://{self.config.host}:{self.config.port}/api/devices")
        print(f"   Values:           http://{self.config.host}:{self.config.port}/api/values")
        if self.config.opcua_endpoints:
            print(f"   OPC-UA Read:      http://{self.config.host}:{self.config.port}/api/opc/read?nodeId=ns=2;i=1001")
            print(f"   OPC-UA Write:     POST http://{self.config.host}:{self.config.port}/api/opc/write")
        print("")

    def stop(self):
        """Stop the REST API server."""
        self._running = False
        if self._server:
            self._server.shutdown()
        if self._opcua_bridge:
            self._opcua_bridge.disconnect_all()
        log.info("REST API Bridge stopped")

    def _init_opcua_bridge(self):
        """Initialize OPC-UA client bridge."""
        try:
            from .opcua_client import OPCUABridge, OPCUADevice

            self._opcua_bridge = OPCUABridge()
            for i, endpoint in enumerate(self.config.opcua_endpoints):
                device = OPCUADevice(
                    name=f"opcua_{i}",
                    endpoint=endpoint,
                )
                driver = self._opcua_bridge.add_device(device)
                if driver.available:
                    driver.connect()
                    log.info("Connected to OPC-UA: %s", endpoint)
                else:
                    log.warning("asyncua not installed - OPC-UA client disabled")
        except ImportError:
            log.warning("opcua_client module not available")

    def _init_mqtt_client(self):
        """Initialize MQTT client for B3nB0x-PLC values."""
        try:
            import paho.mqtt.client as mqtt

            self._mqtt_client = mqtt.Client()
            self._mqtt_client.on_connect = self._on_mqtt_connect
            self._mqtt_client.on_message = self._on_mqtt_message

            self._mqtt_client.connect(
                self.config.mqtt_host,
                self.config.mqtt_port,
                60
            )
            self._mqtt_client.loop_start()
            log.info("MQTT client connected to %s:%d",
                     self.config.mqtt_host, self.config.mqtt_port)
        except Exception as e:
            log.warning("MQTT client failed: %s", e)

    def _on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT connect callback."""
        topic = f"{self.config.mqtt_base_topic}/#"
        client.subscribe(topic)
        log.debug("Subscribed to %s", topic)

    def _on_mqtt_message(self, client, userdata, msg):
        """MQTT message callback - store values."""
        try:
            topic_parts = msg.topic.split("/")
            # b3nb0x_plc/<device>/<register>
            if len(topic_parts) >= 3:
                device = topic_parts[1]
                register = topic_parts[2]
                try:
                    payload = json.loads(msg.payload.decode())
                    value = payload.get("value")
                except (json.JSONDecodeError, AttributeError):
                    value = msg.payload.decode()

                if device not in self._values:
                    self._values[device] = {}
                self._values[device][register] = value
        except Exception as e:
            log.debug("MQTT message error: %s", e)

    # --- API Methods ---

    def get_devices(self) -> list[dict]:
        """Get list of all devices."""
        devices = []

        # B3nB0x-PLC devices (from MQTT values)
        for device_name in self._values.keys():
            devices.append({
                "name": device_name,
                "type": "b3nb0x_plc",
                "registers": list(self._values[device_name].keys()),
            })

        # OPC-UA devices
        if self._opcua_bridge:
            for name, driver in self._opcua_bridge.devices.items():
                devices.append({
                    "name": name,
                    "type": "opcua",
                    "endpoint": driver.device.endpoint,
                    "connected": driver.connected,
                    "nodes": [n.name for n in driver.device.nodes],
                })

        return devices

    def get_all_values(self) -> dict:
        """Get all current values."""
        values = {}

        # B3nB0x-PLC values (from MQTT)
        for device, registers in self._values.items():
            values[device] = dict(registers)

        # OPC-UA values (live read)
        if self._opcua_bridge:
            for name, driver in self._opcua_bridge.devices.items():
                if driver.connected:
                    values[name] = driver.poll_nodes()

        return values

    def read_value(self, device: str, register: str) -> Optional[Any]:
        """Read a specific value."""
        # Check B3nB0x-PLC values first
        if device in self._values and register in self._values[device]:
            return self._values[device][register]

        # Try OPC-UA
        if self._opcua_bridge and device in self._opcua_bridge.devices:
            driver = self._opcua_bridge.devices[device]
            for node in driver.device.nodes:
                if node.name == register:
                    return driver.read_node(node.node_id)

        return None

    def write_value(self, device: str, register: str, value: Any) -> bool:
        """Write a specific value via MQTT."""
        if not self._mqtt_client:
            return False

        topic = f"{self.config.mqtt_base_topic}/{device}/set/{register}"
        payload = json.dumps({"value": value})
        try:
            self._mqtt_client.publish(topic, payload)
            log.info("Published write: %s = %s", topic, value)
            return True
        except Exception as e:
            log.error("MQTT write failed: %s", e)
            return False

    def opcua_read(self, device: Optional[str], node_id: str) -> Optional[Any]:
        """Read an OPC-UA node (blockly-style)."""
        if not self._opcua_bridge:
            return None

        # If device specified, use that connection
        if device and device in self._opcua_bridge.devices:
            return self._opcua_bridge.read(device, node_id)

        # Try all connections
        for name, driver in self._opcua_bridge.devices.items():
            if driver.connected:
                value = driver.read_node(node_id)
                if value is not None:
                    return value

        return None

    def opcua_write(self, device: Optional[str], node_id: str, value: Any) -> bool:
        """Write an OPC-UA node (blockly-style)."""
        if not self._opcua_bridge:
            return False

        # If device specified, use that connection
        if device and device in self._opcua_bridge.devices:
            return self._opcua_bridge.write(device, node_id, value)

        # Try all connections
        for name, driver in self._opcua_bridge.devices.items():
            if driver.connected:
                if driver.write_node(node_id, value):
                    return True

        return False

    def get_blockly_blocks(self) -> list[dict]:
        """Get Blockly block definitions for B3nB0x-PLC."""
        return [
            {
                "type": "b3nb0x_plc_read",
                "message0": "read %1 %2",
                "args0": [
                    {"type": "field_dropdown", "name": "DEVICE", "options": []},
                    {"type": "field_input", "name": "REGISTER"},
                ],
                "output": "Number",
                "colour": 230,
            },
            {
                "type": "b3nb0x_plc_write",
                "message0": "write %1 %2 to %3",
                "args0": [
                    {"type": "field_dropdown", "name": "DEVICE", "options": []},
                    {"type": "field_input", "name": "REGISTER"},
                    {"type": "input_value", "name": "VALUE"},
                ],
                "previousStatement": None,
                "nextStatement": None,
                "colour": 160,
            },
            {
                "type": "opcua_read",
                "message0": "OPC-UA read %1",
                "args0": [
                    {"type": "field_input", "name": "NODE_ID", "text": "ns=2;i=1001"},
                ],
                "output": "String",
                "colour": 200,
            },
            {
                "type": "opcua_write",
                "message0": "OPC-UA write %1 = %2",
                "args0": [
                    {"type": "field_input", "name": "NODE_ID", "text": "ns=2;i=1001"},
                    {"type": "input_value", "name": "VALUE"},
                ],
                "previousStatement": None,
                "nextStatement": None,
                "colour": 20,
            },
        ]

    def execute_blockly(self, program: dict) -> dict:
        """Execute a Blockly program (simplified)."""
        # This is a placeholder for Blockly program execution
        # A full implementation would parse the Blockly XML/JSON and execute
        return {
            "success": True,
            "message": "Blockly execution not yet implemented",
            "program": program,
        }

    def get_api_docs(self) -> dict:
        """Get API documentation."""
        return {
            "name": "B3nB0x-PLC REST API",
            "version": "0.2.0",
            "description": "REST API Bridge for OPC-UA and B3nB0x-PLC (inspired by opc-blockly-Bridge)",
            "endpoints": {
                "GET /api/health": "Health check",
                "GET /api/devices": "List all devices",
                "GET /api/values": "Get all current values",
                "GET /api/value/{device}/{register}": "Read a specific value",
                "POST /api/value/{device}/{register}": "Write a specific value",
                "GET /api/opc/read?nodeId={id}&device={dev}": "OPC-UA read (blockly-style)",
                "POST /api/opc/write": "OPC-UA write (blockly-style)",
                "GET /api/blockly/blocks": "Get Blockly block definitions",
                "POST /api/blockly/execute": "Execute Blockly program",
            },
            "examples": {
                "read_value": "curl http://localhost:8089/api/value/logo_1/temperature",
                "write_value": 'curl -X POST http://localhost:8089/api/value/logo_1/relay -d \'{"value": true}\'',
                "opcua_read": "curl 'http://localhost:8089/api/opc/read?nodeId=ns=2;i=1001'",
                "opcua_write": 'curl -X POST http://localhost:8089/api/opc/write -d \'{"nodeId":"ns=2;i=1001","value":42}\'',
            },
        }


def run_rest_bridge(
    port: int = 8089,
    host: str = "0.0.0.0",
    opcua_endpoints: list[str] = None,
    mqtt_host: str = "localhost",
    mqtt_port: int = 1883,
):
    """Run the REST API Bridge (blocking)."""
    config = RestBridgeConfig(
        host=host,
        port=port,
        opcua_endpoints=opcua_endpoints or [],
        mqtt_host=mqtt_host,
        mqtt_port=mqtt_port,
    )

    bridge = OPCRestBridge(config)
    bridge.start()

    try:
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping REST API Bridge...")
        bridge.stop()


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="B3nB0x-PLC REST API Bridge")
    ap.add_argument("--host", default="0.0.0.0", help="Bind host")
    ap.add_argument("--port", "-p", type=int, default=8089, help="Port")
    ap.add_argument("--opcua", action="append", help="OPC-UA endpoint (can be used multiple times)")
    ap.add_argument("--mqtt-host", default="localhost", help="MQTT broker host")
    ap.add_argument("--mqtt-port", type=int, default=1883, help="MQTT broker port")
    args = ap.parse_args()

    run_rest_bridge(
        port=args.port,
        host=args.host,
        opcua_endpoints=args.opcua,
        mqtt_host=args.mqtt_host,
        mqtt_port=args.mqtt_port,
    )
