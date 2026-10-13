# PLC-Bridge Appliance (Debian-Live-Image)

Erzeugt ein bootfähiges Debian-Image mit PLC-Bridge, mosquitto, Node-RED und
Home-Assistant-Container-Unterstützung vorinstalliert.

## Bauen (auf einem Debian-System)

```bash
sudo apt install live-build
cd appliance
sudo lb build          # erzeugt live-image-amd64.hybrid.iso
```

Anschließend: ISO auf USB sticken (`dd`/Ventoy) oder als VM-Image nutzen.

## Inhalt

| Datei | Zweck |
|---|---|
| `config/` | live-build-Konfiguration (Debian 12 bookworm) |
| `config/package-lists/plcbridge.list.chroot` | Pakete für die Appliance |
| `config/hooks/live/9000-plcbridge.hook.chroot` | aktiviert Services, legt plcbridge-User an |
| `config/includes.chroot/etc/plcbridge/plcbridge.yaml` | Default-Konfiguration |
| `config/includes.chroot/etc/plcbridge/motion/` | Motion-Profile (EtherCAT/Profinet) |

## Services in der Appliance

- `plcbridge.service` — Kern-Daemon (S7/Modbus → MQTT → HA-Discovery)
- `mosquitto.service` — MQTT-Broker (nur localhost + LAN, keine öffentliche Freigabe)
- `nodered.service` — Node-RED mit plcbridge-Palette
- `plcbridge-eng.service` — Engineering-Editor unter `http://<appliance-ip>:8080`

## Sicherheitshinweise

- Der Appliance-Dienst lauscht nur im lokalen Netz — keine Portfreigaben nach außen
- SSH ist deaktiviert; Konsole/Wartung über physikalischen Zugang oder konfigurierten LAN-Zugang
- Für Motion-Applikationen: `linux-image-rt-amd64` (PREEMPT_RT) verwenden
