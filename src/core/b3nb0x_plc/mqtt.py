"""MQTT bridge: publishes device state and Home Assistant discovery messages."""
from __future__ import annotations

import json
import re
import logging
from typing import Any

import paho.mqtt.client as mqtt

from .config import Config, Device, Register

log = logging.getLogger("b3nb0x_plc.mqtt")


def _safe(text: str) -> str:
    """HA node/object ids only allow [a-zA-Z0-9_-]."""
    return re.sub(r"[^a-zA-Z0-9_-]", "_", text)


class Bridge:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=cfg.base_topic)  # unique per bridge on a shared broker
        if cfg.mqtt_user:
            self.client.username_pw_set(cfg.mqtt_user, cfg.mqtt_password)
        self.client.on_connect = self._on_connect
        # retained last will: subscribers see "offline" if the daemon dies
        self.client.will_set(self.topic_bridge, "offline", retain=True)
        self.client.connect(cfg.mqtt_host, cfg.mqtt_port, keepalive=60)
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        base = self.cfg.base_topic
        client.subscribe(f"{base}/+/set/#")
        client.publish(self.topic_bridge, "online", retain=True)
        log.info("MQTT connected, listening on %s/set", base)

    @property
    def topic_bridge(self) -> str:
        return f"{self.cfg.base_topic}/bridge/status"

    def on_message(self, cb):
        self.client.on_message = cb

    def topic_state(self, device: Device, reg: Register) -> str:
        return f"{self.cfg.base_topic}/{device.id}/{reg.name}"

    def topic_command(self, device: Device, reg: Register) -> str:
        return f"{self.cfg.base_topic}/{device.id}/set/{reg.name}"

    def publish_state(self, device: Device, reg: Register, value: Any):
        self.client.publish(self.topic_state(device, reg),
                            payload=json.dumps({"value": value}), retain=True)

    def publish_discovery(self, device: Device, reg: Register):
        if not self.cfg.ha_discovery:
            return
        payload = {
            "name": reg.name,  # HA prefixes the device name itself
            "unique_id": self._uid(device, reg.name),
            "state_topic": self.topic_state(device, reg),
            "value_template": "{{ value_json.value }}",
            # one HA device per PLC; entities go unavailable when the PLC is offline
            "availability": [{"topic": self.topic_status(device)},
                             {"topic": self.topic_bridge}],
            "availability_mode": "all",
            "device": self._device_info(device),
        }
        if reg.unit:
            payload["unit_of_measurement"] = reg.unit
        if reg.icon:
            payload["icon"] = reg.icon
        if reg.hatype == "binary_sensor":
            payload["payload_on"] = "True"
            payload["payload_off"] = "False"
        if reg.hatype in ("switch", "light"):
            payload["command_topic"] = self.topic_command(device, reg)
            payload["state_on"] = "True"
            payload["state_off"] = "False"
            payload["payload_on"] = "ON"
            payload["payload_off"] = "OFF"
        disc = f"homeassistant/{reg.hatype}/{self._node(device)}/{_safe(reg.name)}/config"
        self.client.publish(disc, payload=json.dumps(payload), retain=True)

    def _node(self, device: Device) -> str:
        # base topic prefix keeps several bridges on one broker apart
        return _safe(f"{self.cfg.base_topic}_{device.id}")

    def _uid(self, device: Device, reg_name: str) -> str:
        return _safe(f"{self.cfg.base_topic}_{device.id}_{reg_name}")

    def _device_info(self, device: Device) -> dict:
        return {"identifiers": [self._node(device)], "name": device.name,
                "manufacturer": "B3nB0x-PLC", "model": device.type.upper()}

    def publish_device_discovery(self, device: Device):
        """Diagnostic connectivity sensor per PLC, fed by the status topic."""
        if not self.cfg.ha_discovery:
            return
        payload = {
            "name": "Verbindung",
            "unique_id": self._uid(device, "connection"),
            "state_topic": self.topic_status(device),
            "payload_on": "online",
            "payload_off": "offline",
            "device_class": "connectivity",
            "entity_category": "diagnostic",
            "availability_topic": self.topic_bridge,
            "device": self._device_info(device),
        }
        self.client.publish(f"homeassistant/binary_sensor/{self._node(device)}/connection/config",
                            payload=json.dumps(payload), retain=True)

    def topic_status(self, device: Device) -> str:
        return f"{self.cfg.base_topic}/{device.id}/status"

    def publish_device_online(self, device: Device, online: bool):
        self.client.publish(self.topic_status(device),
                            "online" if online else "offline", retain=True)

    def close(self):
        self.client.publish(self.topic_bridge, "offline", retain=True).wait_for_publish(2)
        self.client.loop_stop()
        self.client.disconnect()
