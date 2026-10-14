"""CLI entry point: python -m plcbridge.cli --config <yaml>"""
import argparse
import sys


WELCOME = """
╔══════════════════════════════════════════════════════════════╗
║                    🔌 PLC-Bridge v0.1.0                       ║
║     Open S7/Modbus-to-MQTT Bridge für Siemens & Smart Home  ║
╚══════════════════════════════════════════════════════════════╝
"""

QUICKSTART = """
📖 SCHNELLSTART - Erste Schritte nach der Installation
═══════════════════════════════════════════════════════════════

1️⃣  KONFIGURATION ANPASSEN
   ─────────────────────────
   sudo nano /etc/plcbridge/plcbridge.yaml

   Beispiel für Modbus-Gerät:
   ┌─────────────────────────────────────────────────────────┐
   │ devices:                                                │
   │   - name: mein_geraet                                    │
   │     type: modbus                                        │
   │     host: 192.168.1.100                                 │
   │     port: 502                                           │
   │     unit_id: 1                                          │
   │     poll_ms: 1000                                       │
   │     registers:                                          │
   │       - { name: "temp", offset: 0, kind: "int16" }      │
   └─────────────────────────────────────────────────────────┘

2️⃣  SERVICE STARTEN
   ─────────────────
   sudo systemctl enable --now plcbridge
   sudo systemctl status plcbridge

3️⃣  LOGS ANSEHEN
   ──────────────
   sudo journalctl -u plcbridge -f

4️⃣  MQTT TESTEN
   ──────────────
   mosquitto_sub -h localhost -t 'plcbridge/#' -v

   Erwartete Ausgabe:
   plcbridge/mein_geraet/temp {"value": 23.5}
   plcbridge/mein_geraet/status online

5️⃣  SIMULATOR TESTEN (ohne Hardware)
   ──────────────────────────────────
   # Terminal 1: Simulator starten
   plcbridge-sim --modbus-port 5020

   # Terminal 2: Config auf Simulator anpassen
   # host: 127.0.0.1, port: 5020

   # Terminal 3: Werte beobachten
   mosquitto_sub -h localhost -t 'plcbridge/#' -v

🌐 WEB-INTERFACES
   ───────────────
   Engineering Editor:  http://localhost:8080
     → plcbridge-eng --port 8080

   HMI Dashboard:       http://localhost:8088
     → plcbridge-hmi

📚 WEITERE BEFEHLE
   ─────────────────
   plcbridge --help          Diese Hilfe anzeigen
   plcbridge-sim --help      Simulator Hilfe
   plcbridge-eng --help      Engineering Editor Hilfe
   plcbridge-hmi --help      HMI Hilfe

🔗 DOKUMENTATION
   ──────────────
   /usr/share/doc/plcbridge/QUICKSTART.md
   https://github.com/b3n-secu/plcbridge

💡 TIPP: Für S7/LOGO! Unterstützung:
   pip3 install python-snap7
"""


def show_welcome():
    print(WELCOME)


def show_quickstart():
    show_welcome()
    print(QUICKSTART)


def main():
    ap = argparse.ArgumentParser(
        prog="plcbridge",
        description="PLC-Bridge daemon - S7/Modbus to MQTT Bridge",
        epilog="Beispiele:\n"
               "  plcbridge --config /etc/plcbridge/plcbridge.yaml\n"
               "  plcbridge quickstart    Schnelleinweisung anzeigen\n"
               "  plcbridge welcome       Willkommensnachricht anzeigen\n",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", "-c", help="YAML config file (Pflicht für Daemon-Start)")
    ap.add_argument("command", nargs="?", choices=["quickstart", "welcome", "help"],
                    help="Befehl: quickstart (Einweisung), welcome (Begrüßung), help (Hilfe)")
    args = ap.parse_args()

    # Quickstart command
    if args.command == "quickstart":
        show_quickstart()
        sys.exit(0)

    # Welcome command
    if args.command == "welcome":
        show_welcome()
        sys.exit(0)

    # Help command or no config
    if args.command == "help" or not args.config:
        if not args.config and not args.command:
            show_welcome()
            print("❌ Fehler: --config ist erforderlich für den Daemon-Start\n")
        ap.print_help()
        if not args.config and not args.command:
            print("\n💡 Tipp: 'plcbridge quickstart' für eine Einweisung")
        sys.exit(0 if args.command == "help" else 1)

    # Start daemon
    from .daemon import run
    run(args.config)


if __name__ == "__main__":
    main()
