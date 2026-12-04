# B3nB0x-PLC

Die App holt Werte aus deinen Steuerungen (Siemens S7, LOGO!, Modbus TCP) und schickt sie an
deinen MQTT-Broker. Home Assistant legt die Entitäten über MQTT-Discovery von selbst an.

## Installation

1. **Einstellungen → Apps → App-Store**, oben rechts **⋮ → Repositories**.
2. `https://github.com/b3nb0x/B3nB0x-PLC` eintragen und hinzufügen.
3. **B3nB0x-PLC** auswählen, installieren und starten.

Du brauchst einen MQTT-Broker. Am einfachsten ist die **Mosquitto-App**: Ist sie installiert,
findet B3nB0x-PLC sie selbst, du musst nichts eintragen. Die MQTT-Integration in Home Assistant
muss eingerichtet sein, sonst tauchen keine Entitäten auf.

## Geräte eintragen

Beim ersten Start legt die App eine Beispieldatei an:

```
/addon_configs/<slug>/b3nb0x-plc.yaml
```

`<slug>` sieht etwa so aus: `a1b2c3d4_b3nb0x_plc`. Öffne die Datei mit der **File editor**- oder
**Studio Code Server**-App, trage deine Steuerungen unter `devices:` ein und starte die App neu.
Ein Gerät sieht zum Beispiel so aus:

```yaml
devices:
  - name: logo_garage
    type: s7
    host: 192.168.0.10
    rack: 1
    slot: 1
    logo_mode: true
    poll_ms: 500
    registers:
      - { name: "Q1", area: "VM", offset: 824, kind: "bool", hatype: "switch" }
```

Den Block `mqtt:` in der Datei brauchst du nicht: Host, Port, Benutzer, Passwort und Basis-Topic
kommen aus der App. Nur `homeassistant_discovery: false` wird von dort übernommen.

## Optionen

| Option | Bedeutung |
| --- | --- |
| `log_level` | `debug`, `info`, `warning` oder `error`. |
| `base_topic` | Präfix der MQTT-Topics, Standard `b3nb0x_plc`. |
| `mqtt_host` | Leer = Mosquitto-App automatisch. Sonst Adresse deines eigenen Brokers. |
| `mqtt_port` | Port des eigenen Brokers, Standard `1883`. |
| `mqtt_username`, `mqtt_password` | Zugangsdaten des eigenen Brokers. |

## Netzwerk

Die App läuft im Host-Netz, damit sie deine Steuerungen im LAN erreicht. Sie baut nur
Verbindungen auf (S7 Port 102, Modbus Port 502) und öffnet selbst keine Ports.

## Zusammenfassung in Home Assistant

Für Übersichts-Sensoren (wie viele Steuerungen online sind, Status der Bridge) gibt es zusätzlich
die **B3nB0x-PLC-Integration** aus dem Marketplace (HACS). Sie nutzt dieselben MQTT-Daten.

## Probleme

- Log ansehen: Reiter **Protokoll** der App. Mit `log_level: debug` siehst du mehr.
- "Kein MQTT-Broker gefunden": Mosquitto-App installieren oder `mqtt_host` eintragen.
- Fehler und Wünsche: https://github.com/b3nb0x/B3nB0x-PLC/issues
