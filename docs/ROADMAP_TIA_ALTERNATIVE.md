# PLC-Bridge als Open-Source Alternative zu TIA Portal / S7-PLCSIM

## Vision

PLC-Bridge soll eine **vollwertige Open-Source Alternative** zu Siemens TIA Portal
und S7-PLCSIM werden - für die Open-Source-Welt und alle, die keine teuren
Siemens Lizenzen kaufen wollen.

## Analyse: Was kann TIA Portal?

| Feature | TIA Portal | PLC-Bridge Status | Priorität |
|---------|-----------|-------------------|-----------|
| **Projektverwaltung** | Projektbaum, Versionierung, Bibliotheken | ❌ Nicht vorhanden | 🔴 Hoch |
| **Hardware-Konfiguration** | Grafischer Geräte-Katalog, Drag&Drop | ❌ Nicht vorhanden | 🔴 Hoch |
| **Netzwerk-Editor** | Profinet/Profibus Topologie-Editor | ⚠️ Discovery vorhanden | 🟡 Mittel |
| **PLC-Programmierung** | LAD, FBD, ST (SCL), SFC | ⚠️ Nur ST | 🔴 Hoch |
| **HMI/SCADA** | WinCC (Visualisierung) | ✅ Web HMI | 🟢 Fertig |
| **Online-Diagnose** | Variablen beobachten, Force/Modify | ⚠️ Nur Lesen | 🔴 Hoch |
| **Simulation** | S7-PLCSIM (virtuelle SPS) | ⚠️ Basic Simulator | 🟡 Mittel |
| **Trace/Record** | Werte aufzeichnen, Kurvendiagramm | ❌ Nicht vorhanden | 🟡 Mittel |
| **Safety (F-CPU)** | Safety Integrated Programmierung | ❌ Nicht vorhanden | 🟢 Niedrig |
| **Motion Control** | Achs-Konfiguration, Kurvenscheiben | ⚠️ Motion-Skelett | 🟢 Niedrig |
| **Multiuser** | Teamwork, Server-basiert | ❌ Nicht vorhanden | 🟢 Niedrig |
| **Bibliotheken** | Globale Bibliotheken, Versionierung | ❌ Nicht vorhanden | 🟡 Mittel |

## Analyse: Was kann S7-PLCSIM?

| Feature | S7-PLCSIM | PLC-Bridge Status | Priorität |
|---------|-----------|-------------------|-----------|
| **Virtuelle S7-1200/1500** | Vollständige SPS-Simulation | ⚠️ Basic Simulator | 🟡 Mittel |
| **Virtuelle LOGO!** | LOGO! Simulation | ⚠️ LOGO! VM Emulator | 🟡 Mittel |
| **Integrierter Webserver** | Webserver wie echte SPS | ❌ Nicht vorhanden | 🟡 Mittel |
| **OPC-UA Server** | Integrierter OPC-UA Server | ✅ OPC-UA Server | 🟢 Fertig |
| **I/O Simulation** | Virtuelle Ein-/Ausgänge | ⚠️ Basic | 🟡 Mittel |
| **Profinet Simulation** | Virtuelles Profinet | ❌ Nicht vorhanden | 🟢 Niedrig |
| **Trace/Record** | Aufzeichnung in PLCSIM | ❌ Nicht vorhanden | 🟡 Mittel |
| **Test-API** | Force, Modify, Breakpoints | ❌ Nicht vorhanden | 🔴 Hoch |
| **Sequenz/Prozess-Simulation** | Abläufe simulieren | ❌ Nicht vorhanden | 🟢 Niedrig |

## REA (Reverse Engineer Anything) - Nutzung

REA kann für PLC-Bridge in folgenden Bereichen eingesetzt werden:

### 1. Protokoll-Analyse
```bash
# S7comm Pakete analysieren
rea analyze pcap s7comm_traffic.pcap

# Profinet Frames analysieren
rea analyze pcap profinet_traffic.pcap

# OPC-UA Traffic analysieren
rea analyze pcap opcua_traffic.pcap
```

### 2. Open-Source Bibliotheken analysieren
```bash
# snap7 Bibliothek analysieren (S7comm)
rea analyze binary snap7.so

# pymodbus analysieren
rea analyze source pymodbus/

# asyncua analysieren
rea analyze source asyncua/
```

### 3. Firmware-Analyse (wenn verfügbar)
```bash
# SPS Firmware analysieren (für Protokoll-Verständnis)
rea analyze firmware s7-1500_firmware.bin
```

### 4. PLC-Bridge mit REA verbinden (MCP)

PLC-Bridge könnte REA als MCP Server nutzen für:
- Erweiterte Netzwerk-Analyse
- Protokoll-Dokumentation generieren
- Automatische Geräte-Erkennung verbessern

## Roadmap: Die nächsten Features

### Phase 1: Projektverwaltung (v0.5.0) 🔴 HOCH
- [ ] Projekt-Datei Format (JSON/YAML basiert)
- [ ] Projekt speichern/laden
- [ ] Projektbaum im Web UI
- [ ] Geräte zu Projekt hinzufügen
- [ ] Programm-Blöcke verwalten (OB, FB, FC, DB)
- [ ] Versionskontrolle (Git-Integration)

### Phase 2: Hardware-Konfigurator (v0.5.0) 🔴 HOCH
- [ ] Geräte-Bibliothek (S7-300/400/1200/1500, LOGO!, Modbus Geräte)
- [ ] Drag & Drop Geräte-Konfiguration
- [ ] Steckplatz/Rack Konfiguration
- [ ] IP-Adresse Konfiguration
- [ ] Geräte-Eigenschaften Editor

### Phase 3: LAD/FBD Editoren (v0.6.0) 🔴 HOCH
- [ ] **LAD Editor** (Ladder Logic / Kontaktplan)
  - Grafisches Zeichnen von Kontakten, Spulen, Leitungen
  - Drag & Drop Bausteine
  - Verbindung zu PLC-Blöcken
- [ ] **FBD Editor** (Function Block Diagram)
  - Grafische Funktionsbausteine
  - Verbindungen zwischen Bausteinen
  - Ein-/Ausgänge konfigurieren
- [ ] **ST Editor** verbessern (bereits vorhanden)
  - Syntax Highlighting
  - Auto-Vervollständigung
  - Fehlerprüfung

### Phase 4: Online-Diagnose (v0.6.0) 🔴 HOCH
- [ ] **Variablen beobachten** (Watch Table)
  - Live-Werte anzeigen
  - Werte ändern (Force/Modify)
  - Mehrere SPS gleichzeitig
- [ ] **Baugruppenzustand** anzeigen
  - Modul-Status (OK/Fehler)
  - Diagnose-Puffer auslesen
- [ ] **Programm-Status** (Online/Offline)
  - Bausteine vergleichen
  - Bausteine übertragen (Upload/Download)

### Phase 5: Erweiterter Simulator (v0.7.0) 🟡 MITTEL
- [ ] **S7-1500 Simulator** verbessern
  - Vollständige S7-Protokoll-Unterstützung
  - Alle Datenbausteine (DB)
  - Merker, Ein-/Ausgänge
  - Zeiten, Zähler
- [ ] **Webserver** im Simulator
  - Wie echte SPS (Port 80/443)
  - Status-Seite
  - Variablen-API
- [ ] **I/O Simulation**
  - Virtuelle Eingänge setzen
  - Ausgänge beobachten
  - Analoge Werte simulieren
- [ ] **Szenario-Editor**
  - Abläufe definieren
  - Zeitgesteuerte Ereignisse
  - Bedingungen

### Phase 6: Trace/Record (v0.7.0) 🟡 MITTEL
- [ ] **Werte aufzeichnen**
  - Kontinuierliche Aufzeichnung
  - Trigger-basiert
  - Ringpuffer
- [ ] **Kurvendiagramm**
  - Echtzeit-Anzeige
  - Zoom, Pan
  - Mehrere Variablen
- [ ] **Export** (CSV, JSON)

### Phase 7: Bibliotheken (v0.8.0) 🟡 MITTEL
- [ ] Globale Bibliotheken
- [ ] Bibliotheks-Verwaltung
- [ ] Versionierung von Bausteinen
- [ ] Wiederverwendbare Bausteine

## Architektur-Vorschlag

```
┌─────────────────────────────────────────────────────────┐
│                    🌐 Web Dashboard                       │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────────┐   │
│  │ Projekt │ │ Hardware│ │ Programm│ │  Online-    │   │
│  │  Baum   │ │  Config │ │  Editor │ │  Diagnose   │   │
│  └─────────┘ └─────────┘ └─────────┘ └─────────────┘   │
├─────────────────────────────────────────────────────────┤
│                    📦 Module System                       │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────────┐   │
│  │ Projekt │ │  HW-    │ │ Editor  │ │  Simulator  │   │
│  │ Manager │ │ Config  │ │ (LAD/   │ │  (S7-PLC-   │   │
│  │         │ │         │ │  FBD/ST)│ │   SIM)      │   │
│  └─────────┘ └─────────┘ └─────────┘ └─────────────┘   │
├─────────────────────────────────────────────────────────┤
│              🔌 Kommunikations-Layer                      │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────────┐   │
│  │  S7comm │ │ Modbus  │ │ OPC-UA  │ │  Profinet   │   │
│  │ (snap7) │ │(pymod)  │ │(asyncua)│ │   (p-net)   │   │
│  └─────────┘ └─────────┘ └─────────┘ └─────────────┘   │
└─────────────────────────────────────────────────────────┘
```

## Nächste Schritte (Sofort umsetzbar)

1. **Projektverwaltung** starten
   - Projekt-Datei Format definieren
   - Projekt speichern/laden
   - Einfache Projektbaum-UI

2. **LAD Editor** Prototyp
   - SVG-basierter Editor
   - Drag & Drop
   - Export zu ST

3. **Variablen-Watch** verbessern
   - Live-Tabelle im Web UI
   - Force/Modify Werte
   - Mehrere Geräte

4. **Simulator erweitern**
   - Mehr S7-Features
   - Webserver hinzufügen
   - I/O Simulation

## Open-Source Ressourcen

| Ressource | Link | Nutzung |
|-----------|------|---------|
| snap7 | https://github.com/python-snap7/python-snap7 | S7comm Protokoll |
| pymodbus | https://github.com/pymodbus-dev/pymodbus | Modbus TCP/RTU |
| asyncua | https://github.com/FreeOpcUa/opcua-asyncio | OPC-UA Server/Client |
| p-net | https://github.com/profinet/p-net | Profinet Stack |
| OpenPLC | https://github.com/thiagoralves/OpenPLC | SPS Runtime (IEC 61131-3) |
| Beremiz | https://github.com/beremiz/beremiz | IEC 61131-3 IDE |
| matiec | https://github.com/matiec/matiec | ST zu C Compiler |
| PLC-Bridge | https://github.com/b3n-secu/plcbridge | Unsere Basis! |

## Lizenz-Hinweis

- **Eigener Code**: MIT License
- **Siemens Protokolle**: S7comm, Profinet, LOGO! sind undokumentiert und werden
  über reverse-engineerte Open-Source-Bibliotheken angesprochen
- **Keine Siemens Software**: Wir nutzen keine Siemens Binaries, nur Protokolle
- Siehe `docs/LEGAL.md` für Details

---

**Ziel**: Bis v1.0 eine vollwertige, kostenlose Alternative zu TIA Portal für
Bildungszwecke, Hobby-Projekte und kleine Industrieanwendungen.
