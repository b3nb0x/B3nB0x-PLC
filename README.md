# PLC-Bridge — Open-Source-Engineering- und Integrationsplattform für Siemens-Welt und Hausautomatisierung

PLC-Bridge ist eine modulare, Linux-only Software-Suite, die die praktischen Kernfunktionen
des TIA Portal / Step-7-Ökosystems für die Open-Source-Welt nachbaut:

- **SPS-Anbindung** (S7-300/400/1200/1500, LOGO! 0BA7/0BA8) über S7comm, Modbus, OPC UA
- **Home Assistant / Node-RED / openHAB / MQTT-Integration** mit automatischer Entity-Discovery
- **Soft-SPS-Simulator** zum Entwickeln ohne Hardware
- **Engineering-Frontend** (Web, IEC 61131-3 ST via matiec/Beremiz — Roadmap)
- **Motion/EtherCAT-Anbindung** als SimoDrive-Alternative (LinuxCNC/IgH — Roadmap)

Siehe `docs/` für Architektur, Rechtliches und Roadmap.

## Module

| Paket | Inhalt |
|---|---|
| `plcbridge-core` | Daemon `plcbridged`: Polling-Brücke S7/Modbus → MQTT, Home-Assistant-Discovery, OPC-UA-Spiegel |
| `plcbridge-sniff` | LOGO!-VM-Sniffer: findet Adressen live, erzeugt YAML-Snippets |
| `plcbridge-openhab` | Generator für openHAB `.things`/`.items` aus der Bridge-YAML |
| `plcbridge-nodered` | Node-RED-Paletten-Paket (plcbridge-in / plcbridge-out) |
| `plcbridge-hass` | Home-Assistant-Custom-Component (HACS-fähig) |
| `plcbridge-sim` | Soft-SPS: Modbus-TCP-Server-Simulator + S7-VM-Emulator |
| `plcbridge-eng` | Engineering-Web-UI: ST-Editor (IEC 61131-3-Teilmenge) + Zyklen-Runtime (`src/eng/`) |
| `plcbridge-hmi` | Web-HMI-Dashboard (MQTT-over-WebSocket, Live-Werte + Toggle) |
| `plcbridge-motion` | Motion-Skelett: EtherCAT (IgH) / Profinet (p-net) Treiber-Schnittstelle (`docs/MOTION.md`) |
| `appliance/` | Debian-Live-Appliance (live-build): Komplett-OS mit allem Vorinstallierten |

## Schnellstart (ohne Paketbau)

```bash
pip install -r src/core/requirements.txt
PYTHONPATH=src/core python -m plcbridge.cli --config packaging/plcbridge.example.yaml
```

Engineering-Editor (ST + Soft-Runtime, http://127.0.0.1:8080):

```bash
PYTHONPATH=src/eng python -m plcbridge_eng.server --port 8080
```

Web-HMI (http://127.0.0.1:8088):

```bash
python3 src/hmi/plcbridge_hmi.py
```

LOGO!-Sniffer und openHAB-Generator:

```bash
PYTHONPATH=src/core python -m plcbridge.sniff --host 192.168.0.10
PYTHONPATH=src/core python -m plcbridge.openhab --config packaging/plcbridge.example.yaml --out /tmp/oh
```

## Paketbau (Debian / Arch / Fedora)

```bash
sudo apt install fpm          # bzw. dnf install rubygem-fpm / pacman -S fpm
./packaging/build.sh          # erzeugt .deb, .pkg.tar.zst, .rpm nach dist/
```

Installierte Systemd-Einheit: `systemctl enable --now plcbridge`.

## Konfiguration

Beispiel in `packaging/plcbridge.example.yaml`. unterstützt: S7-TCP-Geräte,
Modbus-TCP-Geräte, Polling-Intervalle, MQTT-Discovery-Praefixe.

## Lizenz / Rechtliches

Eigener Code: MIT. Siemens-Protokolle (S7comm, LOGO!) sind undokumentiert und werden
über reverse-engineerte Open-Source-Bibliotheken (snap7 &c.) angesprochen —
siehe `docs/LEGAL.md`. Kein Siemens-Firmware-Anteil, keine TIA-Projektformate.

## Status

v0.1–v0.5 umgesetzt: Core-Brücke, Sniffer, Simulator, Node-RED, HA, openHAB,
Engineering-Editor mit Soft-Runtime, OPC-UA, Motion-Skelett, Web-HMI, Appliance.
Offen: KOP/FUP-Editoren, matiec-Backend, IgH-Kernelintegration — siehe `docs/ROADMAP.md`.

**Tests:** 19 (core + eng), alle grün: `cd src/core && PYTHONPATH=. python -m unittest discover -s tests`
