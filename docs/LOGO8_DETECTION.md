# Siemens LOGO! 8 (6ED1052-1MD00-0BA8) - Erkennungs- & Kommunikationsleitfaden

## 📋 Gerätedaten

| Eigenschaft | Wert |
|-------------|------|
| **Bestellnummer** | 6ED1052-1MD00-0BA8 |
| **Typ** | LOGO! 8 12/24 RCE |
| **Serie** | 0BA8 (LOGO! 8) |
| **Eingänge** | 8 digital (12/24V DC) |
| **Ausgänge** | 4 Relais |
| **Ethernet** | Integriert (RJ45) |
| **MAC OUI** | 00:1C:06 (Siemens LOGO!) |

---

## 🔍 Erkennungsmethoden

### 1. MAC-Adresse (Immer verfügbar)
```
MAC: 00:1C:06:XX:XX:XX
OUI: 00:1C:06 = Siemens LOGO!
```

**Vorteil:** Funktioniert auch wenn keine Ports offen sind!

### 2. Ping (ICMP)
```bash
ping 10.0.0.45
```

**Immer verfügbar**, zeigt ob Gerät online ist.

### 3. Port-Scan (nach Konfiguration)

| Port | Protokoll | Beschreibung |
|------|-----------|--------------|
| **102** | S7/LOGO! Protocol | Hauptport für snap7 |
| **502** | Modbus TCP | Standard Modbus |
| **510** | Modbus TCP (LOGO!) | LOGO!-spezifisch |
| **80** | HTTP Webserver | Browser-Zugriff |
| **8080** | HTTP Webserver | Alternativ-Port |

---

## 📡 Unterstützte Protokolle

### 1. S7/LOGO! Protocol (Port 102)

**Wichtig:** LOGO! 8 verwendet ein **modifiziertes S7-Protokoll**!

- Funktioniert mit `python-snap7`
- Rack/Slot: `rack=1, slot=1` (Standard)
- Oder über TSAP konfigurierbar

**Python Beispiel:**
```python
import snap7

client = snap7.client.Client()
client.connect("10.0.0.45", 1, 1)  # IP, Rack=1, Slot=1

# VM-Bereich lesen (850 Bytes)
data = client.read_area(snap7.types.Areas.PA, 0, 0, 850)

# Oder spezifisch:
# V0.0 = Eingang I1 (Bit)
# VW0 = Analog Eingang AI1 (Word)
```

### 2. Modbus TCP (Port 502-510)

- LOGO! kann als **Modbus Client UND Server** konfiguriert werden
- Port 510 ist LOGO!-spezifisch
- Register-Mapping muss in LOGO! konfiguriert werden

### 3. Webserver (Port 80/8080)

- HTML-basierte Bedienseiten
- **Kein offizielles REST API!**
- Aber: Reverse-engineered APIs existieren:
  - https://github.com/jankeymeulen/siemens-logo-rest

---

## 🗺️ VM-Speicher Mapping (0BA8)

| Bereich | VM-Adresse | Bits/Bytes | Beschreibung |
|---------|------------|------------|--------------|
| **Digitale Eingänge I1-I8** | V0 - V7 | V0.0 - V7.7 | I1=V0.0, I2=V0.1, ... |
| **Digitale Eingänge I9-I24** | V8 - V23 | V8.0 - V23.7 | (bei 24 DI) |
| **Digitale Ausgänge Q1-Q4** | V512 - V515 | V512.0 - V515.7 | Q1=V512.0, ... |
| **Digitale Ausgänge Q5-Q20** | V516 - V531 | V516.0 - V531.7 | (bei 20 DO) |
| **Merker M1-M64** | V800 - V863 | V800.0 - V863.7 | M1=V800.0, ... |
| **Analog Eingänge AI1-AI8** | VW0 - VW14 | 8 Words | AI1=VW0, AI2=VW2, ... |
| **Analog Ausgänge AQ1-AQ4** | VW32 - VW38 | 4 Words | AQ1=VW32, ... |

**Gesamt:** 850 Bytes = 425 Words = 6800 Bits (V0.0 - V849.7)

---

## ⚙️ Konfiguration in LOGO! Soft Comfort

### Schritt 1: Ethernet-Verbindung erstellen
```
Extras → Ethernet-Verbindungen → Neu
├── Typ: S7-Verbindung (Server)
├── Lokale TSAP: 01.00
└── OK
```

### Schritt 2: VM-Mapping konfigurieren
```
Tools → Parameter VM Mapping
├── Variablen aus dem Programm auswählen
├── VM-Adressen zuweisen (z.B. I1 → V0.0)
└── Mapping speichern
```

### Schritt 3: Webserver aktivieren (optional)
```
Extras → Webserver → Webserver aktivieren ✅
```

### Schritt 4: Modbus aktivieren (optional)
```
Extras → Modbus → Als Server aktivieren
├── Port: 502 oder 510
└── Register-Mapping konfigurieren
```

### Schritt 5: Programm übertragen
```
Transfer → Auf LOGO! laden
LOGO! in RUN schalten (grüne LED)
```

---

## 🔧 B3nB0x-PLC Integration

### Erkennung in Online Diagnose:

| Methode | Status | Was wird angezeigt |
|---------|--------|-------------------|
| MAC OUI 00:1C:06 | ✅ Immer | 🟡 LOGO! 8 (Siemens) |
| Ping | ✅ Immer | IP erreichbar |
| Port 102 | ⚠️ Nach Config | S7-Verbindung möglich |
| Port 80/8080 | ⚠️ Nach Config | Webserver verfügbar |
| Port 502/510 | ⚠️ Nach Config | Modbus verfügbar |

### Daten auslesen (nach Konfiguration):

```python
# In B3nB0x-PLC Online Diagnose
# Sobald Port 102 offen:

# 1. Verbinden
connect_device("logo-10-0-0-45")

# 2. VM-Adressen lesen
read_variable("I1", address="V0.0")      # Eingang I1
read_variable("Q1", address="V512.0")   # Ausgang Q1
read_variable("AI1", address="VW0")     # Analog Eingang 1
read_variable("M1", address="V800.0")   # Merker M1

# 3. Werte in Watch Table anzeigen
# 4. Force/Modify für Ausgänge
```

---

## 📊 Vergleich 0BA7 vs 0BA8

| Feature | LOGO! 7 (0BA7) | LOGO! 8 (0BA8) |
|---------|---------------|----------------|
| Protokoll | S7-ähnlich | Modifiziertes S7 |
| Webserver | Einfach | Erweitert |
| Cloud | Nein | Ja (FS4+) |
| VM-Mapping | Ja | Verbessert |
| Port 510 | Ja | Ja |
| snap7 Support | ✅ | ✅ |

---

## 🔗 Nützliche Links

- [python-snap7 LOGO! Dokumentation](https://python-snap7.readthedocs.io/en/1.2/API/logo.html)
- [snap7 LOGO! Seite](https://snap7.sourceforge.net/logo.html)
- [LOGO! 8 Webserver aktivieren](https://support.industry.siemens.com/cs/document/108994400)
- [GitHub: siemens-logo-rest](https://github.com/jankeymeulen/siemens-logo-rest) (Reverse-engineered API)

---

## ✅ Checkliste für erfolgreiche Erkennung

- [ ] LOGO! ist eingeschaltet (LED leuchtet)
- [ ] Ethernet-Kabel angeschlossen
- [ ] IP-Adresse konfiguriert (z.B. 10.0.0.45)
- [ ] Ping funktioniert
- [ ] MAC-Adresse prüfen (00:1C:06 = LOGO!)
- [ ] In LOGO! Soft Comfort: S7-Verbindung erstellt
- [ ] VM-Mapping konfiguriert
- [ ] Programm übertragen
- [ ] LOGO! in RUN (grüne LED)
- [ ] Port 102 offen (mit B3nB0x-PLC testen)
