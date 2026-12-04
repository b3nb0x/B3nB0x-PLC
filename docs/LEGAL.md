# Rechtliches

## Was wir nicht tun
- **Keine Siemens-Software, Firmware oder Firmware-Anteile.** B3nB0x-PLC enthält
  keinerlei Binär- oder Firmware-Code von Siemens.
- **Kein TIA-Projektformat.** `.ap17`/`.ap18`/Step-7-Projektarchive werden weder
  gelesen noch geschrieben.
- **Keine Safety-Funktionen.** B3nB0x-PLC ist keine Safety-Software und ersetzt
  keine nach IEC 61508/62061 qualifizierte Steuerung.

## Protokolle
- **S7comm** (TPKT/COTP/RFC1000) und das **LOGO!-VM-Protokoll** sind von Siemens
  nicht dokumentiert, aber durch Community-Reverse-Engineering öffentlich
  bekannt (Wireshark-Dissector "s7comm", snap7-Projekt seit 2011 offen).
  B3nB0x-PLC nutzt diese Erkenntnisse ausschließlich über die Open-Source-Bibliothek
  **snap7** (MIT/LGPL). Das Ansprechen von Geräte-Schnittstellen über Netzwerkprotokolle
  ist in der EU (RL 2009/24/EG, Interoperabilitäts-Schranke des UrhG §69f) zulässig.
- **Modbus** ist offen spezifiziert (Modbus Organization, www.modbus.org).
- **MQTT** ist offen (OASIS Standard).

## Markenzeichen
"Siemens", "SIMATIC", "STEP 7", "TIA Portal", "LOGO!", "SimoDrive", "SINAMICS"
sind Marken der Siemens AG. B3nB0x-PLC ist kein Produkt von Siemens und nicht
mit Siemens verbunden. Projektnamen und Doku verwenden Markennennen nur
faktisch-beschreibend (§23 MarkenG / Nominative Fair Use).

## Betriebsverantwortung
Das Herunterladen von Anwenderprogrammen in Original-Siemens-Devices über
reverse-engineerte Protokolle erfolgt auf eigenes Risiko des Betreibers und
ist vom Projekt ausdrücklich nicht als supported feature deklariert.
Für Anlagen mit Gefährdungspotenzial gilt: Engineering und Abnahme durch
qualifiziertes Personal, Safety immer in zertifizierter Hardware.
