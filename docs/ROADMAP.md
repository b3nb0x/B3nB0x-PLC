# Roadmap

## v0.1 — MVP (fertig)
- [x] Core-Daemon: S7 (snap7) + Modbus-TCP-Polling → MQTT
- [x] Home-Assistant-MQTT-Discovery (sensor, binary_sensor, switch, light)
- [x] LOGO!-LogoMode-VM-Adressierung
- [x] Node-RED-Nodes (in/out)
- [x] HA-Custom-Component mit Config-Flow
- [x] Soft-SPS-Simulator (Modbus-Server + VM-Image)
- [x] Paketierung: deb / rpm / PKGBUILD, systemd-Unit mit Hardening
- [x] Tests für Codec + Config-Loader + End-to-End

## v0.2 — Stabilisierung (fertig)
- [x] **VM-Sniffer** (`b3nb0x_plc.sniff`): findet LOGO!-Adressen live, erzeugt YAML-Snippets
- [x] **CI** (`.github/workflows/ci.yml`): Tests (Py 3.11–3.13), fpm-Paketbau, Node-Syntaxcheck
- [x] **openHAB-Generator** (`b3nb0x_plc.openhab`): `.things`/`.items` aus Bridge-YAML

## v0.3 — Engineering (fertig als v1-Teilmenge)
- [x] **b3nb0x-plc-eng** (`src/eng/`): ST-Tokenizer/Parser (Teilmenge IEC 61131-3:
      Zuweisungen, Arithmetik, Vergleiche, AND/OR/XOR/NOT, IF/ELSIF/ELSE)
- [x] **Soft-Runtime**: Zyklaus-Interpreter mit Prozessabbild, Thread mit einstellbarem Zyklus
- [x] **Web-Editor** (`server.py`): REST (program/start/stop/image), Live-Watch-Tabelle
- [ ] Vollständige IEC-61131-3-Sprachen (KOP/FUP → via Beremiz-Import)
- [ ] matiec-Compiler-Backend als alternative Codeerzeugung

## v0.4 — Feldbus & Motion (fertig als Skelett)
- [x] **OPC-UA-Server** (`b3nb0x_plc.opcua`, asyncua optional, loopback-only)
- [x] **Motion-Skelett** (`b3nb0x_plc.motion`): `MotionDriver`-Schnittstelle, EtherCAT (IgH/pyecm) und Profinet (p-net) als Treiber, `docs/MOTION.md`
- [ ] IgH-Kernelmodul-Integration + systemd-Template-Unit
- [ ] LinuxCNC-Bridge

## v0.5 — Ökosystem (fertig als Gerüst)
- [x] **Appliance** (`appliance/`): live-build-Debian-Konfiguration (bookworm), Paketliste, Chroot-Hook, Default-Konfig
- [x] **Web-HMI** (`src/hmi/`): MQTT-over-WebSocket-Dashboard mit Live-Werten und Toggle-Steuerung
- [ ] OPC-UA-Discovery-Integration im HA
- [ ] SCADA-Historisierung (InfluxDB/VictoriaMetrics-Sink)
