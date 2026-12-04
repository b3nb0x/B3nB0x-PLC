# Changelog

## 2.0.0

- Projekt heißt jetzt **B3nB0x-PLC**. App-Slug `b3nb0x_plc`, Image `ghcr.io/b3nb0x/b3nb0x-plc-app`,
  Konfigurationsdatei `b3nb0x-plc.yaml`, Standard-MQTT-Topic `b3nb0x_plc`.
- Umstieg von 1.0.0: App neu installieren und die alte `plcbridge.yaml` als `b3nb0x-plc.yaml`
  in den neuen App-Ordner kopieren.

## 1.0.0

- Erste Version: `b3nb0x-plcd` als Home-Assistant-App (S7, LOGO!, Modbus TCP nach MQTT).
- MQTT automatisch über die Mosquitto-App oder manuell über die App-Optionen.
- Geräte-Konfiguration in `b3nb0x-plc.yaml` im App-Konfigurationsordner, wird beim ersten Start angelegt.
