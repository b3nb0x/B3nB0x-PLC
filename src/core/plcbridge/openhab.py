"""openHAB generator: convert plcbridge YAML into .things/.items files.

Usage: python -m plcbridge.openhab --config <yaml> [--out DIR]
"""
from __future__ import annotations

import argparse
import os

from .config import Config, Device, Register

THING_HEADER = """Bridge mqtt:broker:plcbridge "PLC-Bridge Broker" @ "Automation" [
    host="{host}",
    port={port},
    username="{user}",
    password="{password}"
]
"""

ITEM_KIND = {
    "sensor": "Number",
    "binary_sensor": "Contact",
    "switch": "Switch",
    "light": "Switch",
    "number": "Number",
}


def gen_things(cfg: Config) -> str:
    out = THING_HEADER.format(
        host=cfg.mqtt_host, port=cfg.mqtt_port,
        user=cfg.mqtt_user or "", password=cfg.mqtt_password or "")
    for dev in cfg.devices:
        out += f'\nThing mqtt:topic:{dev.id} "{dev.name}" (mqtt:broker:plcbridge) @ "Automation" {{\n    Channels:\n'
        for reg in dev.registers:
            kind = "switch" if reg.hatype in ("switch", "light") else \
                   "number" if reg.hatype == "sensor" else "contact"
            state = f"plcbridge/{dev.id}/{reg.name}"
            line = f'        Type {kind} : {reg.name} "{reg.name}" [ stateTopic="{state}", transformationPattern="JSONPATH:$.value"'
            if reg.writeable:
                line += f', commandTopic="plcbridge/{dev.id}/set/{reg.name}", formatBeforePublish="{{{onoff(reg)}}}"'
            line += " ]\n"
            out += line
        out += "}\n"
    return out


def onoff(reg: Register) -> str:
    return "ON" if reg.kind == "bool" else "%s"


def gen_items(cfg: Config) -> str:
    out = ""
    for dev in cfg.devices:
        for reg in dev.registers:
            oh_kind = ITEM_KIND.get(reg.hatype, "String")
            item_id = f"{dev.id}_{reg.name}".replace(" ", "_")
            label = f"{dev.name} {reg.name}"
            if reg.unit:
                label += f" [{reg.unit}]"
            channel = f"mqtt:topic:{dev.id}:{reg.name}"
            groups = ' (PLC)' if reg.hatype == "sensor" else ""
            out += f"{oh_kind} {item_id} \"{label}\"{groups} {{channel=\"{channel}\"}}\n"
    return out


def main():
    ap = argparse.ArgumentParser(prog="plcbridge-openhab")
    ap.add_argument("--config", "-c", required=True)
    ap.add_argument("--out", default=".", help="output directory")
    args = ap.parse_args()
    cfg = Config.load(args.config)
    os.makedirs(args.out, exist_ok=True)
    things = os.path.join(args.out, "plcbridge.things")
    items = os.path.join(args.out, "plcbridge.items")
    with open(things, "w", encoding="utf-8") as fh:
        fh.write(gen_things(cfg))
    with open(items, "w", encoding="utf-8") as fh:
        fh.write(gen_items(cfg))
    print(f"wrote {things} and {items}")


if __name__ == "__main__":
    main()
