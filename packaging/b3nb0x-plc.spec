# Override macros for cross-distro compatibility (Ubuntu/Debian + Fedora/RHEL)
%define _libdir /usr/lib
%define _unitdir /usr/lib/systemd/system
%define _python3_sitelib /usr/lib/python3/dist-packages

Name:           b3nb0x-plc
Version:        2.0.0
Release:        1%{?dist}
Summary:        Open S7/Modbus-to-MQTT bridge with Home Assistant and Node-RED integration
License:        MIT
URL:            https://github.com/b3nb0x/B3nB0x-PLC
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch

Requires:       python3 >= 3.9
Requires:       python3-pyyaml
Requires:       python3-paho-mqtt
Requires:       python3-pymodbus
# python3-snap7 is optional (pip install python-snap7)
Recommends:     python3-snap7
Recommends:     mosquitto

%description
B3nB0x-PLC is a Linux-only, open alternative to parts of the Siemens TIA/Step7
ecosystem: it polls S7 (snap7, incl. LOGO! 0BA7/0BA8) and Modbus TCP devices,
publishes values over MQTT, and emits Home Assistant discovery messages.
Includes Node-RED nodes, engineering editor (IEC 61131-3 ST subset),
web-HMI dashboard and a soft-SPS simulator.

%prep
%setup -q

%build
# Nothing to build - pure Python

%install
rm -rf %{buildroot}

# Python modules (distro-agnostic location: /usr/lib/b3nb0x-plc/python)
PYDIR=/usr/lib/b3nb0x-plc/python
mkdir -p %{buildroot}${PYDIR}
cp -r src/core/b3nb0x_plc %{buildroot}${PYDIR}/
cp -r src/eng/b3nb0x_plc_eng %{buildroot}${PYDIR}/

# Remove test files and cache
find %{buildroot}${PYDIR} -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
find %{buildroot}${PYDIR} -name '*.pyc' -delete 2>/dev/null || true
find %{buildroot}${PYDIR} -name 'test_*.py' -delete 2>/dev/null || true

# Binaries with PYTHONPATH wrapper
mkdir -p %{buildroot}%{_bindir}

cat > %{buildroot}%{_bindir}/b3nb0x-plc << 'EOF'
#!/bin/bash
export PYTHONPATH="/usr/lib/b3nb0x-plc/python${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m b3nb0x_plc.cli "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/b3nb0x-plc

cat > %{buildroot}%{_bindir}/b3nb0x-plc-sim << 'EOF'
#!/bin/bash
export PYTHONPATH="/usr/lib/b3nb0x-plc/python${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m b3nb0x_plc.sim "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/b3nb0x-plc-sim

cat > %{buildroot}%{_bindir}/b3nb0x-plc-eng << 'EOF'
#!/bin/bash
export PYTHONPATH="/usr/lib/b3nb0x-plc/python${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m b3nb0x_plc_eng.server "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/b3nb0x-plc-eng

cat > %{buildroot}%{_bindir}/b3nb0x-plc-hmi << 'EOF'
#!/bin/bash
exec /usr/bin/python3 /usr/share/b3nb0x-plc/hmi.py "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/b3nb0x-plc-hmi

# REST API Bridge wrapper
cat > %{buildroot}%{_bindir}/b3nb0x-plc-rest-api << 'EOF'
#!/bin/bash
export PYTHONPATH="/usr/lib/b3nb0x-plc/python${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m b3nb0x_plc.rest_bridge "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/b3nb0x-plc-rest-api

# Web Dashboard wrapper (Modern UI)
cat > %{buildroot}%{_bindir}/b3nb0x-plc-web << 'EOF'
#!/bin/bash
export PYTHONPATH="/usr/lib/b3nb0x-plc/python${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m b3nb0x_plc.web_ui "$@"
EOF
chmod 755 %{buildroot}%{_bindir}/b3nb0x-plc-web

# Config
mkdir -p %{buildroot}%{_sysconfdir}/b3nb0x-plc
install -m 644 packaging/b3nb0x-plc.example.yaml %{buildroot}%{_sysconfdir}/b3nb0x-plc/b3nb0x-plc.yaml.example

# Systemd services
mkdir -p %{buildroot}/usr/lib/systemd/system
install -m 644 packaging/b3nb0x-plc.service %{buildroot}/usr/lib/systemd/system/b3nb0x-plc.service
install -m 644 packaging/b3nb0x-plc-web.service %{buildroot}/usr/lib/systemd/system/b3nb0x-plc-web.service
install -m 644 packaging/b3nb0x-plc-rest-api.service %{buildroot}/usr/lib/systemd/system/b3nb0x-plc-rest-api.service
install -m 644 packaging/b3nb0x-plc-hmi.service %{buildroot}/usr/lib/systemd/system/b3nb0x-plc-hmi.service
install -m 644 packaging/b3nb0x-plc-engineering.service %{buildroot}/usr/lib/systemd/system/b3nb0x-plc-engineering.service

# State directory
mkdir -p %{buildroot}/var/lib/b3nb0x-plc

# HMI
mkdir -p %{buildroot}%{_datadir}/b3nb0x-plc
install -m 644 src/hmi/b3nb0x_plc_hmi.py %{buildroot}%{_datadir}/b3nb0x-plc/hmi.py

# Node-RED
mkdir -p %{buildroot}%{_datadir}/node-red/b3nb0x-plc/nodes
install -m 644 src/nodered/package.json %{buildroot}%{_datadir}/node-red/b3nb0x-plc/
install -m 644 src/nodered/nodes/* %{buildroot}%{_datadir}/node-red/b3nb0x-plc/nodes/

# Home Assistant custom component
mkdir -p %{buildroot}%{_datadir}/hass-custom-components/b3nb0x_plc
cp -r custom_components/b3nb0x_plc/. %{buildroot}%{_datadir}/hass-custom-components/b3nb0x_plc/

# Documentation
mkdir -p %{buildroot}%{_docdir}/b3nb0x-plc
install -m 644 packaging/QUICKSTART.md %{buildroot}%{_docdir}/b3nb0x-plc/QUICKSTART.md

%pre
# Create user and group
getent group b3nb0x-plc >/dev/null || groupadd -r b3nb0x-plc
getent passwd b3nb0x-plc >/dev/null || useradd -r -g b3nb0x-plc -d /var/lib/b3nb0x-plc -s /usr/sbin/nologin -c "B3nB0x-PLC daemon" b3nb0x-plc

%post
# Create config if not exists
if [ ! -f /etc/b3nb0x-plc/b3nb0x-plc.yaml ]; then
    cp /etc/b3nb0x-plc/b3nb0x-plc.yaml.example /etc/b3nb0x-plc/b3nb0x-plc.yaml
    echo "Created default config at /etc/b3nb0x-plc/b3nb0x-plc.yaml"
fi

# Fix permissions - WICHTIG für Web Dashboard!
chown -R b3nb0x-plc:b3nb0x-plc /var/lib/b3nb0x-plc 2>/dev/null || true
chown -R b3nb0x-plc:b3nb0x-plc /etc/b3nb0x-plc 2>/dev/null || true
chmod 755 /etc/b3nb0x-plc
chmod 644 /etc/b3nb0x-plc/*.yaml /etc/b3nb0x-plc/*.json 2>/dev/null || true

# Reload systemd
systemctl daemon-reload >/dev/null 2>&1 || true

# Enable and start web dashboard (auto-start on boot)
systemctl enable b3nb0x-plc-web >/dev/null 2>&1 || true
systemctl start b3nb0x-plc-web >/dev/null 2>&1 || true

# Enable and start REST API
systemctl enable b3nb0x-plc-rest-api >/dev/null 2>&1 || true
systemctl start b3nb0x-plc-rest-api >/dev/null 2>&1 || true

# Enable and start HMI (backend for proxy)
systemctl enable b3nb0x-plc-hmi >/dev/null 2>&1 || true
systemctl start b3nb0x-plc-hmi >/dev/null 2>&1 || true

# Enable and start Engineering Editor (backend for proxy)
systemctl enable b3nb0x-plc-engineering >/dev/null 2>&1 || true
systemctl start b3nb0x-plc-engineering >/dev/null 2>&1 || true

# Get server IP for display
SERVER_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
[ -z "$SERVER_IP" ] && SERVER_IP="localhost"

# Welcome message
echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║          B3nB0x-PLC erfolgreich installiert!                 ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "📖 Nächste Schritte:"
echo "   1. Konfiguration anpassen:  sudo nano /etc/b3nb0x-plc/b3nb0x-plc.yaml"
echo "   2. Einweisung anzeigen:     b3nb0x-plc quickstart"
echo ""
echo "🌐 Web Dashboard (automatisch gestartet):"
echo "   Lokal:    http://localhost:8090"
if [ "$SERVER_IP" != "localhost" ]; then
    echo "   Netzwerk: http://${SERVER_IP}:8090"
fi
echo ""
echo "🔌 REST API (automatisch gestartet):"
echo "   Lokal:    http://localhost:8089/api"
if [ "$SERVER_IP" != "localhost" ]; then
    echo "   Netzwerk: http://${SERVER_IP}:8089/api"
fi
echo ""
echo "🛠️  Dienste verwalten:"
echo "   sudo systemctl status b3nb0x-plc-web"
echo "   sudo systemctl restart b3nb0x-plc-web"
echo "   sudo systemctl stop b3nb0x-plc-web"
echo ""
echo "📚 Dokumentation: /usr/share/doc/b3nb0x-plc/QUICKSTART.md"
echo ""

%preun
if [ $1 -eq 0 ]; then
    systemctl stop b3nb0x-plc >/dev/null 2>&1 || true
    systemctl disable b3nb0x-plc >/dev/null 2>&1 || true
fi

%postun
systemctl daemon-reload >/dev/null 2>&1 || true

%files
%license LICENSE
%doc README.md
%doc %{_docdir}/b3nb0x-plc/QUICKSTART.md
%{_bindir}/b3nb0x-plc
%{_bindir}/b3nb0x-plc-sim
%{_bindir}/b3nb0x-plc-eng
%{_bindir}/b3nb0x-plc-hmi
%{_bindir}/b3nb0x-plc-rest-api
%{_bindir}/b3nb0x-plc-web
/usr/lib/b3nb0x-plc/python/
%dir %{_sysconfdir}/b3nb0x-plc
%config(noreplace) %{_sysconfdir}/b3nb0x-plc/b3nb0x-plc.yaml.example
/usr/lib/systemd/system/b3nb0x-plc.service
/usr/lib/systemd/system/b3nb0x-plc-web.service
/usr/lib/systemd/system/b3nb0x-plc-rest-api.service
/usr/lib/systemd/system/b3nb0x-plc-hmi.service
/usr/lib/systemd/system/b3nb0x-plc-engineering.service
%dir /var/lib/b3nb0x-plc
%{_datadir}/b3nb0x-plc/hmi.py
%dir %{_datadir}/node-red/b3nb0x-plc
%{_datadir}/node-red/b3nb0x-plc/package.json
%dir %{_datadir}/node-red/b3nb0x-plc/nodes
%{_datadir}/node-red/b3nb0x-plc/nodes/*
%dir %{_datadir}/hass-custom-components/b3nb0x_plc
%{_datadir}/hass-custom-components/b3nb0x_plc/*

%changelog
* Fri Dec 04 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 2.0.0-1
- Renamed project to B3nB0x-PLC: package b3nb0x-plc, Python package b3nb0x_plc,
  daemon b3nb0x-plcd, units b3nb0x-plc*.service, config /etc/b3nb0x-plc/b3nb0x-plc.yaml,
  MQTT base topic b3nb0x_plc. Existing installations must migrate their config.
- HA discovery: one device per PLC, connectivity sensor, MQTT last will

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-17
- LOGO! 8 (0BA8) specific detection and documentation
- New: identify_logo8() - model-specific detection
- New: LOGO8_VM_MAP - VM memory mapping table
- New: LOGO8_PORTS - port/protocol mapping
- Web UI: Shows VM-Mapping for LOGO! devices
- Web UI: Enhanced config hints for 0BA8
- Web UI: Shows ports (102, 510, 80) and protocols
- New doc: docs/LOGO8_DETECTION.md (complete guide)
- Detection by MAC (00:1C:06 = LOGO! 8)
- Detection by ports (102=S7, 510=Modbus, 80=Web)
- Status: ready / webserver_only / needs_config / unknown

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-16
- Online Diagnose: Siemens MAC address detection
- Detects LOGO! and S7 devices by MAC OUI (even without open ports)
- SIEMENS_MAC_PREFIXES: 00:1c:06 (LOGO!), 00:0e:c6, 00:50:c2, etc.
- New: identify_by_mac() - identify Siemens by MAC prefix
- New: get_mac_from_arp() - get MAC from ARP table
- Devices without open ports shown as "Konfiguration erforderlich"
- Yellow warning badge for devices needing configuration
- Config hint shown in device card (how to enable S7)
- Buttons disabled for unconfigured devices
- Status: online / needs_config / offline
- Tested with LOGO! 7 on 10.0.0.45 (MAC 00:1c:06:10:bf:6f)

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-15
- Online Diagnose: Configurable scan interval via GUI
- Default scan interval: 90 seconds (was 30)
- Minimum scan interval: 90 seconds (enforced)
- Maximum scan interval: 3600 seconds (1 hour)
- Settings saved to /etc/b3nb0x-plc/online_scan.json
- New API: GET /api/online/config - read scan config
- New API: POST /api/online/config - set scan interval
- Web UI: Scan interval input field with save button
- Web UI: Live validation (min 90s)
- Web UI: Toast notification on save
- Settings persist across restarts

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-14
- Online Diagnose: Only shows supported PLC types
- Supported: LOGO! (🟡), S7 Siemens (🔷), Modbus (🔌), OPC-UA (🔗)
- All other devices (PCs, routers, etc.) are hidden
- SUPPORTED_PLC_TYPES configuration with icons and ports
- Devices remain in list when offline (marked OFFLINE, not deleted)
- New devices added automatically on scan
- Cyclic network scan every 30 seconds (background thread)
- Auto-scan on first page load
- Web UI shows supported types info banner
- Web UI shows PLC count (online/total) instead of all devices
- Device cards show: IP, Port, Protocol, Last scan time
- Color-coded borders (green=online, gray=offline)
- New buttons: Test device, Read variables
- API: only_plc parameter (default: true)
- API: Returns supported_types list

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-13
- Enhanced network scanning: Multiple methods (ARP, TCP, Ping, nmap)
- New: get_arp_table() - reads system ARP table (fast, no ping needed)
- New: scan_network_arp() - uses ARP table for device discovery
- New: scan_network_tcp() - TCP port scan (22, 80, 443, 102, 502, etc.)
- New: scan_network_nmap() - uses nmap if installed
- Auto method: ARP first, then TCP, then Ping for complete coverage
- Scan methods configurable via API (method=arp|tcp|ping|nmap|auto)
- Devices now show MAC address from ARP table
- Devices tagged with discovery method (ARP/TCP/Ping/nmap)
- Open ports listed for TCP-discovered devices
- Faster and more reliable than ping-only scanning
- Works even if ICMP (ping) is blocked

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-12
- Online Diagnose: Real network scanning (no more demo devices!)
- New: ping_host() - checks if host is online via ICMP ping
- New: check_port() - checks if TCP port is open
- New: identify_device() - identifies PLC type by port (S7/Modbus/OPC-UA/LOGO!)
- New: scan_network_for_devices() - full subnet scan (parallel, fast)
- New: scan_and_update_devices() - updates device list automatically
- New API: POST /api/online/scan - manual network scan trigger
- New API: GET /api/online/devices - includes subnet and last scan time
- Auto-rescan every 30 seconds in background
- Web UI: "Netzwerk scannen" button with progress
- Web UI: Shows subnet, last scan time, scan status
- Web UI: Auto-scan on first load if no devices found
- Devices now show real IP, hostname, protocol, port
- Offline devices marked automatically after scan
- Removed hardcoded demo devices (S7-1500, LOGO! 8)

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-11
- Added systemd services for HMI and Engineering backends:
  * b3nb0x-plc-hmi.service (port 8088, backend for /hmi proxy)
  * b3nb0x-plc-engineering.service (port 8080, backend for /engineering proxy)
- All backend services auto-start on installation
- Reverse proxy now works out-of-the-box
- Complete architecture: Web Dashboard (8090) + backends via proxy
- Services: web (8090), rest-api (8089), hmi (8088), engineering (8080)

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-10
- MAJOR: Standalone Web Dashboard mode
- Web Dashboard now runs standalone (no module conflicts)
- Added run_web_ui_standalone() function
- CLI: b3nb0x-plc web runs standalone by default
- CLI: b3nb0x-plc web --with-modules starts all modules
- Systemd service uses standalone mode
- Other modules (REST API, HMI, Engineering) run separately
- Reverse proxy forwards to separate services
- Fixed: No more port conflicts on startup
- Fixed: No more double Web Dashboard instances

* Thu Oct 15 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-9
- MAJOR: Web Dashboard is now BASE MODULE (always running like core)
- Added reverse proxy - ALL UIs accessible via single port 8090:
  * /hmi          -> HMI Dashboard (was port 8088)
  * /engineering  -> Engineering Editor (was port 8080)
  * /api/rest/*   -> REST API (was port 8089)
  * /simulator-web -> Simulator Webserver (was port 8080)
- Removed confusing port numbers from module cards
- All links are now relative paths (no localhost/IP issues)
- Navigation simplified - everything in one place
- Removed JavaScript URL rewriting (no longer needed)
- Module URLs now show access path (e.g., /hmi) not port
- Only ONE port to remember: 8090!
- Tested: All proxy routes working correctly

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-8
- Fixed: HMI server argument error (--host not supported)
- Fixed: HMI fallback page links (localhost → dynamic IP)
- Fixed: Simulator Webserver link (localhost → dynamic IP)
- HMI now starts correctly and shows real HMI dashboard
- All links use window.location.hostname for dynamic IP
- Tested: HMI accessible at http://10.0.0.119:8088

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-7
- Fixed: HMI fallback page links (localhost → dynamic IP)
- Fixed: Simulator Webserver link (localhost → dynamic IP)
- HMI page now uses JavaScript to build Dashboard link
- All links use current hostname/IP automatically
- Added link-external class with data-port attributes
- Tested: Links work from http://10.0.0.119:8090

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-6
- Fixed: Permission denied error in b3nb0x-plc-web service
- /etc/b3nb0x-plc/ now owned by b3nb0x-plc user (was root)
- modules.json now writable by service user
- Web Dashboard service starts correctly again
- Added proper permissions in %post section

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-5
- Added automatic port conflict resolution
- New functions: find_free_port(), is_port_available()
- Modules now check port availability before starting:
  * If configured port is busy, automatically finds next free port
  * Logs show which port is actually used
  * Web UI, REST API, HMI, Engineering all support auto-fallback
- Example: If 8090 is busy, Web UI automatically uses 8091
- Prevents 'Address already in use' errors
- User sees actual port in module status

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-4
- Added systemd services for auto-start:
  * b3nb0x-plc-web.service (Web Dashboard on port 8090)
  * b3nb0x-plc-rest-api.service (REST API on port 8089)
- Services bind to 0.0.0.0 (accessible from network)
- Auto-enabled and started on installation
- Installation shows network IP for remote access
- Added service management instructions to welcome message
- Fixed: Server now starts automatically on boot

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-3
- Fixed: Module toggle failures (homeassistant, nodered, engineering, hmi)
- MQTT module now always enabled (runs in core daemon)
- Removed strict MQTT dependency from homeassistant, nodered, hmi
- Engineering editor: Fixed import (serve instead of run_server)
- Engineering editor: Added eng/ directory to Python path
- All modules now have graceful fallback if optional deps missing
- Tested: All modules can be toggled successfully

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-2
- Fixed: Network access for all UI links
- All links now use dynamic host (IP/hostname) via JavaScript
- Module URLs changed to relative paths with data-port attributes
- Navigation links (HMI, Engineering, REST API, etc.) now work
  from any PC in the network
- Added link-external class and rewriteLinks() JavaScript function
- Tested: Access from http://10.0.0.119:8090 works correctly

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 1.0.0-1
- 🎉 v1.0.0 RELEASE - Vollwertige TIA Portal Alternative!
- v0.9.0 übersprungen: "Größere Änderungen vorgenommen"
- SFC Editor (sfc_editor.py):
  * Sequential Function Chart / Ablaufsprache / GRAFCET
  * Die 5. IEC 61131-3 Sprache (komplett!)
  * Steps, Transitions, Actions, Branches, Jumps
  * 10 Action Types (N, S, R, P, D, L, SL, DS, SD, P1, P0)
  * Alternative & Parallel Branches
  * Export to Structured Text (CASE statement)
  * SVG-based graphical editor
- Deployment System (deployment.py):
  * Upload/Download to/from real PLCs
  * Compare Online vs Offline
  * RUN/STOP mode control
  * Backup/Restore
  * S7, Modbus, OPC-UA support
  * Progress tracking
- All 5 IEC 61131-3 Languages now supported:
  ✅ ST (Structured Text)
  ✅ LAD (Ladder Diagram / Kontaktplan)
  ✅ FBD (Function Block Diagram)
  ✅ SFC (Sequential Function Chart) ← NEU!
  ✅ IL (Instruction List) - via ST export
- 11 new tests for v1.0.0 features (135 total)

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-10
- v0.8.0: Libraries, Versioning (Git), Multiuser/Teamwork
- Library System (library.py):
  * Global library manager (install, update, remove, search)
  * Built-in libraries: Standard (IEC 61131-3), Math, Communication
  * 50+ standard functions (TON, TOF, R_TRIG, SIN, COS, PID, etc.)
  * Library categories (Standard, Math, Comm, Drives, Building, etc.)
  * Import/Export libraries
  * Inspired by OSCAT (no code copied!)
- Version Control (versioning.py):
  * Git integration for projects
  * Init, commit, push, pull
  * Branch management
  * History and diff viewing
  * Tags for releases
- Multiuser/Teamwork (multiuser.py):
  * Central collaboration server (port 8091)
  * User management (login, roles: viewer/editor/admin/owner)
  * Project locking (who is editing what)
  * Real-time chat and code comments
  * Activity feed
  * User presence (online/away/offline)
- 13 new tests for v0.8.0 features (124 total)

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-9
- v0.7.0: FBD Editor, Simulator Pro, Trace/Record
- FBD Editor (fbd_editor.py):
  * SVG-based Function Block Diagram editor (IEC 61131-3)
  * 27 block types: logic, math, compare, select, convert, limit, timer, counter
  * Drag & drop from palette
  * Pin connections with wires
  * Export to Structured Text (ST)
  * Inspired by Beremiz (no code copied!)
- Simulator Pro (simulator_pro.py):
  * Extended Soft-PLC with S7-PLCSIM-like features
  * S7-1200/1500/300/400, LOGO! simulation
  * Integrated webserver (like real PLCs on port 8080)
  * I/O simulation (force inputs, monitor outputs)
  * Real-time cycle simulation
  * ST program execution
- Trace/Record (trace_record.py):
  * Time-series data recording
  * Configurable sample rate (10ms - 1s)
  * Trigger modes: manual, rising, falling, above, below
  * Pre/post-trigger buffering
  * SVG chart visualization
  * CSV/JSON export
  * SQLite persistence (optional)
  * Inspired by InfluxDB + Grafana (no code copied!)
- GitHub Research: OpenPLC, Beremiz, InfluxDB, Grafana, RapidScada
- 12 new tests for v0.7.0 features (111 total)

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-8
- TIA Portal Alternative Features (Steps 1-4):
  Step 1: Project Management UI (project_ui.py)
    - Project list page with cards
    - Create project with templates
    - Project detail with tree editor
    - Edit devices, blocks, variables
  Step 2: Hardware Configurator (hardware_config.py)
    - Device library (S7-300/1200/1500, LOGO!, Modbus, OPC-UA, Wago, RPi)
    - Graphical rack/slot visualization
    - Drag & drop device placement
    - Device properties editor
    - Network view
  Step 3: LAD Editor (lad_editor.py)
    - SVG-based graphical editor (IEC 61131-3)
    - Element palette: contacts (NO/NC/P/N), coils, function blocks
    - Drag & drop programming
    - Rung-based structure
    - Export to Structured Text (ST)
    - Zoom, pan, selection
  Step 4: Online Diagnostics (online_diag.py)
    - Watch Table with live values
    - Force/Modify variables
    - Device status monitoring (online/offline/error)
    - Response time, poll statistics
    - Auto-refresh every 2 seconds
- 17 new tests for TIA features (99 total)
- NO CODE FROM SIEMENS - Pure open-source implementation!

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-7
- Added project management system (project.py) - TIA Portal style!
- Create/open/save projects (.plcproj format)
- Project templates: empty, s7_1500, logo, modbus
- Project contains: devices, program blocks, variables/tags
- Tag table with address parsing (DB, I/O, M)
- Recent projects list
- New command: b3nb0x-plc project (new/open/list/info/save/run)
- Project-to-config conversion for runtime
- 27 new tests for project system (82 total)
- Added ROADMAP_TIA_ALTERNATIVE.md

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-6
- Added modular plugin system (modules.py)
- 15 modules: core, mqtt, opcua-server, opcua-client, rest-api,
  web-ui, hmi, engineering, nodered, homeassistant, openhab,
  simulator, sniffer, discovery, ha-import
- Added modern Web Dashboard (web_ui.py)
  - Dark/Light mode
  - Responsive design
  - Module management (enable/disable/restart)
  - Live status monitoring
  - Category filtering & search
- New command: b3nb0x-plc web (Web Dashboard)
- New command: b3nb0x-plc modules (Module management CLI)
- New binary: b3nb0x-plc-web
- 16 new tests for module system (55 total)

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-5
- Added OPC-UA Client driver (opcua_client.py)
- Added REST API Bridge (rest_bridge.py) - inspired by opc-blockly-Bridge
- New command: b3nb0x-plc rest-api (HTTP API for OPC-UA & PLC values)
- New command: b3nb0x-plc opcua (single node read/write)
- New binary: b3nb0x-plc-rest-api
- REST API endpoints: /api/health, /api/devices, /api/values,
  /api/value/{device}/{register}, /api/opc/read, /api/opc/write
- Blockly-compatible API for visual programming
- CORS support for web applications
- 17 new tests for REST bridge & OPC-UA client (39 total)

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-4
- Added Home Assistant config import (b3nb0x-plc import-ha)
- Added Controll_Logo project converter (b3nb0x-plc convert-logo)
- Added LOGO!/Modbus/S7 network discovery (b3nb0x-plc discover)
- Added ha_import.py module for HA YAML to B3nB0x-PLC conversion
- Added logo_discovery.py module for network scanning
- Supports Controll_Logo fragment YAML files
- Auto-detects LOGO! devices (port 510)
- 11 new tests for HA import functionality

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-3
- Added quickstart/welcome commands to CLI
- Added QUICKSTART.md documentation
- Added welcome message on installation
- Improved --help output with examples

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-2
- Fixed macros for Ubuntu/Debian compatibility
- Fixed systemd unit directory
- Fixed Python module path

* Wed Oct 14 2026 b3n-secu <65652306+b3n-secu@users.noreply.github.com> - 0.1.0-1
- Initial RPM package with rpmbuild
- Fixed Python module path (distro-agnostic)
- Auto-create config on install
- Create b3nb0x-plc user/group
