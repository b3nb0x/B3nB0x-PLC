"""CLI entry point: python -m b3nb0x_plc.cli --config <yaml>"""
import argparse
import sys
import os
from . import __version__


WELCOME = f"""
╔══════════════════════════════════════════════════════════════╗
║                    🔌 B3nB0x-PLC v{__version__}                       ║
║     Open S7/Modbus-to-MQTT Bridge für Siemens & Smart Home  ║
╚══════════════════════════════════════════════════════════════╝
"""

QUICKSTART = """
📖 SCHNELLSTART - Erste Schritte nach der Installation
═══════════════════════════════════════════════════════════════

1️⃣  KONFIGURATION ANPASSEN
   ─────────────────────────
   sudo nano /etc/b3nb0x-plc/b3nb0x-plc.yaml

2️⃣  SERVICE STARTEN
   ─────────────────
   sudo systemctl enable --now b3nb0x-plc
   sudo systemctl status b3nb0x-plc

3️⃣  LOGS ANSEHEN
   ──────────────
   sudo journalctl -u b3nb0x-plc -f

4️⃣  MQTT TESTEN
   ──────────────
   mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v

5️⃣  OHNE HARDWARE TESTEN (Simulator)
   ──────────────────────────────────
   # Terminal 1: Simulator starten
   b3nb0x-plc-sim --modbus-port 5020

   # Terminal 2: Config auf 127.0.0.1:5020 anpassen
   # Terminal 3: Werte beobachten
   mosquitto_sub -h localhost -t 'b3nb0x_plc/#' -v

🌐 WEB-INTERFACES
   ───────────────
   Engineering Editor:  http://localhost:8080
     → b3nb0x-plc-eng --port 8080

   HMI Dashboard:       http://localhost:8088
     → b3nb0x-plc-hmi

🔄 IMPORT & DISCOVERY (NEU!)
   ──────────────────────────
   Home Assistant Config importieren:
     b3nb0x-plc import-ha /pfad/zu/modbus.yaml -o b3nb0x-plc.yaml

   LOGO! Geräte im Netzwerk finden:
     b3nb0x-plc discover 192.168.1.0/24
     b3nb0x-plc discover 192.168.1.201

   Controll_Logo Projekt importieren:
     b3nb0x-plc import-ha ~/Controll_Logo/"Logo Modbus/Logo_modbus.yaml"

📚 WEITERE BEFEHLE
   ─────────────────
   b3nb0x-plc --help          Diese Hilfe anzeigen
   b3nb0x-plc-sim --help      Simulator Hilfe
   b3nb0x-plc-eng --help      Engineering Editor Hilfe
   b3nb0x-plc-hmi --help      HMI Hilfe

🔗 DOKUMENTATION
   ──────────────
   /usr/share/doc/b3nb0x-plc/QUICKSTART.md
   https://github.com/b3nb0x/B3nB0x-PLC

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
            print(f"  2. Service neu starten:   sudo systemctl restart b3nb0x-plc")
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
        # Generate B3nB0x-PLC config from discovered devices
        config = {
            "mqtt": {
                "host": args.mqtt_host,
                "port": args.mqtt_port,
                "base_topic": "b3nb0x_plc",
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
        print(f"  2. Service neu starten:   sudo systemctl restart b3nb0x-plc")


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

        from .ha_import import convert_to_b3nb0x_plc_config
        config = convert_to_b3nb0x_plc_config(all_devices, {
            "host": args.mqtt_host,
            "port": args.mqtt_port,
            "base_topic": "b3nb0x_plc",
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


def cmd_rest_api(args):
    """Start the REST API Bridge."""
    from .rest_bridge import run_rest_bridge

    print("🌐 Starte REST API Bridge (opc-blockly-Bridge style)...")
    print("")
    run_rest_bridge(
        host=args.host,
        port=args.port,
        opcua_endpoints=args.opcua,
        mqtt_host=args.mqtt_host,
        mqtt_port=args.mqtt_port,
    )


def cmd_opcua_client(args):
    """OPC-UA client for reading/writing single nodes."""
    from .opcua_client import OPCUAClientDriver, OPCUADevice, OPCUANode

    device = OPCUADevice(
        name="cli",
        endpoint=args.endpoint,
        nodes=[OPCUANode(name="cli_node", node_id=args.node_id)],
    )

    driver = OPCUAClientDriver(device)
    if not driver.available:
        print("❌ asyncua nicht installiert. Installieren mit: pip install asyncua")
        sys.exit(1)

    print(f"🔌 Verbinde zu {args.endpoint}...")
    if not driver.connect():
        print("❌ Verbindung fehlgeschlagen")
        sys.exit(1)

    if args.value is not None:
        # Write mode
        try:
            val = int(args.value)
        except ValueError:
            try:
                val = float(args.value)
            except ValueError:
                val = args.value
        success = driver.write_node(args.node_id, val)
        print(f"{'✅' if success else '❌'} Schreiben: {args.node_id} = {val}")
    else:
        # Read mode
        val = driver.read_node(args.node_id)
        print(f"📖 Lesen: {args.node_id} = {val}")

    driver.disconnect()


def cmd_web_dashboard(args):
    """Start the modern Web Dashboard."""
    from .web_ui import run_web_ui
    from .modules import get_manager

    manager = get_manager()
    print("🖥️  Starte Modernes Web Dashboard...")
    run_web_ui(host=args.host, port=args.port, manager=manager)


def cmd_modules(args):
    """Manage modules."""
    from .modules import get_manager

    manager = get_manager()

    if args.action == "list":
        print("📦 Verfügbare Module:\n")
        for m in manager.list_modules():
            status = "✅" if m.enabled else "⬜"
            print(f"  {status} {m.icon} {m.name} ({m.id})")
            print(f"     {m.description}")
            print(f"     Status: {m.state.value}")
            if m.url:
                print(f"     URL: {m.url}")
            print()

    elif args.action == "status":
        status = manager.get_status()
        print(f"📊 System Status:")
        print(f"   Total:   {status['total']}")
        print(f"   Enabled: {status['enabled']}")
        print(f"   Running: {status['running']}")
        print(f"   Errors:  {status['errors']}")

    elif args.action == "enable":
        if not args.module:
            print("❌ Bitte Module ID angeben")
            sys.exit(1)
        success = manager.enable_module(args.module)
        print(f"{'✅' if success else '❌'} Module {args.module} {'aktiviert' if success else 'konnte nicht aktiviert werden'}")

    elif args.action == "disable":
        if not args.module:
            print("❌ Bitte Module ID angeben")
            sys.exit(1)
        success = manager.disable_module(args.module)
        print(f"{'✅' if success else '❌'} Module {args.module} {'deaktiviert' if success else 'konnte nicht deaktiviert werden'}")


def cmd_project(args):
    """Project management (TIA Portal style)."""
    from .project import get_project_manager, Project, PROJECT_EXT
    import os

    pm = get_project_manager(args.dir)

    if args.action == "new":
        if not args.name:
            print("❌ Bitte Projekt-Namen angeben: b3nb0x-plc project new <name>")
            sys.exit(1)
        
        print(f"📁 Erstelle neues Projekt: {args.name}")
        print(f"   Template: {args.template}")
        
        proj = pm.create_project(args.name, template=args.template)
        
        # Save to file
        filename = f"{args.name.replace(' ', '_')}{PROJECT_EXT}"
        path = os.path.join(pm.projects_dir, filename)
        proj.save(path)
        
        print(f"\n✅ Projekt erstellt: {path}")
        print(f"\n📊 Inhalt:")
        print(f"   Geräte:    {len(proj.devices)}")
        print(f"   Blöcke:    {len(proj.blocks)}")
        print(f"   Variablen: {len(proj.variables)}")
        print(f"\n💡 Nächste Schritte:")
        print(f"   1. Projekt öffnen:  b3nb0x-plc project open {path}")
        print(f"   2. Im Web UI:      b3nb0x-plc web")
        print(f"   3. Projekt starten: b3nb0x-plc project run {path}")

    elif args.action == "open":
        if not args.name:
            print("❌ Bitte Projekt-Datei angeben: b3nb0x-plc project open <file>")
            sys.exit(1)
        
        proj = pm.open_project(args.name)
        summary = proj.get_summary()
        print(f"📂 Projekt geöffnet: {summary['name']}")
        print(f"   Version: {summary['version']}")
        print(f"   Geräte: {summary['stats']['devices']}")
        print(f"   Blöcke: {summary['stats']['blocks']}")
        print(f"   Variablen: {summary['stats']['variables']}")

    elif args.action == "list":
        projects = pm.list_projects()
        recent = pm.list_recent()
        
        print(f"📁 Verfügbare Projekte ({len(projects)}):\n")
        for p in projects:
            print(f"  📄 {p['name']} v{p['version']}")
            print(f"     Geräte: {p['stats']['devices']}, Blöcke: {p['stats']['blocks']}, Variablen: {p['stats']['variables']}")
            print(f"     {p['file_path']}")
            print()
        
        if recent:
            print(f"🕐 Zuletzt verwendet ({len(recent)}):")
            for r in recent[:5]:
                print(f"  • {r['name']} - {r['path']}")

    elif args.action == "info":
        if not args.name:
            print("❌ Bitte Projekt-Datei angeben: b3nb0x-plc project info <file>")
            sys.exit(1)
        
        proj = Project.load(args.name)
        summary = proj.get_summary()
        
        print(f"📋 Projekt: {summary['name']}")
        print(f"   ID:       {summary['id']}")
        print(f"   Version:  {summary['version']}")
        print(f"   Autor:    {summary['author']}")
        print(f"   Erstellt: {summary['created']}")
        print(f"   Geändert: {summary['modified']}")
        print(f"\n   📱 Geräte ({summary['stats']['devices']}):")
        for d in proj.devices:
            print(f"      • {d.name} ({d.type}) @ {d.host}:{d.port}")
        print(f"\n   📝 Blöcke ({summary['stats']['blocks']}):")
        for b in proj.blocks:
            print(f"      • {b.type}{b.number}: {b.name} [{b.language}]")
        print(f"\n   🏷️  Variablen ({summary['stats']['variables']}):")
        for v in proj.variables:
            print(f"      • {v.name}: {v.data_type} @ {v.address}")

    elif args.action == "run":
        if not args.name:
            print("❌ Bitte Projekt-Datei angeben: b3nb0x-plc project run <file>")
            sys.exit(1)
        
        proj = Project.load(args.name)
        config = proj.to_b3nb0x_plc_config()
        
        # Save temp config and run
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            import yaml
            yaml.dump(config, f, default_flow_style=False)
            temp_config = f.name
        
        print(f"🚀 Starte Projekt: {proj.name}")
        print(f"   Geräte: {len(config['devices'])}")
        
        from .daemon import run
        run(temp_config)


def main():
    ap = argparse.ArgumentParser(
        prog="b3nb0x-plc",
        description="B3nB0x-PLC daemon - S7/Modbus to MQTT Bridge",
        epilog="Beispiele:\n"
               "  b3nb0x-plc --config /etc/b3nb0x-plc/b3nb0x-plc.yaml   Daemon starten\n"
               "  b3nb0x-plc quickstart                              Schnelleinweisung\n"
               "  b3nb0x-plc import-ha modbus.yaml -o b3nb0x-plc.yaml HA Config importieren\n"
               "  b3nb0x-plc discover 192.168.1.0/24                 Netzwerk scannen\n"
               "  b3nb0x-plc convert-logo ~/Controll_Logo/           Controll_Logo importieren\n",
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
    import_parser.add_argument("-o", "--output", help="Ausgabedatei (B3nB0x-PLC YAML)")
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
    convert_parser.add_argument("-o", "--output", help="Ausgabedatei (B3nB0x-PLC YAML)")
    convert_parser.add_argument("--mqtt-host", default="localhost", help="MQTT Broker Host")
    convert_parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT Broker Port")

    # REST API Bridge
    rest_parser = subparsers.add_parser("rest-api", help="REST API Bridge starten (opc-blockly-Bridge style)")
    rest_parser.add_argument("--host", default="0.0.0.0", help="Bind Host")
    rest_parser.add_argument("--port", "-p", type=int, default=8089, help="Port (default: 8089)")
    rest_parser.add_argument("--opcua", action="append", help="OPC-UA Endpoint (z.B. opc.tcp://192.168.1.100:4840)")
    rest_parser.add_argument("--mqtt-host", default="localhost", help="MQTT Broker Host")
    rest_parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT Broker Port")

    # OPC-UA Client (read/write single node)
    opcua_parser = subparsers.add_parser("opcua", help="OPC-UA Client (einzelnen Node lesen/schreiben)")
    opcua_parser.add_argument("endpoint", help="OPC-UA Endpoint (z.B. opc.tcp://localhost:4840)")
    opcua_parser.add_argument("node_id", help="Node ID (z.B. ns=2;i=1001)")
    opcua_parser.add_argument("value", nargs="?", help="Wert zum Schreiben (optional)")

    # Web Dashboard (Modern UI)
    web_parser = subparsers.add_parser("web", help="Modernes Web Dashboard starten")
    web_parser.add_argument("--host", default="0.0.0.0", help="Bind Host")
    web_parser.add_argument("--port", "-p", type=int, default=8090, help="Port (default: 8090)")

    # Module Management
    modules_parser = subparsers.add_parser("modules", help="Module verwalten")
    modules_parser.add_argument("action", choices=["list", "enable", "disable", "status"], help="Aktion")
    modules_parser.add_argument("module", nargs="?", help="Module ID (für enable/disable)")

    # Project Management (TIA Portal style)
    proj_parser = subparsers.add_parser("project", help="Projekt verwalten (TIA Portal style)")
    proj_parser.add_argument("action", choices=["new", "open", "list", "info", "save", "run"], help="Aktion")
    proj_parser.add_argument("name", nargs="?", help="Projekt-Name oder Datei-Pfad")
    proj_parser.add_argument("--template", "-t", default="empty", choices=["empty", "s7_1500", "logo", "modbus"], help="Projekt-Template")
    proj_parser.add_argument("--dir", "-d", help="Projekt-Verzeichnis")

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

    if args.command == "rest-api":
        cmd_rest_api(args)
        sys.exit(0)

    if args.command == "opcua":
        cmd_opcua_client(args)
        sys.exit(0)

    if args.command == "web":
        cmd_web_dashboard(args)
        sys.exit(0)

    if args.command == "modules":
        cmd_modules(args)
        sys.exit(0)

    if args.command == "project":
        cmd_project(args)
        sys.exit(0)

    # No subcommand - daemon mode or help
    if not args.config:
        if not args.command:
            show_welcome()
            print("❌ Fehler: --config ist erforderlich für den Daemon-Start\n")
        ap.print_help()
        if not args.command:
            print("\n💡 Tipp: 'b3nb0x-plc quickstart' für eine Einweisung")
            print("💡 Tipp: 'b3nb0x-plc discover 192.168.1.0/24' um Geräte zu finden")
        sys.exit(0 if args.command else 1)

    # Start daemon
    from .daemon import run
    run(args.config)


if __name__ == "__main__":
    main()
