# PLC-Bridge RPM — Installation & Test

Paket: `plcbridge-0.1.0-1.noarch.rpm` (24 KB, 32 Dateien, noarch)

## Installation (Fedora / RHEL / CentOS / openSUSE)

```bash
# Abhängigkeiten (falls dnf sie nicht automatisch auflöst):
sudo dnf install python3-pyyaml python3-paho-mqtt python3-pymodbus python3-snap7

# Installation:
sudo dnf install ./plcbridge-0.1.0-1.noarch.rpm
# bzw. auf älteren Systemen:
sudo rpm -ivh plcbridge-0.1.0-1.noarch.rpm
```

Das `%post`-Scriptlet legt automatisch den Systemuser `plcbridge` an.

## Was installiert wird

| Pfad | Inhalt |
|---|---|
| `/usr/bin/plcbridge` | Daemon-Startskript |
| `/usr/bin/plcbridge-sim` | Soft-SPS-Simulator |
| `/usr/bin/plcbridge-eng` | Engineering-Webserver (ST-Editor) |
| `/usr/bin/plcbridge-hmi` | Web-HMI-Dashboard |
| `/usr/lib/plcbridge/plcbridge/` | Kern-Python-Paket |
| `/usr/lib/plcbridge/plcbridge_eng/` | Engineering-Modul (Parser + Runtime) |
| `/etc/plcbridge/plcbridge.yaml.example` | Beispielkonfiguration |
| `/usr/lib/systemd/system/plcbridge.service` | systemd-Unit (hardened) |
| `/usr/share/node-red/plcbridge/` | Node-RED-Paletten-Dateien |
| `/usr/share/hass-custom-components/plcbridge/` | Home-Assistant-Integration |
| `/usr/share/plcbridge/hmi.py` | HMI-Server |
| `/var/lib/plcbridge/` | Runtime-Datenverzeichnis |

## Erster Test

```bash
# 1. Konfiguration anlegen (erstmal ohne echte SPS: Simulator)
sudo cp /etc/plcbridge/plcbridge.yaml.example /etc/plcbridge/plcbridge.yaml
sudo editor /etc/plcbridge/plcbridge.yaml   # Geräte-IPs anpassen

# 2. Ohne Hardware testen — Simulator starten:
plcbridge-sim --modbus-port 1502 &
# in der Config ein Modbus-Gerät auf 127.0.0.1:1502 eintragen

# 3. Daemon starten:
sudo systemctl enable --now plcbridge
systemctl status plcbridge
journalctl -u plcbridge -f          # Live-Log

# 4. Engineering-Editor öffnen:  http://127.0.0.1:8080
plcbridge-eng --port 8080

# 5. HMI öffnen:  http://127.0.0.1:8088
plcbridge-hmi --port 8088
```

## MQTT prüfen

```bash
sudo dnf install mosquitto
mosquitto_sub -t 'plcbridge/#' -v   # sieht State- und Discovery-Nachrichten
```

## Deinstallation

```bash
sudo dnf remove plcbridge      # stoppt & deaktiviert den Service (preun)
```

## Bekannte Hinweise

- **noarch**: läuft auf x86_64 und aarch64
- Bei fehlendem `python3-snap7` in deiner Distro: `pip3 install --user python-snap7` und in der
  Unit den Pfad ergänzen — der Daemon lädt snap7 lazy, Modbus funktioniert ohne
- Das RPM ist unsigned (Testbuild); bei aktivierter `rpmostree`/Strict-GPG-Prüfung
  ggf. `--nogpgcheck` verwenden
