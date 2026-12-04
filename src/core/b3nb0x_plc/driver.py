"""Device drivers: S7 (via snap7) and Modbus TCP (via pymodbus).

Each driver exposes: read(registers) -> dict[str, value], write(register, value).
"""
from __future__ import annotations

import logging
import struct
from typing import Any

from .config import Device, Register

log = logging.getLogger("b3nb0x_plc.driver")

AREA_S7 = {"VM": 0x84, "DB": 0x84, "INPUT": 0x81, "OUTPUT": 0x82, "M": 0x83}


def _decode(data: bytes, reg: Register) -> Any:
    if reg.kind == "bool":
        return bool(data[reg.offset % 1] if False else data[0])  # placeholder, see S7Driver
    return data


class S7Driver:
    """S7comm driver using the snap7 library (LOGO! uses VM-only LogoMode)."""

    def __init__(self, dev: Device):
        import snap7  # imported lazily so the sim package can run without it
        self.dev = dev
        self.client = snap7.client.Client()
        if dev.logo_mode:
            try:
                self.client.set_connection_params(
                    f"{dev.host}:{dev.port}", 0x0100, 0x0200
                )
            except Exception:
                pass
        self.connect()

    def connect(self):
        if self.dev.logo_mode:
            self.client.connect(self.dev.host, 0x0100, 0x0200)
        else:
            self.client.connect(self.dev.host, self.dev.rack, self.dev.slot)

    def _area(self, reg: Register):
        import snap7
        if reg.area in ("VM", "DB"):
            return snap7.types.Areas.DB
        if reg.area == "INPUT":
            return snap7.types.Areas.I
        if reg.area == "OUTPUT":
            return snap7.types.Areas.Q
        if reg.area == "M":
            return snap7.types.Areas.MK
        raise ValueError(f"unknown area {reg.area}")

    def read(self, regs: list[Register]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for reg in regs:
            start = reg.offset
            if reg.kind == "bool":
                data = self.client.read_area(self._area(reg), reg.db, start, 1)
                out[reg.name] = bool(data[0])
            else:
                data = self.client.read_area(self._area(reg), reg.db, start, reg.size)
                out[reg.name] = _decode_bytes(data, reg)
        return out

    def write(self, reg: Register, value: Any):
        import snap7
        area = self._area(reg)
        if reg.kind == "bool":
            data = snap7.util.set_bool(bytearray(1), 0, 0, bool(value))
        else:
            data = _encode_value(value, reg)
        self.client.write_area(area, reg.db, reg.offset, data)

    def close(self):
        self.client.disconnect()


class ModbusDriver:
    """Modbus TCP driver (holds registers 3xxxx holding / coils)."""

    def __init__(self, dev: Device):
        from pymodbus.client import ModbusTcpClient
        self.dev = dev
        self.client = ModbusTcpClient(dev.host, port=dev.port)
        self.client.connect()

    def read(self, regs: list[Register]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for reg in regs:
            if reg.kind == "bool":
                rr = self.client.read_coils(reg.offset, count=1,
                                             device_id=self.dev.unit_id)
                out[reg.name] = bool(rr.bits[0]) if not rr.isError() else None
            else:
                rr = self.client.read_holding_registers(
                    reg.offset, count=reg.size // 2, device_id=self.dev.unit_id)
                if rr.isError():
                    out[reg.name] = None
                else:
                    raw = b"".join(struct.pack(">H", x) for x in rr.registers)
                    out[reg.name] = _decode_bytes(raw, reg)
        return out

    def write(self, reg: Register, value: Any):
        if reg.kind == "bool":
            self.client.write_coil(reg.offset, bool(value),
                                   device_id=self.dev.unit_id)
        else:
            data = _encode_value(value, reg)
            words = [struct.unpack(">H", data[i:i + 2])[0] for i in range(0, len(data), 2)]
            self.client.write_registers(reg.offset, words,
                                        device_id=self.dev.unit_id)

    def close(self):
        self.client.close()


def _decode_bytes(data: bytes, reg: Register) -> Any:
    if reg.kind == "byte":
        v = data[0]
    elif reg.kind in ("int16", "word"):
        v = struct.unpack(">h", data[:2])[0]
    elif reg.kind == "uint16":
        v = struct.unpack(">H", data[:2])[0]
    elif reg.kind == "int32":
        v = struct.unpack(">i", data[:4])[0]
    elif reg.kind == "real":
        v = struct.unpack(">f", data[:4])[0]
    else:
        raise ValueError(f"unknown kind {reg.kind}")
    return v * reg.scale


def _encode_value(value: Any, reg: Register) -> bytearray:
    val = value / reg.scale
    if reg.kind == "byte":
        return bytearray([int(val) & 0xFF])
    if reg.kind in ("int16", "word"):
        return bytearray(struct.pack(">h", int(val)))
    if reg.kind == "uint16":
        return bytearray(struct.pack(">H", int(val)))
    if reg.kind == "int32":
        return bytearray(struct.pack(">i", int(val)))
    if reg.kind == "real":
        return bytearray(struct.pack(">f", float(val)))
    raise ValueError(f"unknown kind {reg.kind}")


def make_driver(dev: Device):
    if dev.type == "s7":
        return S7Driver(dev)
    if dev.type == "modbus":
        return ModbusDriver(dev)
    raise ValueError(f"unknown device type {dev.type}")
