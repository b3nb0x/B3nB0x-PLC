"""Tests for Home Assistant config import (ha_import module)."""
import os
import tempfile
import unittest

from b3nb0x_plc.ha_import import (
    parse_ha_modbus_config,
    import_ha_config,
    convert_to_b3nb0x_plc_config,
    get_import_summary,
    HADevice,
)


# Sample Controll_Logo style YAML (fragment with broken structure)
CONTROLL_LOGO_SAMPLE = """
# ========================================
# LOGO 1 - HAUPTHAUS (192.168.178.201)
# ========================================

  - name: logo_1_haupthaus
    type: tcp
    host: 192.168.178.201
    port: 510
    timeout: 5

# Analoge Eingänge (AI)
    sensors:
      - name: "Logo1 AI 1 Temp WZ"
        address: 3
        input_type: input
        data_type: uint16
        unit_of_measurement: "°C"
        scale: 0.081
        offset: -21.094
        device_class: temperature
        scan_interval: 5

      - name: "Logo1 AI 2 Temp DG"
        address: 4
        input_type: input
        data_type: uint16
        unit_of_measurement: "°C"
        scale: 0.081
        device_class: temperature

# Digitale Eingänge
    binary_sensors:
      - name: "Logo1 I3 Licht"
        address: 3
        input_type: discrete_input
        scan_interval: 1

# Ausgänge
    switches:
      - name: "Logo1 Q1 Pumpe"
        address: 0
        data_type: bit
"""

# Standard HA modbus YAML
HA_MODBUS_SAMPLE = """
modbus:
  - name: energy_meter
    type: tcp
    host: 192.168.1.100
    port: 502
    sensors:
      - name: "Power"
        address: 0
        input_type: holding
        data_type: uint16
        scale: 1
        unit_of_measurement: "W"
    switches:
      - name: "Relay"
        address: 10
        data_type: bit
"""


class TestHAImport(unittest.TestCase):
    """Test HA config import functionality."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write_temp(self, content: str, name: str = "test.yaml") -> str:
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return path

    def test_parse_controll_logo_fragment(self):
        """Test parsing Controll_Logo style fragment YAML."""
        path = self._write_temp(CONTROLL_LOGO_SAMPLE, "controll_logo.yaml")
        devices = parse_ha_modbus_config(path)

        self.assertEqual(len(devices), 1)
        device = devices[0]
        self.assertEqual(device.name, "logo_1_haupthaus")
        self.assertEqual(device.host, "192.168.178.201")
        self.assertEqual(device.port, 510)
        self.assertEqual(len(device.sensors), 2)
        self.assertEqual(len(device.binary_sensors), 1)
        self.assertEqual(len(device.switches), 1)

    def test_parse_ha_modbus_yaml(self):
        """Test parsing standard HA modbus YAML."""
        path = self._write_temp(HA_MODBUS_SAMPLE, "ha_modbus.yaml")
        devices = parse_ha_modbus_config(path)

        self.assertEqual(len(devices), 1)
        device = devices[0]
        self.assertEqual(device.name, "energy_meter")
        self.assertEqual(device.host, "192.168.1.100")
        self.assertEqual(device.port, 502)
        self.assertEqual(len(device.sensors), 1)
        self.assertEqual(len(device.switches), 1)

    def test_sensor_conversion(self):
        """Test sensor to register conversion."""
        path = self._write_temp(CONTROLL_LOGO_SAMPLE, "test.yaml")
        devices = parse_ha_modbus_config(path)
        config = convert_to_b3nb0x_plc_config(devices)

        device = config["devices"][0]
        self.assertEqual(device["type"], "modbus")
        self.assertTrue(device["logo_mode"])  # Port 510 = LOGO!

        # Check sensor conversion
        sensors = [r for r in device["registers"] if r["hatype"] == "sensor"]
        self.assertEqual(len(sensors), 2)

        temp_sensor = sensors[0]
        self.assertEqual(temp_sensor["name"], "Logo1 AI 1 Temp WZ")
        self.assertEqual(temp_sensor["offset"], 3)
        self.assertEqual(temp_sensor["kind"], "uint16")
        self.assertEqual(temp_sensor["scale"], 0.081)
        self.assertEqual(temp_sensor["unit"], "°C")
        self.assertEqual(temp_sensor["icon"], "mdi:thermometer")

    def test_binary_sensor_conversion(self):
        """Test binary sensor to register conversion."""
        path = self._write_temp(CONTROLL_LOGO_SAMPLE, "test.yaml")
        devices = parse_ha_modbus_config(path)
        config = convert_to_b3nb0x_plc_config(devices)

        device = config["devices"][0]
        binary_sensors = [r for r in device["registers"] if r["hatype"] == "binary_sensor"]
        self.assertEqual(len(binary_sensors), 1)

        bs = binary_sensors[0]
        self.assertEqual(bs["name"], "Logo1 I3 Licht")
        self.assertEqual(bs["kind"], "bool")
        self.assertFalse(bs["writeable"])

    def test_switch_conversion(self):
        """Test switch to register conversion."""
        path = self._write_temp(CONTROLL_LOGO_SAMPLE, "test.yaml")
        devices = parse_ha_modbus_config(path)
        config = convert_to_b3nb0x_plc_config(devices)

        device = config["devices"][0]
        switches = [r for r in device["registers"] if r["hatype"] == "switch"]
        self.assertEqual(len(switches), 1)

        sw = switches[0]
        self.assertEqual(sw["name"], "Logo1 Q1 Pumpe")
        self.assertEqual(sw["kind"], "bool")
        self.assertTrue(sw["writeable"])

    def test_import_writes_output(self):
        """Test that import writes output file."""
        input_path = self._write_temp(CONTROLL_LOGO_SAMPLE, "input.yaml")
        output_path = os.path.join(self.tmpdir, "output.yaml")

        config = import_ha_config(input_path, output_path)

        self.assertTrue(os.path.exists(output_path))
        self.assertEqual(len(config["devices"]), 1)

        # Verify output is valid YAML
        import yaml
        with open(output_path, "r") as fh:
            loaded = yaml.safe_load(fh)
        self.assertIn("devices", loaded)
        self.assertIn("mqtt", loaded)

    def test_import_summary(self):
        """Test import summary generation."""
        path = self._write_temp(CONTROLL_LOGO_SAMPLE, "test.yaml")
        devices = parse_ha_modbus_config(path)
        config = convert_to_b3nb0x_plc_config(devices)

        summary = get_import_summary(config)
        self.assertIn("logo_1_haupthaus", summary)
        self.assertIn("192.168.178.201", summary)
        self.assertIn("LOGO!", summary)

    def test_logo_mode_detection(self):
        """Test LOGO! mode detection based on port 510."""
        path = self._write_temp(CONTROLL_LOGO_SAMPLE, "test.yaml")
        devices = parse_ha_modbus_config(path)
        config = convert_to_b3nb0x_plc_config(devices)

        # Port 510 should enable logo_mode
        self.assertTrue(config["devices"][0]["logo_mode"])

        # Standard port 502 should not
        path2 = self._write_temp(HA_MODBUS_SAMPLE, "test2.yaml")
        devices2 = parse_ha_modbus_config(path2)
        config2 = convert_to_b3nb0x_plc_config(devices2)
        self.assertNotIn("logo_mode", config2["devices"][0])

    def test_data_type_mapping(self):
        """Test HA data_type to B3nB0x-PLC kind mapping."""
        from b3nb0x_plc.ha_import import DATA_TYPE_MAP

        self.assertEqual(DATA_TYPE_MAP["uint16"], "uint16")
        self.assertEqual(DATA_TYPE_MAP["int"], "int16")
        self.assertEqual(DATA_TYPE_MAP["float"], "real")
        self.assertEqual(DATA_TYPE_MAP["bit"], "bool")

    def test_empty_file(self):
        """Test handling of empty file."""
        path = self._write_temp("", "empty.yaml")
        devices = parse_ha_modbus_config(path)
        self.assertEqual(devices, [])

    def test_multiple_devices(self):
        """Test parsing multiple devices from one file."""
        multi = """
modbus:
  - name: device1
    host: 192.168.1.1
    port: 502
    sensors:
      - name: "S1"
        address: 0
        data_type: uint16

  - name: device2
    host: 192.168.1.2
    port: 502
    sensors:
      - name: "S2"
        address: 0
        data_type: uint16
"""
        path = self._write_temp(multi, "multi.yaml")
        devices = parse_ha_modbus_config(path)
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0].name, "device1")
        self.assertEqual(devices[1].name, "device2")


if __name__ == "__main__":
    unittest.main()
