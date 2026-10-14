# Architektur

## Übersicht

```
        ┌─────────────────────────────── Linux Host ─────────────────────────────┐
        │                                                                          │
 LOGO! ─┤ S7comm (snap7)   ┌──────────────┐   MQTT (mosquitto)   ┌─────────────┐ │
 S7 ────┤ Modbus TCP       │ plcbridged   │◄────────────────────►│ Home Assist.│ │
 Energi─┤ OPC UA (Roadmap) │  (core)      │  HA-Discovery         │ Node-RED    │ │
 meter  │                  └──────┬───────┘  plcbridge/<dev>/<r> │ openHAB     │ │
        │                         │                            └─────────────┘ │
        │                 ┌───────▼────────┐                                   │
        │                 │ plcbridge-sim  │  Soft-SPS (Modbus-Server,         │
        │                 │                │  S7-VM-Emulator) für Entwicklung   │
        │                 └────────────────┘                                   │
        └──────────────────────────────────────────────────────────────────────┘
```

## Komponenten

### plcbridge-core (`src/core/`)
- `config.py` — YAML-Schema: Devices (S7/Modbus), Register (Area, Offset, Kind, Scale, HA-Typ)
- `driver.py` — `S7Driver` (snap7, inkl. LOGO!-LogoMode-VM-Adressierung) und `ModbusDriver` (pymodbus); codec-Funktionen für bool/byte/int16/uint16/word/int32/real
- `mqtt.py` — MQTT-Bridge: State-Topics `plcbridge/<device>/<register>` (retained), Command-Topics `plcbridge/<device>/set/<register>`, Home-Assistant-Discovery `homeassistant/<domain>/<device>/<register>/config`
- `daemon.py` — ein Poll-Thread pro Device, Reconnect-Logik, Online-Status-Topic, MQTT-Command-Handler
- `sim.py` — Soft-SPS: Modbus-TCP-Server mit wandernden Werten + 850-Byte-VM-Image (LOGO!)

### plcbridge-nodered (`src/nodered/`)
Node-RED-Paletten-Paket `node-red-contrib-plcbridge`:
- `plcbridge-in` — abonniert ein Register, `msg.payload` = Wert
- `plcbridge-out` — schreibt ein Register via `set`-Topic

### plcbridge-hass (`src/hass/custom_components/plcbridge/`)
Custom Component (HACS-fähig), Domain `plcbridge`. Die Discovery der eigentlichen
Entitäten macht der Daemon selbst (MQTT Discovery), die Integration ergänzt
Config-Flow und einen Status-Sensor (`plcbridge/+/status`).

### Paketierung (`packaging/`)
- `build.sh` — fpm-basiert: erzeugt `.deb`, `.rpm`, `.pkg.tar.zst` aus einem gemeinsamen Stage-Tree
- `PKGBUILD` — natives Arch-Paket
- `plcbridge.spec` — natives Fedora/RPM-Spec
- `plcbridge.service` — systemd-Unit mit Hardening, User `plcbridge`, Config `/etc/plcbridge/`

## Datenfluss (Beispiel)
1. `plcbridged` pollt LOGO! `VM 500` (word, ×0.1) alle 500 ms
2. Wert → `plcbridge/logo_0ba8/M1` (retained, JSON `{"value": 21.7}`)
3. Discovery → `homeassistant/sensor/logo_0ba8/M1/config` → HA zeigt `logo_0ba8 M1` mit `°C`
4. Schaltbefehl HA → `plcbridge/logo_0ba8/set/Q1` = `ON` → `S7Driver.write()` setzt VM 824.0

## Erweiterungsplan
- **plcbridge-eng**: Web-Engineering-UI, IEC 61131-3 ST, matiec-Compiler, Beremiz-Runtime als Soft-SPS
- **Profinet**: p-net (Profinet-Device), GSDML-Werkzeuge
- **Motion**: IgH-EtherCAT-Master-Anbindung als SimoDrive-/Sinamics-Ersatz
- **OPC UA**: open62541-Server im Daemon
