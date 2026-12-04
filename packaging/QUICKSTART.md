# B3nB0x-PLC - Schnellstart

Willkommen bei B3nB0x-PLC! Diese Anleitung führt dich durch die ersten Schritte.

## 1. Konfiguration anpassen

```bash
sudo nano /etc/b3nb0x-plc/b3nb0x-plc.yaml
```

### Beispiel: Modbus-Gerät

```yaml
mqtt:
  host: localhost
  port: 1883
  base_topic: b3nb0x_plc

devices:
  - name: energy_meter
    type: modbus
    host: 192.168.1.100
    port: 502
    unit_id: 1
    poll_ms: 1000
    registers:
      - { name: "power", offset: 0, kind: "uint16", scale: 1, hatype: "sensor", unit: "W" }
      - { name: "voltage", offset: 2, kind: "uint16", scale: 0.1, hatype: "sensor", unit: "V" }
```

### Beispiel: S7-1500 (Siemens)

```yaml
devices:
  - name: s7_1500
    type: s7
    host: 192.168.1.20
    rack: 0
    slot: 1
    poll_ms: 500
    registers:
      - { name: "DB1,temp", area: "DB", db: 1, offset: 0, kind: "real", hatype: "sensor", unit: "°C" }
```

### Beispiel: LOGO! 8

```yaml
devices:
  - name: logo_0ba8
    type: s7
    host: 192.168.1.10
    rack: 1
    slot: 1
    logo_mode: true
    poll_ms: 500
    registers:
      - { name: "I1", area: "VM", offset: 0, kind: "bool", hatype: "binary_sensor" }
      - { name: "Q1", area: "VM", offset: 824, kind: "bool", hatype: "switch" }
```

## 2. Service starten

```bash
sudo systemctl enable --now b3nb0x-plc
sudo systemctl status b3nb0x-plc
```

## 3. Logs ansehen

```bash
# Live-Logs
sudo journalctl -u b3nb0x-plc -f

# Letzte 50 Zeilen
sudo journalctl -u b3nb0x-plc -n 50
```

## 4. MQTT testen

```bash
# Alle Topics abonnieren
mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v
```

Erwartete Ausgabe:
```
b3nb0x_plc/energy_meter/power {"value": 1234}
b3nb0x_plc/energy_meter/voltage {"value": 230.5}
b3nb0x_plc/energy_meter/status online
```

## 5. Ohne Hardware testen (Simulator)

```bash
# Terminal 1: Simulator starten
b3nb0x-plc-sim --modbus-port 5020

# Terminal 2: Config anpassen auf 127.0.0.1:5020
# Terminal 3: MQTT beobachten
mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v
```

## 6. Web-Interfaces

| Interface | Befehl | URL |
|-----------|--------|-----|
| Engineering Editor | `b3nb0x-plc-eng --port 8080` | http://localhost:8080 |
| HMI Dashboard | `b3nb0x-plc-hmi` | http://localhost:8088 |

### Engineering Editor
- IEC 61131-3 ST Editor
- Live-Variable Watch
- Soft-Runtime zum Testen

### HMI Dashboard
- Live-Werte anzeigen
- Schalter/Taster
- MQTT-over-WebSocket

## 7. 🔄 Import & Discovery (NEU!)

### Home Assistant Konfiguration importieren

Wenn du bereits Home Assistant mit Modbus-Integration nutzt (z.B. aus dem
[Controll_Logo](https://github.com/b3n-secu/Controll_Logo) Projekt), kannst du
diese direkt importieren:

```bash
# Einzelne Datei importieren
b3nb0x-plc import-ha /pfad/zu/modbus.yaml -o /etc/b3nb0x-plc/b3nb0x-plc.yaml

# Ganzes Controll_Logo Projekt importieren (alle YAML-Dateien)
b3nb0x-plc convert-logo ~/Controll_Logo/"Logo Modbus/" -o /etc/b3nb0x-plc/b3nb0x-plc.yaml
```

**Was wird konvertiert:**
- `sensors:` → B3nB0x-PLC Register (lesbar)
- `binary_sensors:` → Boolean Register (lesbar)
- `switches:` → Boolean Register (lesbar + schreibbar)
- `scale`, `offset`, `unit_of_measurement` werden übernommen
- LOGO! Geräte (Port 510) werden automatisch erkannt

### Netzwerk-Scan nach LOGO!/Modbus/S7 Geräten

```bash
# Einzelne IP scannen
b3nb0x-plc discover 192.168.178.201

# Ganzes Subnetz scannen
b3nb0x-plc discover 192.168.178.0/24

# Mehrere Ziele
b3nb0x-plc discover 192.168.178.0/24 192.168.1.0/24

# Mit Ausgabe-Datei (generiert Config-Template)
b3nb0x-plc discover 192.168.178.0/24 -o /etc/b3nb0x-plc/b3nb0x-plc.yaml
```

**Erkannte Ports:**
- `510` → LOGO! Modbus (mit `logo_mode: true`)
- `502` → Standard Modbus TCP
- `102` → S7 (Siemens, inkl. LOGO! S7)

### Beispiel: Kompletter Workflow

```bash
# 1. Bestehende HA-Config importieren
b3nb0x-plc import-ha ~/Controll_Logo/"Logo Modbus/Logo_modbus.yaml" \
  -o /etc/b3nb0x-plc/b3nb0x-plc.yaml

# 2. Service neu starten
sudo systemctl restart b3nb0x-plc

# 3. Werte beobachten
mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v
```

## 8. 🌐 REST API Bridge (NEU! v0.2.0)

B3nB0x-PLC bietet eine **REST API** für OPC-UA und PLC-Werte -
inspiriert von [opc-blockly-Bridge](https://github.com/oscarfonseca/opc-blockly-Bridge).

### Starten

```bash
# REST API Bridge starten (Port 8089)
b3nb0x-plc-rest-api

# Oder mit Optionen
b3nb0x-plc-rest-api --port 8089 --host 0.0.0.0

# Mit OPC-UA Server verbinden
b3nb0x-plc-rest-api --opcua opc.tcp://192.168.1.100:4840

# Mehrere OPC-UA Server
b3nb0x-plc-rest-api --opcua opc.tcp://192.168.1.100:4840 --opcua opc.tcp://192.168.1.101:4840

# Alternativ über CLI
b3nb0x-plc rest-api --port 8089
```

### API Endpoints

| Methode | Endpoint | Beschreibung |
|---------|----------|--------------|
| GET | `/api/health` | Health Check |
| GET | `/api/devices` | Alle Geräte auflisten |
| GET | `/api/values` | Alle aktuellen Werte |
| GET | `/api/value/{device}/{register}` | Einzelnen Wert lesen |
| POST | `/api/value/{device}/{register}` | Einzelnen Wert schreiben |
| GET | `/api/opc/read?nodeId={id}` | OPC-UA Node lesen (blockly-style) |
| POST | `/api/opc/write` | OPC-UA Node schreiben (blockly-style) |
| GET | `/api/blockly/blocks` | Blockly Block-Definitionen |
| POST | `/api/blockly/execute` | Blockly Programm ausführen |

### Beispiele

```bash
# Health Check
curl http://localhost:8089/api/health

# Alle Geräte
curl http://localhost:8089/api/devices

# Alle Werte
curl http://localhost:8089/api/values

# Einzelnen Wert lesen
curl http://localhost:8089/api/value/logo_1/temperature

# Einzelnen Wert schreiben
curl -X POST http://localhost:8089/api/value/logo_1/relay \
  -H "Content-Type: application/json" \
  -d '{"value": true}'

# OPC-UA Read (blockly-style)
curl 'http://localhost:8089/api/opc/read?nodeId=ns=2;i=1001'

# OPC-UA Write (blockly-style)
curl -X POST http://localhost:8089/api/opc/write \
  -H "Content-Type: application/json" \
  -d '{"nodeId":"ns=2;i=1001","value":42}'
```

### OPC-UA Client (einzelner Node)

```bash
# OPC-UA Node lesen
b3nb0x-plc opcua opc.tcp://192.168.1.100:4840 ns=2;i=1001

# OPC-UA Node schreiben
b3nb0x-plc opcua opc.tcp://192.168.1.100:4840 ns=2;i=1001 42
```

### Blockly Integration

Die REST API ist **Blockly-kompatibel** für visuelle Programmierung:

1. Blockly-Blöcke abrufen: `GET /api/blockly/blocks`
2. Blöcke: `b3nb0x_plc_read`, `b3nb0x_plc_write`, `opcua_read`, `opcua_write`
3. CORS aktiviert für Web-Apps

### Systemd Service (optional)

```ini
# /etc/systemd/system/b3nb0x-plc-rest-api.service
[Unit]
Description=B3nB0x-PLC REST API Bridge
After=network.target b3nb0x-plc.service

[Service]
Type=simple
ExecStart=/usr/bin/b3nb0x-plc-rest-api --port 8089
Restart=on-failure
User=b3nb0x-plc

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now b3nb0x-plc-rest-api
```

## 9. 🖥️ Modernes Web Dashboard (NEU! v0.4.0)

B3nB0x-PLC hat ein **modernes Web Dashboard** mit Modul-Verwaltung!

### Starten

```bash
# Web Dashboard starten (Port 8090)
b3nb0x-plc-web

# Oder über CLI
b3nb0x-plc web --port 8090
```

### Features

- 🌙 **Dark/Light Mode** - Automatisch oder manuell umschaltbar
- 📱 **Responsive** - Funktioniert auf Desktop, Tablet & Mobile
- 🎨 **Modernes Design** - Karten, Animationen, Status-Badges
- 🔍 **Suche & Filter** - Module schnell finden
- ⚡ **Live Updates** - Status aktualisiert sich automatisch

### Module verwalten

Über das Dashboard können alle Module **aktiviert/deaktiviert** werden:

| Kategorie | Module |
|-----------|--------|
| ⚙️ Core | Core Daemon (immer aktiv) |
| 🔌 Connectivity | MQTT Bridge, OPC-UA Server, OPC-UA Client |
| 🖥️ UI | Web Dashboard, HMI, Engineering Editor, REST API |
| 🔗 Integration | Node-RED, Home Assistant, openHAB |
| 🛠️ Tools | Simulator, Sniffer, Discovery, HA Import |

### CLI Module-Verwaltung

```bash
# Alle Module anzeigen
b3nb0x-plc modules list

# System Status
b3nb0x-plc modules status

# Modul aktivieren
b3nb0x-plc modules enable rest-api

# Modul deaktivieren
b3nb0x-plc modules disable rest-api
```

### API für Module

```bash
# Status API
curl http://localhost:8090/api/status

# Module auflisten
curl http://localhost:8090/api/modules

# Modul aktivieren
curl -X POST http://localhost:8090/api/modules/rest-api/enable \
  -d '{"config":{"port":8089}}'

# Modul deaktivieren
curl -X POST http://localhost:8090/api/modules/rest-api/disable
```

## 10. Nützliche Befehle

```bash
# Hilfe anzeigen
b3nb0x-plc --help
b3nb0x-plc quickstart          # Diese Anleitung
b3nb0x-plc welcome             # Willkommensnachricht

# Simulator
b3nb0x-plc-sim --modbus-port 5020

# Service steuern
sudo systemctl start b3nb0x-plc
sudo systemctl stop b3nb0x-plc
sudo systemctl restart b3nb0x-plc
sudo systemctl status b3nb0x-plc

# MQTT testen
mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v
mosquitto_pub -h localhost -t 'b3nb0x-plc/set' -m '{"device":"test","value":123}'
```

## 8. Home Assistant Integration

B3nB0x-PLC sendet automatisch Home Assistant Discovery Nachrichten.

1. MQTT Integration in Home Assistant aktivieren
2. Geräte erscheinen automatisch unter "Einstellungen → Geräte & Dienste"
3. Oder manuell in `configuration.yaml`:

```yaml
mqtt:
  sensor:
    - name: "Power"
      state_topic: "b3nb0x_plc/energy_meter/power"
      unit_of_measurement: "W"
      value_template: "{{ value_json.value }}"
```

## 9. Node-RED Integration

1. Node-RED Palette installieren: `node-red-contrib-b3nb0x-plc`
2. Oder direkt aus diesem Paket: `/usr/share/node-red/b3nb0x-plc/`
3. Nodes: `b3nb0x-plc-in` (lesen) und `b3nb0x-plc-out` (schreiben)

## 10. Fehlerbehebung

| Problem | Lösung |
|---------|--------|
| Service startet nicht | `sudo journalctl -u b3nb0x-plc -n 50` prüfen |
| Keine MQTT Verbindung | `sudo systemctl status mosquitto` prüfen |
| Modbus Fehler | IP/Port in Config prüfen, `ping <ip>` testen |
| S7 Fehler | `pip3 install python-snap7` installieren |
| Permission denied | `sudo usermod -a -G b3nb0x-plc $USER` |

## Support

- GitHub Issues: https://github.com/b3nb0x/B3nB0x-PLC/issues
- Dokumentation: https://github.com/b3nb0x/B3nB0x-PLC/tree/main/docs
