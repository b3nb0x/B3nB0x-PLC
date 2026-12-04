## Was ändert sich?

<!-- Kurz beschreiben, was der PR macht und warum. Zugehöriges Issue: #… -->

## Getestet mit

- [ ] Core-Tests: `cd src/core && PYTHONPATH=. python -m unittest discover -s tests`
- [ ] App-Tests: `python -m unittest discover b3nb0x-plc-app/tests` (falls die App betroffen ist)
- [ ] Testumgebung (`src/hass/devenv`) oder echte Steuerung: <!-- welche? -->

## Checkliste

- [ ] Neue Logik hat einen Test
- [ ] Doku/README angepasst, falls sich Verhalten oder Konfiguration ändert
- [ ] Kein Siemens-Code, keine Firmware, keine proprietären Projektdateien
- [ ] Schreibende Zugriffe auf Steuerungen bleiben abgesichert (kein Schreiben ohne ausdrückliche Konfiguration)
