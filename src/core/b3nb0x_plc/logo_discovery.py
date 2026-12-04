"""LOGO! device auto-discovery and network scanning.

Discovers Siemens LOGO! devices on the network:
- Scans for Modbus TCP on port 510 (LOGO! default)
- Scans for S7comm on port 102
- Identifies LOGO! devices by their responses
- Generates B3nB0x-PLC configuration templates
"""
from __future__ import annotations

import socket
import struct
import time
from dataclasses import dataclass, field
from typing import Optional

try:
    from pymodbus.client import ModbusTcpClient
    PYMODBUS_AVAILABLE = True
except ImportError:
    PYMODBUS_AVAILABLE = False

try:
    import snap7
    SNAP7_AVAILABLE = True
except ImportError:
    SNAP7_AVAILABLE = False


# Common LOGO! ports
LOGO_MODBUS_PORT = 510
LOGO_S7_PORT = 102

# Common subnets to scan (can be configured)
DEFAULT_SUBNETS = [
    "192.168.1.0/24",
    "192.168.0.0/24",
    "192.168.178.0/24",
    "10.0.0.0/24",
]

# LOGO! VM memory layout (for logo_mode)
LOGO_VM_LAYOUT = {
    "inputs": {"start": 0, "count": 24, "name": "I"},      # I1-I24
    "outputs": {"start": 512, "count": 20, "name": "Q"},   # Q1-Q20
    "markers": {"start": 800, "count": 64, "name": "M"},   # M1-M64
    "analog_inputs": {"start": 0, "count": 8, "name": "AI"},  # AI1-AI8 (via VW)
    "analog_outputs": {"start": 32, "count": 4, "name": "AQ"},  # AQ1-AQ4 (via VW)
    "vm": {"start": 0, "count": 850, "name": "VM"},        # VM0-VM849
}


@dataclass
class DiscoveredDevice:
    """A discovered LOGO! or Modbus device."""
    ip: str
    port: int
    device_type: str  # "logo_modbus", "logo_s7", "modbus", "s7", "unknown"
    name: str = ""
    unit_id: int = 1
    rack: int = 0
    slot: int = 0
    is_logo: bool = False
    response_time_ms: float = 0.0
    extra_info: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        return f"{self.ip}_{self.port}"

    def to_b3nb0x_plc_device(self) -> dict:
        """Convert to B3nB0x-PLC device configuration."""
        device = {
            "name": self.name or f"logo_{self.ip.replace('.', '_')}",
            "type": "modbus" if "modbus" in self.device_type else "s7",
            "host": self.ip,
            "port": self.port,
            "poll_ms": 1000,
            "registers": [],
        }

        if self.is_logo:
            device["logo_mode"] = True
            device["rack"] = 1
            device["slot"] = 1

        if "modbus" in self.device_type:
            device["unit_id"] = self.unit_id

        return device


def check_port(ip: str, port: int, timeout: float = 1.0) -> bool:
    """Check if a TCP port is open."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((ip, port))
        sock.close()
        return result == 0
    except Exception:
        return False


def check_modbus_device(ip: str, port: int = LOGO_MODBUS_PORT, timeout: float = 2.0) -> Optional[dict]:
    """Check if a Modbus TCP device responds."""
    if not PYMODBUS_AVAILABLE:
        # Fallback: just check port
        if check_port(ip, port, timeout):
            return {"type": "modbus", "port": port}
        return None

    try:
        client = ModbusTcpClient(ip, port=port, timeout=timeout)
        if client.connect():
            # Try to read a register to confirm it's Modbus
            try:
                result = client.read_holding_registers(address=0, count=1, slave=1)
                if not result.isError():
                    client.close()
                    return {"type": "modbus", "port": port, "unit_id": 1}
            except Exception:
                pass
            client.close()
            return {"type": "modbus", "port": port, "unit_id": 1}
        client.close()
    except Exception:
        pass
    return None


def check_logo_modbus(ip: str, port: int = LOGO_MODBUS_PORT, timeout: float = 2.0) -> Optional[dict]:
    """Check if a LOGO! device responds on Modbus TCP (port 510).

    LOGO! devices typically use port 510 for Modbus TCP.
    """
    if not PYMODBUS_AVAILABLE:
        if check_port(ip, port, timeout):
            return {"type": "logo_modbus", "port": port, "is_logo": True}
        return None

    try:
        client = ModbusTcpClient(ip, port=port, timeout=timeout)
        if client.connect():
            # LOGO! uses unit_id 1 typically
            # Try reading VM area (LOGO! specific)
            try:
                # LOGO! VM0-VM1 contains version info
                result = client.read_holding_registers(address=0, count=2, slave=1)
                if not result.isError():
                    client.close()
                    return {
                        "type": "logo_modbus",
                        "port": port,
                        "is_logo": True,
                        "unit_id": 1,
                        "vm_version": result.registers[0] if result.registers else None,
                    }
            except Exception:
                pass
            client.close()
            return {"type": "logo_modbus", "port": port, "is_logo": True, "unit_id": 1}
        client.close()
    except Exception:
        pass
    return None


def check_s7_device(ip: str, port: int = LOGO_S7_PORT, rack: int = 0, slot: int = 1, timeout: float = 2.0) -> Optional[dict]:
    """Check if an S7 device (including LOGO!) responds."""
    if not SNAP7_AVAILABLE:
        if check_port(ip, port, timeout):
            return {"type": "s7", "port": port, "rack": rack, "slot": slot}
        return None

    try:
        client = snap7.client.Client()
        client.set_connection_type(snap7.client.ConnectionType.PG)
        client.connect(ip, rack, slot, port)
        if client.get_connected():
            # Try to read CPU info
            try:
                cpu_info = client.get_cpu_info()
                client.disconnect()
                return {
                    "type": "s7",
                    "port": port,
                    "rack": rack,
                    "slot": slot,
                    "cpu_info": str(cpu_info),
                }
            except Exception:
                client.disconnect()
                return {"type": "s7", "port": port, "rack": rack, "slot": slot}
        client.disconnect()
    except Exception:
        pass
    return None


def check_logo_s7(ip: str, timeout: float = 2.0) -> Optional[dict]:
    """Check if a LOGO! device responds on S7 (rack=1, slot=1 for LOGO!)."""
    if not SNAP7_AVAILABLE:
        if check_port(ip, LOGO_S7_PORT, timeout):
            return {"type": "logo_s7", "port": LOGO_S7_PORT, "rack": 1, "slot": 1, "is_logo": True}
        return None

    try:
        client = snap7.client.Client()
        # LOGO! uses rack=1, slot=1
        client.connect(ip, 1, 1)
        if client.get_connected():
            try:
                cpu_info = client.get_cpu_info()
                client.disconnect()
                info_str = str(cpu_info)
                is_logo = "LOGO" in info_str.upper() or "0BA" in info_str.upper()
                return {
                    "type": "logo_s7" if is_logo else "s7",
                    "port": LOGO_S7_PORT,
                    "rack": 1,
                    "slot": 1,
                    "is_logo": is_logo,
                    "cpu_info": info_str,
                }
            except Exception:
                client.disconnect()
                return {"type": "logo_s7", "port": LOGO_S7_PORT, "rack": 1, "slot": 1, "is_logo": True}
        client.disconnect()
    except Exception:
        pass
    return None


def scan_ip(ip: str, check_logo: bool = True, timeout: float = 1.0) -> list[DiscoveredDevice]:
    """Scan a single IP for LOGO!/Modbus/S7 devices."""
    devices = []
    start = time.time()

    # Check LOGO! Modbus (port 510)
    if check_logo:
        result = check_logo_modbus(ip, LOGO_MODBUS_PORT, timeout)
        if result:
            elapsed = (time.time() - start) * 1000
            devices.append(DiscoveredDevice(
                ip=ip,
                port=LOGO_MODBUS_PORT,
                device_type="logo_modbus",
                name=f"LOGO!_{ip.replace('.', '_')}",
                unit_id=result.get("unit_id", 1),
                is_logo=True,
                response_time_ms=elapsed,
                extra_info=result,
            ))

    # Check standard Modbus (port 502)
    if check_port(ip, 502, timeout):
        result = check_modbus_device(ip, 502, timeout)
        if result:
            elapsed = (time.time() - start) * 1000
            devices.append(DiscoveredDevice(
                ip=ip,
                port=502,
                device_type="modbus",
                name=f"Modbus_{ip.replace('.', '_')}",
                unit_id=result.get("unit_id", 1),
                response_time_ms=elapsed,
                extra_info=result,
            ))

    # Check S7 (port 102)
    if check_port(ip, LOGO_S7_PORT, timeout):
        result = check_logo_s7(ip, timeout)
        if result:
            elapsed = (time.time() - start) * 1000
            devices.append(DiscoveredDevice(
                ip=ip,
                port=LOGO_S7_PORT,
                device_type=result["type"],
                name=f"LOGO!_{ip.replace('.', '_')}" if result.get("is_logo") else f"S7_{ip.replace('.', '_')}",
                rack=result.get("rack", 1),
                slot=result.get("slot", 1),
                is_logo=result.get("is_logo", False),
                response_time_ms=elapsed,
                extra_info=result,
            ))

    return devices


def scan_subnet(subnet: str, check_logo: bool = True, timeout: float = 0.5, max_workers: int = 50) -> list[DiscoveredDevice]:
    """Scan a subnet for devices. subnet like '192.168.1.0/24' or '192.168.1.*'"""
    import concurrent.futures
    import ipaddress

    # Parse subnet
    if "/" in subnet:
        network = ipaddress.ip_network(subnet, strict=False)
        ips = [str(ip) for ip in network.hosts()]
    elif "*" in subnet:
        base = subnet.replace("*", "")
        ips = [f"{base}{i}" for i in range(1, 255)]
    else:
        ips = [subnet]

    devices = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_ip = {executor.submit(scan_ip, ip, check_logo, timeout): ip for ip in ips}
        for future in concurrent.futures.as_completed(future_to_ip):
            try:
                result = future.result()
                devices.extend(result)
            except Exception:
                pass

    return devices


def scan_ips(ips: list[str], check_logo: bool = True, timeout: float = 1.0) -> list[DiscoveredDevice]:
    """Scan a list of specific IPs."""
    import concurrent.futures

    devices = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        future_to_ip = {executor.submit(scan_ip, ip, check_logo, timeout): ip for ip in ips}
        for future in concurrent.futures.as_completed(future_to_ip):
            try:
                result = future.result()
                devices.extend(result)
            except Exception:
                pass

    return devices


def generate_logo_template_config(device: DiscoveredDevice, include_common_registers: bool = True) -> dict:
    """Generate a B3nB0x-PLC config template for a discovered LOGO! device."""
    config = device.to_b3nb0x_plc_device()

    if include_common_registers and device.is_logo:
        # Add common LOGO! registers as examples
        config["registers"] = [
            # Digital Inputs I1-I8 (VM 0-7)
            *[{"name": f"I{i}", "offset": i-1, "kind": "bool", "hatype": "binary_sensor",
               "unit": "", "icon": "mdi:elan", "writeable": False} for i in range(1, 9)],
            # Digital Outputs Q1-Q4 (VM 512-515)
            *[{"name": f"Q{i}", "offset": 512+(i-1), "kind": "bool", "hatype": "switch",
               "unit": "", "icon": "mdi:toggle-switch", "writeable": True} for i in range(1, 5)],
            # Analog Input AI1 (VM 0, word)
            {"name": "AI1", "offset": 0, "kind": "uint16", "scale": 0.1, "hatype": "sensor",
             "unit": "°C", "icon": "mdi:thermometer", "writeable": False},
            # Marker M1 (VM 800)
            {"name": "M1", "offset": 800, "kind": "bool", "hatype": "binary_sensor",
             "unit": "", "icon": "mdi:bookmark", "writeable": False},
        ]

    return config


def discovery_summary(devices: list[DiscoveredDevice]) -> str:
    """Generate a human-readable summary of discovered devices."""
    if not devices:
        return "No devices found."

    lines = [f"Found {len(devices)} device(s):", ""]

    for d in devices:
        logo_badge = " 🔷 LOGO!" if d.is_logo else ""
        lines.append(f"  📟 {d.name}{logo_badge}")
        lines.append(f"     IP: {d.ip}:{d.port} ({d.device_type})")
        lines.append(f"     Response: {d.response_time_ms:.1f}ms")
        if d.extra_info.get("cpu_info"):
            lines.append(f"     CPU: {d.extra_info['cpu_info'][:80]}")
        lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m b3nb0x_plc.logo_discovery <ip|subnet> [ip|subnet...]")
        print("Example: python -m b3nb0x_plc.logo_discovery 192.168.1.0/24")
        sys.exit(1)

    all_devices = []
    for target in sys.argv[1:]:
        print(f"Scanning {target}...")
        if "/" in target or "*" in target:
            devices = scan_subnet(target)
        else:
            devices = scan_ips([target])
        all_devices.extend(devices)

    print()
    print(discovery_summary(all_devices))
