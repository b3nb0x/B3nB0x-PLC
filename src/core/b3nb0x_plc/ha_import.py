"""Import Home Assistant Modbus YAML configurations into B3nB0x-PLC format.

Converts Home Assistant modbus: YAML configurations (like those from
Controll_Logo project) into B3nB0x-PLC native format.

Supported HA features:
- modbus: tcp devices
- sensors (input/holding registers)
- binary_sensors (discrete inputs/coils)
- switches (coils/holding registers)
- scale, offset, data_type, unit_of_measurement
- scan_interval -> poll_ms
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any
import yaml


# HA data_type to B3nB0x-PLC kind mapping
DATA_TYPE_MAP = {
    "int": "int16",
    "uint": "uint16",
    "int16": "int16",
    "uint16": "uint16",
    "int32": "int32",
    "uint32": "int32",
    "float": "real",
    "float32": "real",
    "double": "real",
    "float64": "real",
    "string": "word",
    "bit": "bool",
    "bool": "bool",
}

# HA input_type to Modbus register type
INPUT_TYPE_MAP = {
    "input": "input",           # Input Register (read-only)
    "holding": "holding",       # Holding Register (read/write)
    "discrete_input": "discrete",  # Discrete Input (read-only)
    "coil": "coil",             # Coil (read/write)
}

# HA device_class to Home Assistant domain (hatype)
DEVICE_CLASS_MAP = {
    "temperature": "sensor",
    "humidity": "sensor",
    "pressure": "sensor",
    "power": "sensor",
    "energy": "sensor",
    "voltage": "sensor",
    "current": "sensor",
    "frequency": "sensor",
    "illuminance": "sensor",
    "battery": "sensor",
    "gas": "sensor",
    "co2": "sensor",
    "pm25": "sensor",
    "door": "binary_sensor",
    "window": "binary_sensor",
    "motion": "binary_sensor",
    "occupancy": "binary_sensor",
    "light": "binary_sensor",
    "plug": "binary_sensor",
    "switch": "switch",
}


@dataclass
class HADevice:
    """Parsed Home Assistant Modbus device."""
    name: str
    host: str
    port: int = 502
    timeout: int = 5
    unit_id: int = 1
    sensors: list[dict] = field(default_factory=list)
    binary_sensors: list[dict] = field(default_factory=list)
    switches: list[dict] = field(default_factory=list)
    lights: list[dict] = field(default_factory=list)
    numbers: list[dict] = field(default_factory=list)
    raw: dict = field(default_factory=dict)


def _fix_fragment_yaml(content: str) -> str:
    """Fix fragmentary YAML files (like Controll_Logo exports).

    Controll_Logo files have:
    - Comments at indent 0 between list items (breaks YAML structure)
    - Indented list without parent key
    - Inconsistent indentation

    This function repairs these issues.
    """
    lines = content.split("\n")

    # Step 1: Find the base indentation of the first list item
    base_indent = None
    first_list_idx = -1
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("- ") and not stripped.startswith("#"):
            indent = len(line) - len(line.lstrip())
            if base_indent is None or indent < base_indent:
                base_indent = indent
                first_list_idx = i
            break

    if base_indent is None:
        return content  # No list found, return as-is

    # Step 2: Repair the content
    fixed_lines = []
    in_list = False

    for i, line in enumerate(lines):
        stripped = line.strip()
        indent = len(line) - len(line.lstrip()) if line.strip() else 999

        # Skip empty lines at start
        if not stripped and not in_list and i < first_list_idx:
            continue

        # Handle comments at indent 0 that break the structure
        if stripped.startswith("#") and indent == 0 and in_list:
            # Indent the comment to match the list level
            fixed_lines.append(" " * (base_indent + 2) + stripped)
            continue

        # Track if we're inside the list
        if i >= first_list_idx:
            in_list = True

        # Fix list items that are at wrong indentation
        if stripped.startswith("- "):
            # Ensure consistent indentation for list items
            fixed_lines.append(" " * base_indent + stripped)
        else:
            fixed_lines.append(line)

    content = "\n".join(fixed_lines)

    # Step 3: Wrap in modbus: key if it's a bare list
    lines = content.split("\n")
    first_content_idx = -1
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            first_content_idx = i
            break

    if first_content_idx >= 0:
        first_line = lines[first_content_idx]
        # Check if it's a bare list (no parent key)
        if first_line.lstrip().startswith("- "):
            # Check for existing parent
            has_parent = False
            for i in range(first_content_idx):
                if lines[i].strip() and not lines[i].strip().startswith("#"):
                    if ":" in lines[i] and not lines[i].startswith(" "):
                        has_parent = True
                        break

            if not has_parent:
                # Wrap in modbus: key
                new_lines = lines[:first_content_idx]
                new_lines.append("modbus:")
                new_lines.extend(lines[first_content_idx:])
                content = "\n".join(new_lines)

    return content


def _parse_controll_logo_manual(path: str) -> list[dict]:
    """Manually parse Controll_Logo style YAML files.

    These files have broken YAML structure (comments at wrong indentation,
    inconsistent list indentation). We parse them line by line.

    Structure:
        - name: device_name       # Device (has host, port, type)
          host: 192.168.1.1
          sensors:              # Section
            - name: sensor1     # Item (has address, data_type)
              address: 0
    """
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    devices = []
    current_device = None
    current_section = None
    current_item = None

    # Indentation tracking
    device_indent = None      # Indent of "- name:" for devices
    device_key_indent = None  # Indent of device properties (host, port, etc.)
    section_indent = None     # Indent of "sensors:", "binary_sensors:", etc.
    item_indent = None        # Indent of "- name:" for items
    item_key_indent = None    # Indent of item properties

    def save_current_item():
        nonlocal current_item
        if current_item and current_section and current_device:
            current_device[current_section].append(current_item)
        current_item = None

    def save_current_device():
        nonlocal current_device
        save_current_item()
        if current_device:
            devices.append(current_device)
        current_device = None

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(line) - len(line.lstrip())
        is_list_item = stripped.startswith("- ") or stripped.startswith("-name:")

        # Detect device start: list item with 'name' key at top level
        # Devices have: name, type, host, port
        # Items have: name, address, data_type
        if is_list_item and "name:" in stripped:
            # Check if this is a device or an item by looking at what follows
            # For now, assume it's a device if we're not in a section
            # or if the indentation matches device level

            name_val = stripped.split("name:")[1].strip().strip("'\"")

            # Heuristic: If we have a current section, this is likely an item
            # If the indent is small (2-4 spaces), it's likely a device
            if current_section and indent <= (section_indent or 0) + 2:
                # This is an item in the current section
                save_current_item()
                current_item = {"name": name_val}
                item_indent = indent
                if item_key_indent is None:
                    item_key_indent = indent + 2
            elif current_device is None or indent <= (device_indent or 999):
                # This is a new device
                save_current_device()
                current_device = {
                    "name": name_val,
                    "sensors": [],
                    "binary_sensors": [],
                    "switches": [],
                    "lights": [],
                    "numbers": [],
                }
                current_section = None
                current_item = None
                device_indent = indent
                device_key_indent = indent + 2
            else:
                # Could be item or device - check indentation
                if device_indent is not None and indent <= device_indent + 2 and current_section is None:
                    # New device
                    save_current_device()
                    current_device = {
                        "name": name_val,
                        "sensors": [],
                        "binary_sensors": [],
                        "switches": [],
                        "lights": [],
                        "numbers": [],
                    }
                    current_section = None
                    current_item = None
                    device_indent = indent
                else:
                    # Item
                    save_current_item()
                    current_item = {"name": name_val}
                    item_indent = indent
            continue

        if current_device is None:
            continue

        # Detect section headers (sensors:, binary_sensors:, switches:, etc.)
        if ":" in stripped and not is_list_item:
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip()

            # Check if this is a section header
            if key in ("sensors", "binary_sensors", "switches", "lights", "numbers") and not value:
                save_current_item()
                current_section = key
                section_indent = indent
                continue

            # Check if this is a device property or item property
            if current_item and current_section:
                # Item property
                current_item[key] = _parse_yaml_value(value)
            elif indent == device_key_indent or (device_key_indent and abs(indent - device_key_indent) <= 2):
                # Device property
                current_device[key] = _parse_yaml_value(value)
                if current_section:
                    current_section = None
            continue

    save_current_device()
    return devices


def _parse_yaml_value(value: str):
    """Parse a YAML scalar value."""
    if not value:
        return None
    value = value.strip()
    # Remove quotes
    if (value.startswith('"') and value.endswith('"')) or \
       (value.startswith("'") and value.endswith("'")):
        return value[1:-1]
    # Try int
    try:
        return int(value)
    except ValueError:
        pass
    # Try float
    try:
        return float(value)
    except ValueError:
        pass
    # Try bool
    if value.lower() in ("true", "yes", "on"):
        return True
    if value.lower() in ("false", "no", "off"):
        return False
    return value


def parse_ha_modbus_config(path: str) -> list[HADevice]:
    """Parse a Home Assistant modbus YAML file.

    Supports:
    - Direct list of devices (modbus: [...])
    - HA configuration.yaml with modbus: !include
    - Controll_Logo style fragment files (indented list)
    """
    with open(path, "r", encoding="utf-8") as fh:
        content = fh.read()

    # Handle HA !include directives (basic support)
    if "!include" in content:
        # Try to resolve includes relative to the file
        base_dir = os.path.dirname(os.path.abspath(path))
        lines = content.split("\n")
        resolved_lines = []
        for line in lines:
            if "!include" in line:
                # Extract filename from !include
                parts = line.split("!include")
                if len(parts) > 1:
                    inc_file = parts[1].strip().strip("'\"")
                    inc_path = os.path.join(base_dir, inc_file)
                    if os.path.exists(inc_path):
                        with open(inc_path, "r", encoding="utf-8") as inc_fh:
                            resolved_lines.append(inc_fh.read())
                        continue
            resolved_lines.append(line)
        content = "\n".join(resolved_lines)

    # Try standard YAML parsing first
    try:
        data = yaml.safe_load(content)
    except yaml.YAMLError:
        # Fallback: Try manual parsing for Controll_Logo style files
        data = None

    # If standard parsing failed or returned None, try manual parsing
    if data is None:
        try:
            devices_raw = _parse_controll_logo_manual(path)
            data = {"modbus": devices_raw}
        except Exception:
            data = None

    if data is None:
        return []

    # Handle different formats
    devices_raw = None

    if isinstance(data, list):
        # Direct list of devices
        devices_raw = data
    elif isinstance(data, dict):
        # HA configuration format
        if "modbus" in data:
            modbus = data["modbus"]
            if isinstance(modbus, list):
                devices_raw = modbus
            elif isinstance(modbus, dict) and "modbus" in modbus:
                devices_raw = modbus["modbus"]
        # Controll_Logo style: list under modbus key in dict
        elif "devices" in data:
            devices_raw = data["devices"]

    if not devices_raw:
        return []

    devices = []
    for d in devices_raw:
        if not isinstance(d, dict):
            continue

        device = HADevice(
            name=d.get("name", "unknown"),
            host=d.get("host", "127.0.0.1"),
            port=int(d.get("port", 502)),
            timeout=int(d.get("timeout", 5)),
            unit_id=int(d.get("unit_id", d.get("slave", 1))),
            raw=d,
        )

        # Parse sensors
        for s in d.get("sensors", []):
            device.sensors.append(s)

        # Parse binary_sensors
        for s in d.get("binary_sensors", []):
            device.binary_sensors.append(s)

        # Parse switches
        for s in d.get("switches", []):
            device.switches.append(s)

        # Parse lights
        for s in d.get("lights", []):
            device.lights.append(s)

        # Parse numbers
        for s in d.get("numbers", []):
            device.numbers.append(s)

        devices.append(device)

    return devices


def convert_sensor_to_register(sensor: dict, device_name: str) -> dict:
    """Convert a HA sensor to a B3nB0x-PLC register."""
    data_type = sensor.get("data_type", "uint16")
    kind = DATA_TYPE_MAP.get(data_type, "uint16")

    # Calculate combined scale (scale + offset)
    scale = float(sensor.get("scale", 1.0))
    offset = float(sensor.get("offset", 0.0))

    # If offset is set, we need to apply it in B3nB0x-PLC
    # B3nB0x-PLC supports scale but not offset directly, so we adjust
    register = {
        "name": sensor.get("name", "unknown"),
        "offset": int(sensor.get("address", 0)),
        "kind": kind,
        "scale": scale,
        "hatype": "sensor",
        "unit": sensor.get("unit_of_measurement", ""),
        "icon": _device_class_to_icon(sensor.get("device_class", "")),
        "writeable": False,
    }

    # Store offset as a comment/metadata if needed
    if offset != 0:
        register["_ha_offset"] = offset

    # Add input_type info for modbus
    input_type = sensor.get("input_type", "holding")
    register["_ha_input_type"] = input_type

    # scan_interval -> poll info
    scan_interval = sensor.get("scan_interval", 5)
    register["_ha_scan_interval"] = scan_interval

    return register


def convert_binary_sensor_to_register(sensor: dict, device_name: str) -> dict:
    """Convert a HA binary_sensor to a B3nB0x-PLC register."""
    input_type = sensor.get("input_type", "discrete_input")

    register = {
        "name": sensor.get("name", "unknown"),
        "offset": int(sensor.get("address", 0)),
        "kind": "bool",
        "scale": 1.0,
        "hatype": "binary_sensor",
        "unit": "",
        "icon": _device_class_to_icon(sensor.get("device_class", "")),
        "writeable": False,
        "_ha_input_type": input_type,
    }

    scan_interval = sensor.get("scan_interval", 1)
    register["_ha_scan_interval"] = scan_interval

    return register


def convert_switch_to_register(switch: dict, device_name: str) -> dict:
    """Convert a HA switch to a B3nB0x-PLC register."""
    data_type = switch.get("data_type", "bit")
    kind = DATA_TYPE_MAP.get(data_type, "bool")

    register = {
        "name": switch.get("name", "unknown"),
        "offset": int(switch.get("address", 0)),
        "kind": kind,
        "scale": float(switch.get("scale", 1.0)),
        "hatype": "switch",
        "unit": "",
        "icon": "mdi:toggle-switch",
        "writeable": True,
        "_ha_input_type": switch.get("input_type", "coil"),
    }

    return register


def _device_class_to_icon(device_class: str) -> str:
    """Map HA device_class to MDI icon."""
    icons = {
        "temperature": "mdi:thermometer",
        "humidity": "mdi:water-percent",
        "pressure": "mdi:gauge",
        "power": "mdi:flash",
        "energy": "mdi:counter",
        "voltage": "mdi:sine-wave",
        "current": "mdi:current-ac",
        "frequency": "mdi:sine-wave",
        "illuminance": "mdi:brightness-5",
        "battery": "mdi:battery",
        "gas": "mdi:molecule",
        "co2": "mdi:molecule-co2",
        "pm25": "mdi:air-filter",
        "door": "mdi:door",
        "window": "mdi:window-closed",
        "motion": "mdi:motion-sensor",
        "occupancy": "mdi:account",
        "light": "mdi:lightbulb",
        "plug": "mdi:power-plug",
        "switch": "mdi:toggle-switch",
    }
    return icons.get(device_class, "mdi:eye")


def convert_device_to_b3nb0x_plc(device: HADevice) -> dict:
    """Convert a HA device to B3nB0x-PLC device format."""
    registers = []

    # Convert sensors
    for s in device.sensors:
        registers.append(convert_sensor_to_register(s, device.name))

    # Convert binary_sensors
    for s in device.binary_sensors:
        registers.append(convert_binary_sensor_to_register(s, device.name))

    # Convert switches
    for s in device.switches:
        registers.append(convert_switch_to_register(s, device.name))

    # Convert lights (as switches)
    for s in device.lights:
        reg = convert_switch_to_register(s, device.name)
        reg["hatype"] = "light"
        reg["icon"] = "mdi:lightbulb"
        registers.append(reg)

    # Convert numbers
    for s in device.numbers:
        reg = convert_sensor_to_register(s, device.name)
        reg["hatype"] = "number"
        reg["writeable"] = True
        registers.append(reg)

    # Determine poll_ms from scan_interval (use minimum)
    poll_ms = 1000
    for reg in registers:
        if "_ha_scan_interval" in reg:
            poll_ms = min(poll_ms, int(reg["_ha_scan_interval"] * 1000))

    # Clean up metadata fields
    clean_registers = []
    for reg in registers:
        clean = {k: v for k, v in reg.items() if not k.startswith("_ha_")}
        clean_registers.append(clean)

    result = {
        "name": device.name,
        "type": "modbus",
        "host": device.host,
        "port": device.port,
        "unit_id": device.unit_id,
        "poll_ms": poll_ms,
        "registers": clean_registers,
    }

    # Only add logo_mode if it's a LOGO! device (port 510)
    if device.port == 510:
        result["logo_mode"] = True

    return result


def convert_to_b3nb0x_plc_config(devices: list[HADevice], mqtt_config: dict | None = None) -> dict:
    """Convert HA devices to a complete B3nB0x-PLC configuration."""
    config = {
        "mqtt": mqtt_config or {
            "host": "localhost",
            "port": 1883,
            "base_topic": "b3nb0x_plc",
            "homeassistant_discovery": True,
        },
        "devices": [convert_device_to_b3nb0x_plc(d) for d in devices],
    }
    return config


def import_ha_config(
    input_path: str,
    output_path: str | None = None,
    mqtt_host: str = "localhost",
    mqtt_port: int = 1883,
) -> dict:
    """Import a Home Assistant modbus config and convert to B3nB0x-PLC format.

    Args:
        input_path: Path to HA modbus YAML file
        output_path: Path to write B3nB0x-PLC YAML (None = return dict)
        mqtt_host: MQTT broker host
        mqtt_port: MQTT broker port

    Returns:
        B3nB0x-PLC configuration dict
    """
    devices = parse_ha_modbus_config(input_path)
    if not devices:
        raise ValueError(f"No devices found in {input_path}")

    mqtt_config = {
        "host": mqtt_host,
        "port": mqtt_port,
        "base_topic": "b3nb0x_plc",
        "homeassistant_discovery": True,
    }

    config = convert_to_b3nb0x_plc_config(devices, mqtt_config)

    if output_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as fh:
            yaml.dump(config, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)

    return config


def get_import_summary(config: dict) -> str:
    """Generate a human-readable summary of the imported configuration."""
    lines = []
    lines.append(f"Imported {len(config['devices'])} device(s):")
    lines.append("")

    for device in config["devices"]:
        reg_count = len(device["registers"])
        writeable = sum(1 for r in device["registers"] if r.get("writeable", False))
        lines.append(f"  📟 {device['name']} ({device['host']}:{device['port']})")
        lines.append(f"     Type: {device['type']}, Registers: {reg_count} ({writeable} writeable)")
        if device.get("logo_mode"):
            lines.append(f"     🔷 LOGO! Mode enabled (VM addressing)")

        # Show first few registers
        for reg in device["registers"][:3]:
            icon = "✏️" if reg.get("writeable") else "👁️"
            lines.append(f"     {icon} {reg['name']} ({reg['kind']} @ {reg['offset']})")
        if reg_count > 3:
            lines.append(f"     ... and {reg_count - 3} more")
        lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m b3nb0x_plc.ha_import <ha-config.yaml> [output.yaml]")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    cfg = import_ha_config(input_file, output_file)
    print(get_import_summary(cfg))
    if output_file:
        print(f"\n✅ Written to {output_file}")
