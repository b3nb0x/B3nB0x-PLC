"""Configuration loading for b3nb0x-plc-core."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import yaml


@dataclass
class Register:
    name: str
    area: str = "VM"
    db: int = 0
    offset: int = 0
    kind: str = "bool"          # bool | byte | int16 | uint16 | word | int32 | real
    scale: float = 1.0
    hatype: str = "sensor"      # Home Assistant domain
    unit: str = ""
    icon: str = ""
    writeable: bool = False

    @property
    def size(self) -> int:
        return {"bool": 1, "byte": 1, "int16": 2, "uint16": 2, "word": 2,
                "int32": 4, "real": 4}[self.kind]


@dataclass
class Device:
    name: str
    type: str                    # s7 | modbus
    host: str
    port: int = 102
    rack: int = 0
    slot: int = 1
    logo_mode: bool = False
    unit_id: int = 1
    poll_ms: int = 1000
    registers: list[Register] = field(default_factory=list)

    @property
    def id(self) -> str:
        return self.name.replace(" ", "_").lower()


@dataclass
class Config:
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_password: str = ""
    base_topic: str = "b3nb0x_plc"
    ha_discovery: bool = True
    devices: list[Device] = field(default_factory=list)

    @classmethod
    def load(cls, path: str) -> "Config":
        with open(path, "r", encoding="utf-8") as fh:
            raw: dict[str, Any] = yaml.safe_load(fh) or {}

        mqtt = raw.get("mqtt", {})
        cfg = cls(
            mqtt_host=mqtt.get("host", os.environ.get("MQTT_HOST", "localhost")),
            mqtt_port=int(mqtt.get("port", 1883)),
            mqtt_user=mqtt.get("username", os.environ.get("MQTT_USER", "")),
            mqtt_password=mqtt.get("password", os.environ.get("MQTT_PASSWORD", "")),
            base_topic=mqtt.get("base_topic", "b3nb0x_plc"),
            ha_discovery=bool(mqtt.get("homeassistant_discovery", True)),
        )
        seen: set[str] = set()
        for d in raw.get("devices", []):
            did = str(d["name"]).lower().replace(" ", "_")
            if did == "bridge":
                raise ValueError("Geraetename 'bridge' ist reserviert (Last-Will-Topic <base>/bridge/status)")
            if did in seen:
                raise ValueError(f"Doppelter Geraetename: '{d['name']}' (id '{did}')")
            seen.add(did)
            regs = [Register(
                name=r["name"],
                area=r.get("area", "VM"),
                db=int(r.get("db", 0)),
                offset=int(r.get("offset", 0)),
                kind=r.get("kind", "bool"),
                scale=float(r.get("scale", 1.0)),
                hatype=r.get("hatype", "sensor"),
                unit=r.get("unit", ""),
                icon=r.get("icon", ""),
                writeable=r.get("writeable", r.get("hatype") in ("switch", "light", "number")),
            ) for r in d.get("registers", [])]
            cfg.devices.append(Device(
                name=d["name"],
                type=d.get("type", "s7"),
                host=d.get("host", "127.0.0.1"),
                port=int(d.get("port", 102)),
                rack=int(d.get("rack", 0)),
                slot=int(d.get("slot", 1)),
                logo_mode=bool(d.get("logo_mode", False)),
                unit_id=int(d.get("unit_id", 1)),
                poll_ms=int(d.get("poll_ms", 1000)),
                registers=regs,
            ))
        return cfg
