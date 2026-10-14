"""CLI entry point: python -m plcbridge.cli --config <yaml>"""
import argparse
import sys
import os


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

5️⃣  OHNE HARDWARE TESTEN (Simulator)
   ──────────────────────────────────
   # Terminal 1: Simulator starten
   plcbridge-sim --modbus-port 5020

   # Terminal 2: Config auf 127.0.0.1:5020 anpassen
   # Terminal 3: Werte beobachten
   mosquitto_sub -h localhost -t 'plcbridge/#' -v

🌐 WEB-INTERFACES
   ───────────────
   Engineering Editor:  http://localhost:8080
     → plcbridge-eng --port 8080

   HMI Dashboard:       http://localhost:8088
     → plcbridge-hmi

🔄 IMPORT & DISCOVERY (NEU!)
   ──────────────────────────
   Home Assistant Config importieren:
     plcbridge import-ha /pfad/zu/modbus.yaml -o plcbridge.yaml

   LOGO! Geräte im Netzwerk finden:
     plcbridge discover 192.168.1.0/24
     plcbridge discover 192.168.1.201

   Controll_Logo Projekt importieren:
     plcbridge import-ha ~/Controll_Logo/"Logo Modbus/Logo_modbus.yaml"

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


def cmd_import_ha(args):
    """Import Home Assistant modbus configuration."""
    from .ha_import import import_ha_config, get_import_summary

    if not os.path.exists(args.input):
        print(f"❌ Datei nicht gefunden: {args.input}")
        sys.exit(1)

    print(f"📥 Importiere Home Assistant Konfiguration: {args.input}")
    print("")

    try:
        config = import_ha_config(
            args.input,
            args.output,
            mqtt_host=args.mqtt_host,
            mqtt_port=args.mqtt_port,
        )
        print(get_import_summary(config))
        if args.output:
            print(f"✅ Konfiguration geschrieben nach: {args.output}")
            print("")
            print("Nächste Schritte:")
            print(f"  1. Konfiguration prüfen:  nano {args.output}")
            print(f"  2. Service neu starten:   sudo systemctl restart plcbridge")
        else:
            print("✅ Import erfolgreich (keine Ausgabedatei angegeben)")
    except Exception as e:
        print(f"❌ Fehler beim Import: {e}")
        sys.exit(1)


def cmd_discover(args):
    """Discover LOGO!/Modbus/S7 devices on the network."""
    from .logo_discovery import scan_subnet, scan_ips, discovery_summary, generate_logo_template_config
    import yaml

    print("🔍 Scanne Netzwerk nach Geräten...")
    print("   (LOGO! Modbus: Port 510, Standard Modbus: Port 502, S7: Port 102)")
    print("")

    all_devices = []
    for target in args.targets:
        print(f"   Scanne {target}...")
        if "/" in target or "*" in target:
            devices = scan_subnet(target, check_logo=True, timeout=args.timeout)
        else:
            devices = scan_ips([target], check_logo=True, timeout=args.timeout)
        all_devices.extend(devices)

    print("")
    print(discovery_summary(all_devices))

    if all_devices and args.output:
        # Generate PLC-Bridge config from discovered devices
        config = {
            "mqtt": {
                "host": args.mqtt_host,
                "port": args.mqtt_port,
                "base_topic": "plcbridge",
                "homeassistant_discovery": True,
            },
            "devices": [
                generate_logo_template_config(d, include_common_registers=d.is_logo)
                for d in all_devices
            ],
        }
        with open(args.output, "w", encoding="utf-8") as fh:
            yaml.dump(config, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)
        print(f"✅ Konfiguration geschrieben nach: {args.output}")
        print("")
        print("Nächste Schritte:")
        print(f"  1. Konfiguration prüfen:  nano {args.output}")
        print(f"  2. Service neu starten:   sudo systemctl restart plcbridge")


def cmd_convert_logo(args):
    """Convert Controll_Logo project configuration."""
    from .ha_import import import_ha_config, get_import_summary

    if not os.path.exists(args.input):
        print(f"❌ Datei nicht gefunden: {args.input}")
        sys.exit(1)

    print(f"🔄 Konvertiere Controll_Logo Konfiguration: {args.input}")
    print("")

    # Check if it's a directory (Controll_Logo project)
    if os.path.isdir(args.input):
        # Find all YAML files in the directory
        yaml_files = []
        for root, dirs, files in os.walk(args.input):
            for f in files:
                if f.endswith(".yaml") or f.endswith(".yml"):
                    yaml_files.append(os.path.join(root, f))

        if not yaml_files:
            print("❌ Keine YAML-Dateien gefunden")
            sys.exit(1)

        print(f"Gefundene Dateien: {len(yaml_files)}")
        for f in yaml_files:
            print(f"  - {f}")
        print("")

        # Import all files and merge
        all_devices = []
        for yf in yaml_files:
            try:
                from .ha_import import parse_ha_modbus_config
                devices = parse_ha_modbus_config(yf)
                all_devices.extend(devices)
                print(f"  ✅ {os.path.basename(yf)}: {len(devices)} Geräte")
            except Exception as e:
                print(f"  ⚠️  {os.path.basename(yf)}: {e}")

        if not all_devices:
            print("❌ Keine Geräte gefunden")
            sys.exit(1)

        from .ha_import import convert_to_plcbridge_config
        config = convert_to_plcbridge_config(all_devices, {
            "host": args.mqtt_host,
            "port": args.mqtt_port,
            "base_topic": "plcbridge",
            "homeassistant_discovery": True,
        })

        print("")
        print(get_import_summary(config))

        if args.output:
            import yaml
            with open(args.output, "w", encoding="utf-8") as fh:
                yaml.dump(config, fh, default_flow_style=False, allow_unicode=True, sort_keys=False)
            print(f"✅ Konfiguration geschrieben nach: {args.output}")
    else:
        # Single file
        try:
            config = import_ha_config(
                args.input,
                args.output,
                mqtt_host=args.mqtt_host,
                mqtt_port=args.mqtt_port,
            )
            print(get_import_summary(config))
            if args.output:
                print(f"✅ Konfiguration geschrieben nach: {args.output}")
        except Exception as e:
            print(f"❌ Fehler: {e}")
            sys.exit(1)


def main():
    ap = argparse.ArgumentParser(
        prog="plcbridge",
        description="PLC-Bridge daemon - S7/Modbus to MQTT Bridge",
        epilog="Beispiele:\n"
               "  plcbridge --config /etc/plcbridge/plcbridge.yaml   Daemon starten\n"
               "  plcbridge quickstart                              Schnelleinweisung\n"
               "  plcbridge import-ha modbus.yaml -o plcbridge.yaml HA Config importieren\n"
               "  plcbridge discover 192.168.1.0/24                 Netzwerk scannen\n"
               "  plcbridge convert-logo ~/Controll_Logo/           Controll_Logo importieren\n",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # Main daemon options
    ap.add_argument("--config", "-c", help="YAML config file (Pflicht für Daemon-Start)")

    # Subcommands
    subparsers = ap.add_subparsers(dest="command", help="Verfügbare Befehle")

    # Quickstart
    subparsers.add_parser("quickstart", help="Schnelleinweisung anzeigen")

    # Welcome
    subparsers.add_parser("welcome", help="Willkommensnachricht anzeigen")

    # Import HA config
    import_parser = subparsers.add_parser("import-ha", help="Home Assistant Modbus Config importieren")
    import_parser.add_argument("input", help="Pfad zur HA YAML-Datei")
    import_parser.add_argument("-o", "--output", help="Ausgabedatei (PLC-Bridge YAML)")
    import_parser.add_argument("--mqtt-host", default="localhost", help="MQTT Broker Host")
    import_parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT Broker Port")

    # Discover devices
    discover_parser = subparsers.add_parser("discover", help="LOGO!/Modbus/S7 Geräte im Netzwerk finden")
    discover_parser.add_argument("targets", nargs="+", help="IP, Subnetz (z.B. 192.168.1.0/24) oder Wildcard")
    discover_parser.add_argument("-o", "--output", help="Ausgabedatei für gefundene Geräte")
    discover_parser.add_argument("--mqtt-host", default="localhost", help="MQTT Broker Host")
    discover_parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT Broker Port")
    discover_parser.add_argument("--timeout", type=float, default=1.0, help="Timeout in Sekunden")

    # Convert Controll_Logo
    convert_parser = subparsers.add_parser("convert-logo", help="Controll_Logo Projekt konvertieren")
    convert_parser.add_argument("input", help="Pfad zu Controll_Logo (Datei oder Verzeichnis)")
    convert_parser.add_argument("-o", "--output", help="Ausgabedatei (PLC-Bridge YAML)")
    convert_parser.add_argument("--mqtt-host", default="localhost", help="MQTT Broker Host")
    convert_parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT Broker Port")

    args = ap.parse_args()

    # Handle subcommands
    if args.command == "quickstart":
        show_quickstart()
        sys.exit(0)

    if args.command == "welcome":
        show_welcome()
        sys.exit(0)

    if args.command == "import-ha":
        cmd_import_ha(args)
        sys.exit(0)

    if args.command == "discover":
        cmd_discover(args)
        sys.exit(0)

    if args.command == "convert-logo":
        cmd_convert_logo(args)
        sys.exit(0)

    # No subcommand - daemon mode or help
    if not args.config:
        if not args.command:
            show_welcome()
            print("❌ Fehler: --config ist erforderlich für den Daemon-Start\n")
        ap.print_help()
        if not args.command:
            print("\n💡 Tipp: 'plcbridge quickstart' für eine Einweisung")
            print("💡 Tipp: 'plcbridge discover 192.168.1.0/24' um Geräte zu finden")
        sys.exit(0 if args.command else 1)

    # Start daemon
    from .daemon import run
    run(args.config)


if __name__ == "__main__":
    main()
