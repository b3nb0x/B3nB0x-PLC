<p align="center"><img src="docs/img/hero.svg" alt="PLC-Bridge" width="100%"></p>

<p align="center">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT">
  <img src="https://img.shields.io/badge/Linux-only-informational?logo=linux&logoColor=white" alt="Linux">
  <img src="https://img.shields.io/badge/Home%20Assistant-MQTT%20Discovery-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant">
  <img src="https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white" alt="Python 3">
</p>

# PLC-Bridge

Ich habe zu Hause und in der Werkstatt Siemens-Steuerungen hängen: eine LOGO!, eine S7, dazu einen Energiezähler über Modbus. Und ich wollte die in Home Assistant sehen, ohne für jede Kleinigkeit das TIA Portal anzuwerfen. Daraus ist PLC-Bridge geworden: ein kleiner Dienst unter Linux, der deine SPS abfragt und alles über MQTT weiterreicht.

## Was du damit machen kannst

Deine LOGO! schaltet das Garagentor. Mit PLC-Bridge siehst du das in Home Assistant und kannst es dort auch schalten.

- Eingänge, Ausgänge und Merker deiner LOGO! (0BA7, 0BA8) oder S7 (300/400/1200/1500) lesen und schreiben. Modbus-TCP geht auch.
- Die Werte landen in Home Assistant, Node-RED oder openHAB. In Home Assistant tauchen sie von allein auf.
- Du hast gerade keine SPS auf dem Tisch? Der Simulator tut so, als wäre eine da.
- Du weißt nicht, welche Adresse dein Ausgang in der LOGO! hat? Der Sniffer findet es für dich heraus.
- Kleine Programme in Strukturiertem Text schreiben und direkt auf dem PC laufen lassen (Soft-SPS, noch im Aufbau).

## So hängt alles zusammen

<p align="center"><img src="docs/img/architecture.svg" alt="So hängt alles zusammen" width="100%"></p>

Der Daemon `plcbridged` fragt deine Steuerungen zyklisch ab, schreibt die Werte auf deinen MQTT-Broker und nimmt Schaltbefehle auf demselben Weg zurück. Alles andere (Home Assistant, Node-RED, openHAB, die Web-HMI) hängt nur am Broker.

## Home Assistant

Es gibt zwei Wege, je nachdem, was du hast:

| Du hast … | Dann nimm |
|---|---|
| Home Assistant OS | die **App** (Abschnitt „Als App auf Home Assistant OS" weiter unten). Kein extra Rechner nötig. |
| einen eigenen Linux-Rechner für die Bridge | die **Pakete** (Abschnitt „Pakete bauen") oder den Schnellstart. Der Daemon läuft dort, Home Assistant hängt am MQTT-Broker. |

Dazu kommt bei beiden Wegen optional die **Integration** aus dem Marketplace, für die Sensoren „Bridge-Dienst" und „SPS online".

Hier musst du fast nichts tun. Der Daemon meldet alle Werte per MQTT-Discovery an. Jede SPS wird in Home Assistant ein eigenes Gerät mit allen Ein- und Ausgängen, die du in der Konfiguration eingetragen hast, und dazu einem Sensor **„Verbindung"**. Ist eine SPS offline, stehen ihre Werte auf „nicht verfügbar". So siehst du sofort, dass etwas nicht stimmt, und schaust nicht auf alte Zahlen. Stürzt die Bridge selbst ab, merkt der Broker das (Last Will) und Home Assistant zeigt es genauso an.

<p align="center"><img src="docs/img/ha-device.png" alt="SPS als Gerät in Home Assistant" width="85%"></p>

Dazu gibt es eine kleine Integration (`custom_components/plcbridge`). Die legt ein Gerät „PLC-Bridge" an, mit zwei Sensoren:

- **„Bridge-Dienst"**: Läuft der Daemon gerade? Damit baust du dir eine Automation, die dir Bescheid gibt, wenn die Brücke weg ist.
- **„SPS online"**: Wie viele Steuerungen sind gerade erreichbar? In den Attributen stehen die Gesamtzahl und welche SPS offline sind.

### Integration installieren

Die Integration holst du über den Marketplace. Ab Home Assistant 2026.11 ist HACS direkt in Home Assistant eingebaut, und dort heißt es **Marketplace**. Hast du eine ältere Version mit eigenem HACS, funktioniert dieselbe Repository-URL.

1. In Home Assistant muss die MQTT-Integration eingerichtet sein, und zwar mit demselben Broker, den auch PLC-Bridge benutzt.
2. Geh auf **Einstellungen → Marketplace → ⋮ → Benutzerdefinierte Repositories**, trag `https://github.com/b3nb0x/plcbridge` ein und wähl die Kategorie **Integration**.
3. Lade **PLC-Bridge** herunter. Fragt Home Assistant nach einem Neustart, mach ihn.
4. Geh auf **Einstellungen → Geräte & Dienste → Integration hinzufügen → PLC-Bridge**.
5. Trag das MQTT-Basis-Topic ein. Standard ist `plcbridge`. Es muss zu `mqtt.base_topic` in deiner `plcbridge.yaml` passen (bei der App zur Option `base_topic`).

Die Integration bringt ihr eigenes Icon mit (ab Home Assistant 2026.3).

Klappt der Marketplace nicht, kannst du sie auch von Hand kopieren: Nimm den Ordner `custom_components/plcbridge` aus deinem Klon des Repos, leg ihn nach `<config>/custom_components/` und starte Home Assistant neu. Danach weiter mit Schritt 4.

### Als App auf Home Assistant OS

Läuft bei dir Home Assistant OS, brauchst du keinen zweiten Rechner. Die PLC-Bridge gibt es dort als App (seit Home Assistant 2026.2 heißen Add-ons so), für aarch64 und amd64.

1. Geh auf **Einstellungen → Apps → App-Store**, oben rechts **⋮ → Repositories**.
2. Trag `https://github.com/b3nb0x/plcbridge` ein und füg es hinzu.
3. Installiere **PLC-Bridge** und starte sie.
4. Beim ersten Start legt die App eine Beispieldatei an: `/addon_configs/<slug>/plcbridge.yaml` (`<slug>` sieht etwa so aus: `a1b2c3d4_plcbridge`). Öffne sie mit der File-editor- oder Studio-Code-Server-App, trag unter `devices:` deine Steuerungen ein und starte die App neu.

Den MQTT-Broker findet die App selbst, wenn die Mosquitto-App installiert ist. Sonst trägst du unter den Optionen der App `mqtt_host` (und Port, Benutzer, Passwort) ein. Dazu kommt `base_topic` (Standard `plcbridge`) und `log_level`. Die ganze Doku der App steht in `plcbridge-app/DOCS.md`.

### Erst mal ausprobieren

Du willst nicht gleich deine echte Home-Assistant-Installation anfassen? Dann starte die fertige Testumgebung:

```bash
docker compose -f src/hass/devenv/docker-compose.yml up
```

Das startet Home Assistant, Mosquitto und die Bridge mit dem Simulator. Home Assistant läuft dann unter http://localhost:8123. Beim Einrichten der MQTT-Integration gibst du als Broker `mosquitto` an. Danach siehst du zwei Geräte: den „Simulator", der läuft, und eine „Garage LOGO", die absichtlich offline ist.

## Schnellstart

Ohne Pakete bauen, direkt aus dem Repo:

```bash
pip install -r src/core/requirements.txt
PYTHONPATH=src/core python -m plcbridge.cli --config packaging/plcbridge.example.yaml
```

Vorher trägst du in der YAML deine eigenen IP-Adressen und deinen MQTT-Broker ein (siehe [Konfiguration](#konfiguration)).

## Die Werkzeuge

**Engineering-Editor.** Hier schreibst du Programme in Strukturiertem Text und lässt sie in der Soft-Runtime laufen. Danach öffnest du http://127.0.0.1:8080.

```bash
PYTHONPATH=src/eng python -m plcbridge_eng.server --port 8080
```

**Web-HMI.** Ein einfaches Dashboard im Browser: Live-Werte sehen, Ausgänge umschalten. Läuft unter http://127.0.0.1:8088.

```bash
python3 src/hmi/plcbridge_hmi.py
```

**LOGO!-Sniffer.** Du drückst einen Taster an der LOGO!, der Sniffer zeigt dir, welche Adresse sich geändert hat, und gibt dir gleich das passende YAML-Stück zum Einfügen.

```bash
PYTHONPATH=src/core python -m plcbridge.sniff --host 192.168.0.10
```

**openHAB-Generator.** Du nutzt openHAB statt Home Assistant? Der Generator baut dir die `.things`- und `.items`-Dateien aus deiner Bridge-Konfiguration.

```bash
PYTHONPATH=src/core python -m plcbridge.openhab --config packaging/plcbridge.example.yaml --out /tmp/oh
```

## Pakete bauen

Für Debian, Arch und Fedora. Du brauchst dafür `fpm`:

```bash
sudo apt install fpm          # bzw. dnf install rubygem-fpm / pacman -S fpm
./packaging/build.sh          # erzeugt .deb, .pkg.tar.zst, .rpm nach dist/
```

Nach der Installation startest du den Dienst mit `systemctl enable --now plcbridge`.

## Konfiguration

Alles steht in einer YAML-Datei. Ein Beispiel liegt in `packaging/plcbridge.example.yaml`. Dort trägst du ein:

- deinen MQTT-Broker und das Basis-Topic,
- deine Steuerungen (S7 oder Modbus-TCP) mit IP-Adresse,
- wie oft jede SPS abgefragt wird,
- welche Adressen du haben willst und wie sie in Home Assistant erscheinen sollen (Schalter, Sensor, Binärsensor).

Eine LOGO!-Zeile sieht zum Beispiel so aus:

```yaml
- { name: "Q1", area: "VM", offset: 824, kind: "bool", hatype: "switch" }
```

## Module

| Paket | Was drin ist |
|---|---|
| `plcbridge-core` | Der Dienst `plcbridged`. Fragt S7 und Modbus ab, schickt alles an MQTT, meldet die Entitäten in Home Assistant an und spiegelt die Werte auf Wunsch per OPC UA. |
| `plcbridge-sniff` | Findet die Adressen in deiner LOGO!, während du schaltest, und schreibt dir das YAML dazu. |
| `plcbridge-openhab` | Macht aus deiner Bridge-Konfiguration fertige openHAB-Dateien. |
| `plcbridge-nodered` | Zwei Node-RED-Nodes: `plcbridge-in` und `plcbridge-out`. |
| `plcbridge-hass` (`custom_components/`) | Die Home-Assistant-Integration mit den Sensoren „Bridge-Dienst" und „SPS online". Kommt über den Marketplace. |
| `plcbridge-app/` | Die Home-Assistant-App. Derselbe Daemon, läuft direkt auf Home Assistant OS (aarch64 und amd64). |
| `plcbridge-sim` | Simulator: spielt einen Modbus-TCP-Server und eine S7/LOGO! nach, damit du ohne Hardware testen kannst. |
| `plcbridge-eng` | Der Editor im Browser für Strukturierten Text (eine Teilmenge von IEC 61131-3) mit kleiner Laufzeit (`src/eng/`). |
| `plcbridge-hmi` | Das Web-Dashboard. Holt die Werte per MQTT über WebSocket. |
| `plcbridge-motion` | Erst ein Gerüst: die Schnittstelle für EtherCAT (IgH) und Profinet (p-net). Mehr in `docs/MOTION.md`. |
| `appliance/` | Ein komplettes Debian-Live-System, auf dem alles schon installiert ist. Auf einen Stick, booten, fertig. |

## Stand & Roadmap

Was schon geht (v0.1 bis v0.5): die Bridge selbst, Sniffer, Simulator, Node-RED, Home Assistant, openHAB, der Editor mit Soft-Runtime, OPC UA, das Motion-Gerüst, die Web-HMI und die Appliance.

Was noch fehlt, ehrlich gesagt:

- KOP- und FUP-Editoren. Im Moment gibt es nur Strukturierten Text.
- Das matiec-Backend zum Kompilieren.
- Die Anbindung an den IgH-EtherCAT-Kerneltreiber. Motion ist bisher nur ein Gerüst.

Details stehen in `docs/ROADMAP.md`.

Tests (136 im Core, ein Test der Online-Diagnose ist gerade rot) startest du so:

```bash
cd src/core && PYTHONPATH=. python -m unittest discover -s tests
```

## Lizenz & Rechtliches

Mein eigener Code steht unter MIT.

Siemens hat die Protokolle S7comm und LOGO! nicht offengelegt. PLC-Bridge spricht sie über Open-Source-Bibliotheken an, die das Protokoll per Reverse Engineering nachgebaut haben, allen voran snap7. Es steckt keine Siemens-Firmware drin, und TIA-Projektdateien werden weder gelesen noch geschrieben. Mehr dazu in `docs/LEGAL.md`.
