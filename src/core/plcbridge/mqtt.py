"""MQTT bridge: publishes device state and Home Assistant discovery messages."""
from __future__ import annotations

import json
import logging
from typing import Any

import paho.mqtt.client as mqtt

from .config import Config, Device, Register

log = logging.getLogger("plcbridge.mqtt")


class Bridge:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id="plcbridge")
        if cfg.mqtt_user:
            self.client.username_pw_set(cfg.mqtt_user, cfg.mqtt_password)
        self.client.on_connect = self._on_connect
        self.client.connect(cfg.mqtt_host, cfg.mqtt_port, keepalive=60)
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        base = self.cfg.base_topic
        client.subscribe(f"{base}/+/set/#")
        log.info("MQTT connected, listening on %s/set", base)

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
            "name": f"{device.name} {reg.name}",
            "unique_id": f"plcbridge_{device.id}_{reg.name}".replace(" ", "_"),
            "state_topic": self.topic_state(device, reg),
            "value_template": "{{ value_json.value }}",
        }
        if reg.unit:
            payload["unit_of_measurement"] = reg.unit
        if reg.icon:
            payload["icon"] = reg.icon
        if reg.hatype in ("switch", "light"):
            payload["command_topic"] = self.topic_command(device, reg)
            payload["state_on"] = "True"
            payload["state_off"] = "False"
            payload["payload_on"] = "ON"
            payload["payload_off"] = "OFF"
        disc = f"homeassistant/{reg.hatype}/{device.id}/{reg.name}/config"
        self.client.publish(disc, payload=json.dumps(payload), retain=True)

    def publish_device_online(self, device: Device, online: bool):
        t = f"{self.cfg.base_topic}/{device.id}/status"
        self.client.publish(t, "online" if online else "offline", retain=True)

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()
