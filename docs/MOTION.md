# Motion & Feldbus (SimoDrive/SINAMICS-Ersatz)

## Konzept

Statt Siemens SimoDrive/SINAMICS-Firmware zu klonen, verbindet B3nB0x-PLC
offene Motion-Stacks mit der Brücke:

| Siemens-Welt | B3nB0x-PLC-Ansatz |
|---|---|
| SimoDrive 611 + SimoCom | **IgH EtherCAT-Master** + EtherCAT-fähiger Servo (z. B. LANtribe, Beckhoff AX5xxx) |
| SINAMICS + STARTER/DriveES | EtherCAT-Servo oder LinuxCNC-Setup |
| PROFINET-Teilnehmer | **p-net** (Profinet-Device-Stack, rtlabs) |
| S7-PN-Controller | Profinet-Controller über p-net/PI-Stack (Roadmap) |

## Treiber-Schnittstelle

`b3nb0x_plc/motion.py` definiert:

```python
class MotionDriver(ABC):
    def read_state() -> DriveState    # enabled, fault, velocity, position
    def write_command(cmd: DriveCommand)  # enable, target_velocity, relative_move
```

Implementierungen: `EtherCATDriver` (IgH-Master via pyecm-Wrapper),
`ProfinetDriver` (p-net). Beide sind als Skeleton lauffähig — ohne
installierten Stack arbeiten sie im Monitor-Only-Modus.

## Konfiguration

`/etc/b3nb0x-plc/motion/drive_axis1.yaml`:

```yaml
ethercat:
  master: 0
  cycle_us: 1000
  slaves:
    - name: drive_axis1
      vendor: 0x00000000
      product: 0x00000000
      pdo_out: [control_word, target_velocity]
      pdo_in: [status_word, actual_velocity]
```

## Systemeinbindung (Roadmap v0.4+)

- `b3nb0x-plc-motion@<profile>.service` — systemd-Template, lädt das Profil,
  zyklischer PDO-Austausch via IgH-Master-Domäne
- IoR-Requirement: `PREEMPT_RT`-Kernel für < 1 ms Zyklen (Debian: linux-image-rt-amd64)

## Rechtlich

IgH EtherCAT-Master: GPL-2.0 (Kernel-Modul). p-net: MIT/RTLabs-Lizenz.
Keine Siemens-Firmwareanteile — Antriebsparametrierung erfolgt über die
jeweilige open-Community-Toolchain, nicht über SimoCom-Ursprungssoftware.
