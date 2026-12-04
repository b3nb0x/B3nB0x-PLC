"""B3nB0x-PLC app entry point: app options + Supervisor MQTT service -> b3nb0x-plcd."""
from __future__ import annotations

import json
import logging
import os
import shutil
import sys
import tempfile
import urllib.request

import yaml

OPTIONS = "/data/options.json"
USER_CONFIG = "/config/b3nb0x-plc.yaml"
EXAMPLE = "/opt/b3nb0x-plc/b3nb0x-plc.example.yaml"

log = logging.getLogger("b3nb0x_plc.app")


def supervisor_mqtt(token: str | None, url: str = "http://supervisor/services/mqtt") -> dict | None:
    """MQTT credentials from the Supervisor (Mosquitto app), or None."""
    if not token:
        return None
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.load(resp).get("data") or None
    except Exception as exc:  # 400 = no MQTT service, or Supervisor unreachable
        log.debug("Supervisor MQTT service not available: %s", exc)
        return None


def mqtt_settings(options: dict, service: dict | None) -> dict:
    """host/port/username/password: app options win, else the MQTT service. Raises if neither."""
    if options.get("mqtt_host"):
        return {"host": options["mqtt_host"],
                "port": int(options.get("mqtt_port") or 1883),
                "username": options.get("mqtt_username") or "",
                "password": options.get("mqtt_password") or ""}
    if service and service.get("host"):
        return {"host": service["host"],
                "port": int(service.get("port") or 1883),
                "username": service.get("username") or "",
                "password": service.get("password") or ""}
    raise RuntimeError(
        "Kein MQTT-Broker gefunden. Installiere die Mosquitto-App oder trage "
        "mqtt_host (und ggf. Benutzer/Passwort) in den App-Optionen ein.")


def merge(user: dict, options: dict, mqtt: dict) -> dict:
    """User yaml (devices, homeassistant_discovery) + app-managed MQTT connection."""
    cfg = dict(user or {})
    cfg["mqtt"] = {**(cfg.get("mqtt") or {}), **mqtt,
                   "base_topic": options.get("base_topic") or "b3nb0x_plc"}
    cfg.setdefault("devices", [])
    return cfg


def main() -> int:
    with open(OPTIONS, encoding="utf-8") as fh:
        options = json.load(fh)
    # Must run before b3nb0x_plc.daemon.run(), whose basicConfig is then a no-op.
    logging.basicConfig(level=options.get("log_level", "info").upper(),
                        format="%(asctime)s %(name)s %(levelname)s %(message)s", stream=sys.stdout)

    if not os.path.exists(USER_CONFIG):
        shutil.copyfile(EXAMPLE, USER_CONFIG)
        log.warning("%s angelegt (Beispiel). Bitte Geräte eintragen und die App neu starten.",
                    USER_CONFIG)
    with open(USER_CONFIG, encoding="utf-8") as fh:
        user = yaml.safe_load(fh) or {}

    service = None if options.get("mqtt_host") else supervisor_mqtt(os.environ.get("SUPERVISOR_TOKEN"))
    try:
        mqtt = mqtt_settings(options, service)
    except RuntimeError as exc:
        log.error("%s", exc)
        return 1
    log.info("MQTT %s:%s (%s), base_topic %s, %d Gerät(e)", mqtt["host"], mqtt["port"],
             "App-Optionen" if options.get("mqtt_host") else "Mosquitto-App",
             options.get("base_topic"), len(user.get("devices") or []))

    fd, path = tempfile.mkstemp(prefix="b3nb0x-plc-", suffix=".yaml")  # holds the password: 0600, not in /config
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        yaml.safe_dump(merge(user, options, mqtt), fh, allow_unicode=True, sort_keys=False)

    from b3nb0x_plc import daemon
    try:
        cfg = daemon.Config.load(path)
    finally:
        os.unlink(path)  # password only lives in memory from here on
    daemon.run_config(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
