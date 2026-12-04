"""Main polling daemon: devices -> MQTT, MQTT commands -> devices."""
from __future__ import annotations

import json
import logging
import threading
import time

from .config import Config, Device
from .driver import make_driver
from .mqtt import Bridge
from .opcua import OPCUAServer

log = logging.getLogger("b3nb0x_plc.daemon")


class Daemon:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.bridge = Bridge(cfg)
        self.bridge.on_message(self._on_mqtt_message)
        self.threads: list[threading.Thread] = []
        self._stop = threading.Event()

    def start(self):
        self.opcua = OPCUAServer()
        self.opcua.start_background([d.id for d in self.cfg.devices])
        for dev in self.cfg.devices:
            t = threading.Thread(target=self._poll_loop, args=(dev,), daemon=True,
                                 name=f"poll-{dev.id}")
            t.start()
            self.threads.append(t)
        log.info("started %d device pollers", len(self.cfg.devices))

    def stop(self):
        self._stop.set()
        self.bridge.close()

    def _poll_loop(self, dev: Device):
        driver = None
        self.bridge.publish_device_discovery(dev)
        for reg in dev.registers:
            self.bridge.publish_discovery(dev, reg)
        while not self._stop.is_set():
            try:
                if driver is None:
                    driver = make_driver(dev)
                values = driver.read(dev.registers)
                for reg in dev.registers:
                    val = values.get(reg.name)
                    self.bridge.publish_state(dev, reg, val)
                    self.opcua.ensure_node(dev.id, reg.name)
                    self.opcua.publish(dev.id, reg.name, val)
                self.bridge.publish_device_online(dev, True)
            except Exception as exc:
                log.warning("device %s: %s", dev.name, exc)
                self.bridge.publish_device_online(dev, False)
                if driver is not None:
                    try:
                        driver.close()
                    except Exception:
                        pass
                    driver = None
            time.sleep(dev.poll_ms / 1000.0)

    def _on_mqtt_message(self, client, userdata, msg):
        base = f"{self.cfg.base_topic}/"
        if not msg.topic.startswith(base):
            return
        rest = msg.topic[len(base):]
        try:
            dev_id, _, reg_name = rest.split("/", 2)
        except ValueError:
            return
        dev = next((d for d in self.cfg.devices if d.id == dev_id), None)
        if not dev:
            return
        reg = next((r for r in dev.registers if r.name == reg_name), None)
        if not reg or not reg.writeable:
            return
        payload = msg.payload.decode()
        if payload in ("ON", "True", "1"):
            value = True
        elif payload in ("OFF", "False", "0"):
            value = False
        else:
            try:
                value = float(payload)
            except ValueError:
                value = payload
        try:
            driver = make_driver(dev)
            driver.write(reg, value)
            driver.close()
        except Exception as exc:
            log.warning("write %s/%s failed: %s", dev.name, reg.name, exc)


def run(config_path: str):
    run_config(Config.load(config_path))


def run_config(cfg: Config):
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    daemon = Daemon(cfg)
    daemon.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        daemon.stop()
