# B3nB0x-PLC Appliance (Debian-Live-Image)

Erzeugt ein bootfähiges Debian-Image mit B3nB0x-PLC, mosquitto, Node-RED und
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
| `config/package-lists/b3nb0x-plc.list.chroot` | Pakete für die Appliance |
| `config/hooks/live/9000-b3nb0x-plc.hook.chroot` | aktiviert Services, legt b3nb0x-plc-User an |
| `config/includes.chroot/etc/b3nb0x-plc/b3nb0x-plc.yaml` | Default-Konfiguration |
| `config/includes.chroot/etc/b3nb0x-plc/motion/` | Motion-Profile (EtherCAT/Profinet) |

## Services in der Appliance

- `b3nb0x-plc.service` — Kern-Daemon (S7/Modbus → MQTT → HA-Discovery)
- `mosquitto.service` — MQTT-Broker (nur localhost + LAN, keine öffentliche Freigabe)
- `nodered.service` — Node-RED mit b3nb0x-plc-Palette
- `b3nb0x-plc-eng.service` — Engineering-Editor unter `http://<appliance-ip>:8080`

## Sicherheitshinweise

- Der Appliance-Dienst lauscht nur im lokalen Netz — keine Portfreigaben nach außen
- SSH ist deaktiviert; Konsole/Wartung über physikalischen Zugang oder konfigurierten LAN-Zugang
- Für Motion-Applikationen: `linux-image-rt-amd64` (PREEMPT_RT) verwenden
