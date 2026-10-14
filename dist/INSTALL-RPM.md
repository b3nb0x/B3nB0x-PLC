# PLC-Bridge RPM Installation

## Schnellstart (Fedora/RHEL/CentOS)

```bash
# Abhängigkeiten installieren
sudo dnf install python3 python3-pyyaml python3-paho-mqtt python3-pymodbus mosquitto

# Optional: python3-snap7 (für S7/LOGO! Unterstützung)
# Auf Fedora: sudo dnf install python3-snap7
# Oder via pip: pip3 install --user python-snap7

# RPM installieren
sudo dnf install ./plcbridge-0.1.0-2.noarch.rpm

# Service aktivieren und starten
sudo systemctl enable --now plcbridge

# Status prüfen
sudo systemctl status plcbridge
```

## Installation auf Ubuntu/Debian

```bash
# Abhängigkeiten installieren
sudo apt install python3 python3-yaml python3-paho-mqtt python3-pymodbus mosquitto
pip3 install --break-system-packages python-snap7

# RPM installieren (mit --nodeps wegen unterschiedlicher Paketnamen)
sudo rpm -ivh --nodeps ./plcbridge-0.1.0-2.noarch.rpm

# Service aktivieren und starten
sudo systemctl enable --now plcbridge
```

## Konfiguration

Die Konfiguration liegt unter `/etc/plcbridge/plcbridge.yaml`.
Bei der Installation wird automatisch eine Beispiel-Konfiguration erstellt.

```bash
# Konfiguration bearbeiten
sudo nano /etc/plcbridge/plcbridge.yaml

# Service neu starten
sudo systemctl restart plcbridge
```

## Verwendung

```bash
# Haupt-Daemon (als Service)
sudo systemctl start plcbridge

# Simulator starten (zum Testen)
plcbridge-sim --modbus-port 5020

# Engineering Editor (Web-UI auf Port 8080)
plcbridge-eng --port 8080

# HMI Dashboard (Web-UI auf Port 8088)
plcbridge-hmi

# CLI Hilfe
plcbridge --help
```

## MQTT Topics

Nach dem Start werden folgende Topics publiziert:

```
plcbridge/<device>/<register>     {"value": <wert>}
plcbridge/<device>/status         online|offline
```

Mit `mosquitto_sub` testen:
```bash
mosquitto_sub -h localhost -t 'plcbridge/#' -v
```

## Deinstallation

```bash
sudo systemctl stop plcbridge
sudo systemctl disable plcbridge
sudo rpm -e plcbridge        # Fedora/RHEL
# oder
sudo apt remove plcbridge    # Ubuntu (nach rpm -e)
```

## Bekannte Hinweise

- **noarch**: läuft auf x86_64 und aarch64
- **Python-Pfad**: Module liegen unter `/usr/lib/plcbridge/python/`, die Binaries setzen PYTHONPATH automatisch
- **Benutzer**: Der Service läuft als User `plcbridge` (wird automatisch erstellt)
- **Config**: Wird bei der Installation automatisch aus `.example` erstellt
- **OPC UA**: Optional, benötigt `python3-asyncua`
- **S7/LOGO!**: Benötigt `python-snap7` (pip install python-snap7)
