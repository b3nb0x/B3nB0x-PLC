# Sicherheit

B3nB0x-PLC kann Werte auf echte Steuerungen schreiben. Eine Sicherheitslücke kann also Maschinen, Tore oder Heizungen schalten. Bitte melde so etwas deshalb **nicht** als öffentliches Issue.

## Lücke melden

Nutze auf GitHub **Security → Report a vulnerability** (private Meldung). Schreib dazu:

- welche Version (App, Integration oder Paket) betroffen ist,
- wie man das Problem nachstellt,
- was ein Angreifer damit erreichen kann.

Ich melde mich innerhalb von 7 Tagen zurück und sage dir, wie es weitergeht.

## Unterstützte Versionen

Sicherheits-Updates gibt es für die jeweils neueste 2.x-Version.

## Betrieb

- S7comm, LOGO! und Modbus TCP haben keine Authentifizierung. Häng Steuerungen nie direkt ins Internet und trenn das Steuerungsnetz vom restlichen Heimnetz.
- Gib dem MQTT-Broker Benutzer und Passwort. Wer auf `<base_topic>/+/set/#` schreiben darf, kann schalten.
- Die Web-Oberflächen (Engineering-Editor, HMI, REST-API) haben keine eigene Anmeldung. Gib sie nur im lokalen Netz frei.
