# PLC-Bridge - Schnellstart

Willkommen bei PLC-Bridge! Diese Anleitung führt dich durch die ersten Schritte.

## 1. Konfiguration anpassen

```bash
sudo nano /etc/plcbridge/plcbridge.yaml
```

### Beispiel: Modbus-Gerät

```yaml
mqtt:
  host: localhost
  port: 1883
  base_topic: plcbridge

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
sudo systemctl enable --now plcbridge
sudo systemctl status plcbridge
```

## 3. Logs ansehen

```bash
# Live-Logs
sudo journalctl -u plcbridge -f

# Letzte 50 Zeilen
sudo journalctl -u plcbridge -n 50
```

## 4. MQTT testen

```bash
# Alle Topics abonnieren
mosquitto_sub -h localhost -t 'plcbridge/#' -v
```

Erwartete Ausgabe:
```
plcbridge/energy_meter/power {"value": 1234}
plcbridge/energy_meter/voltage {"value": 230.5}
plcbridge/energy_meter/status online
```

## 5. Ohne Hardware testen (Simulator)

```bash
# Terminal 1: Simulator starten
plcbridge-sim --modbus-port 5020

# Terminal 2: Config anpassen auf 127.0.0.1:5020
# Terminal 3: MQTT beobachten
mosquitto_sub -h localhost -t 'plcbridge/#' -v
```

## 6. Web-Interfaces

| Interface | Befehl | URL |
|-----------|--------|-----|
| Engineering Editor | `plcbridge-eng --port 8080` | http://localhost:8080 |
| HMI Dashboard | `plcbridge-hmi` | http://localhost:8088 |

### Engineering Editor
- IEC 61131-3 ST Editor
- Live-Variable Watch
- Soft-Runtime zum Testen

### HMI Dashboard
- Live-Werte anzeigen
- Schalter/Taster
- MQTT-over-WebSocket

## 7. Nützliche Befehle

```bash
# Hilfe anzeigen
plcbridge --help
plcbridge quickstart          # Diese Anleitung
plcbridge welcome             # Willkommensnachricht

# Simulator
plcbridge-sim --modbus-port 5020

# Service steuern
sudo systemctl start plcbridge
sudo systemctl stop plcbridge
sudo systemctl restart plcbridge
sudo systemctl status plcbridge

# MQTT testen
mosquitto_sub -h localhost -t 'plcbridge/#' -v
mosquitto_pub -h localhost -t 'plcbridge/set' -m '{"device":"test","value":123}'
```

## 8. Home Assistant Integration

PLC-Bridge sendet automatisch Home Assistant Discovery Nachrichten.

1. MQTT Integration in Home Assistant aktivieren
2. Geräte erscheinen automatisch unter "Einstellungen → Geräte & Dienste"
3. Oder manuell in `configuration.yaml`:

```yaml
mqtt:
  sensor:
    - name: "Power"
      state_topic: "plcbridge/energy_meter/power"
      unit_of_measurement: "W"
      value_template: "{{ value_json.value }}"
```

## 9. Node-RED Integration

1. Node-RED Palette installieren: `node-red-contrib-plcbridge`
2. Oder direkt aus diesem Paket: `/usr/share/node-red/plcbridge/`
3. Nodes: `plcbridge-in` (lesen) und `plcbridge-out` (schreiben)

## 10. Fehlerbehebung

| Problem | Lösung |
|---------|--------|
| Service startet nicht | `sudo journalctl -u plcbridge -n 50` prüfen |
| Keine MQTT Verbindung | `sudo systemctl status mosquitto` prüfen |
| Modbus Fehler | IP/Port in Config prüfen, `ping <ip>` testen |
| S7 Fehler | `pip3 install python-snap7` installieren |
| Permission denied | `sudo usermod -a -G plcbridge $USER` |

## Support

- GitHub Issues: https://github.com/b3n-secu/plcbridge/issues
- Dokumentation: https://github.com/b3n-secu/plcbridge/tree/main/docs
