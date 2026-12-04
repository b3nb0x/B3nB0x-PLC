# B3nB0x-PLC installieren (Linux-Pakete)

Die Pakete baust du selbst mit `./packaging/build.sh` (siehe README, „Pakete bauen“). Danach liegen sie in `dist/`:

| Distribution | Datei |
|---|---|
| Debian / Ubuntu | `dist/b3nb0x-plc_2.0.0_all.deb` |
| Fedora / RHEL | `dist/b3nb0x-plc-2.0.0-1.noarch.rpm` |
| Arch | `dist/b3nb0x-plc-2.0.0-any.pkg.tar.zst` |

## Debian / Ubuntu

```bash
sudo apt install ./dist/b3nb0x-plc_2.0.0_all.deb
pip3 install --break-system-packages python-snap7   # nur für S7 / LOGO!
```

## Fedora / RHEL

```bash
sudo dnf install ./dist/b3nb0x-plc-2.0.0-1.noarch.rpm
pip3 install --user python-snap7                     # nur für S7 / LOGO!, falls python3-snap7 fehlt
```

Das RPM bringt zusätzlich Simulator (`b3nb0x-plc-sim`), Engineering-Editor (`b3nb0x-plc-eng`), Web-HMI (`b3nb0x-plc-hmi`), REST-API und Web-Dashboard mit, jeweils mit eigener systemd-Unit.

## Arch

```bash
sudo pacman -U ./dist/b3nb0x-plc-2.0.0-any.pkg.tar.zst
pip install --break-system-packages pymodbus python-snap7   # oder aus dem AUR
```

## Einrichten und starten

Bei der Installation legt das Paket den Benutzer `b3nb0x-plc` an und erzeugt `/etc/b3nb0x-plc/b3nb0x-plc.yaml` aus der Beispieldatei. Trag dort deine Steuerungen und deinen MQTT-Broker ein:

```bash
sudo nano /etc/b3nb0x-plc/b3nb0x-plc.yaml
sudo systemctl enable --now b3nb0x-plc
sudo systemctl status b3nb0x-plc
sudo journalctl -u b3nb0x-plc -f      # Log mitlesen
```

## Läuft es?

Die Bridge schreibt ihre Werte unter dem Basis-Topic (Standard `b3nb0x_plc`):

```
b3nb0x_plc/<gerät>/<register>   {"value": <wert>}
b3nb0x_plc/<gerät>/status       online|offline
b3nb0x_plc/bridge/status        online|offline   (Last Will des Dienstes)
```

```bash
mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v
```

## Deinstallieren

```bash
sudo systemctl disable --now b3nb0x-plc
sudo apt remove b3nb0x-plc      # Debian / Ubuntu
sudo dnf remove b3nb0x-plc      # Fedora / RHEL
sudo pacman -R b3nb0x-plc       # Arch
```

Deine Konfiguration in `/etc/b3nb0x-plc/` bleibt dabei liegen.
