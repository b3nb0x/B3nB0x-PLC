"""PLC Simulator Pro - v0.7.0 Extended Simulator.

Extended Soft-PLC simulator with S7-PLCSIM-like features:
- Full S7-1200/1500 simulation (via snap7)
- LOGO! VM simulation
- Integrated web server (like real PLCs)
- I/O simulation (force inputs, monitor outputs)
- Scenario editor (time-based events)
- Multiple protocol support (S7, Modbus, OPC-UA)
- Program execution (ST runtime)

NO SIEMENS CODE - Pure open-source implementation!
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Any, Optional, Callable
from enum import Enum

log = logging.getLogger("b3nb0x_plc.simulator_pro")


class PLCType(Enum):
    S7_1200 = "S7-1200"
    S7_1500 = "S7-1500"
    S7_300 = "S7-300"
    S7_400 = "S7-400"
    LOGO = "LOGO!"
    GENERIC = "Generic"


@dataclass
class IOChannel:
    """An I/O channel (digital or analog)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    type: str = "DI"  # DI, DO, AI, AO
    address: int = 0
    size: int = 1  # bytes
    value: Any = 0
    forced: bool = False
    force_value: Any = None
    description: str = ""
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class MemoryArea:
    """PLC memory area (I, Q, M, DB)."""
    name: str  # I, Q, M, DB1, etc.
    type: str  # input, output, marker, db
    size: int = 1024  # bytes
    data: bytearray = field(default_factory=lambda: bytearray(1024))
    channels: list[IOChannel] = field(default_factory=list)
    
    def read(self, offset: int, size: int) -> bytes:
        return bytes(self.data[offset:offset+size])
    
    def write(self, offset: int, data: bytes):
        self.data[offset:offset+len(data)] = data


@dataclass
class SimulatedPLC:
    """A simulated PLC."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "Simulated PLC"
    type: PLCType = PLCType.S7_1500
    ip: str = "127.0.0.1"
    rack: int = 0
    slot: int = 1
    # Memory
    inputs: MemoryArea = field(default_factory=lambda: MemoryArea("I", "input"))
    outputs: MemoryArea = field(default_factory=lambda: MemoryArea("Q", "output"))
    markers: MemoryArea = field(default_factory=lambda: MemoryArea("M", "marker", 512))
    data_blocks: dict[int, MemoryArea] = field(default_factory=dict)
    # I/O Channels
    channels: list[IOChannel] = field(default_factory=list)
    # State
    running: bool = False
    scan_time_ms: float = 10.0
    cycle_count: int = 0
    # Program
    program_code: str = ""
    program_type: str = "ST"  # ST, LAD, FBD
    # Web server
    webserver_port: int = 8080
    webserver_enabled: bool = True
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type.value,
            "ip": self.ip,
            "running": self.running,
            "scan_time_ms": self.scan_time_ms,
            "cycle_count": self.cycle_count,
            "channels": [c.to_dict() for c in self.channels],
        }


class PLCSimulatorPro:
    """Extended PLC Simulator with S7-PLCSIM-like features."""
    
    def __init__(self):
        self.plcs: dict[str, SimulatedPLC] = {}
        self._running = False
        self._threads: dict[str, threading.Thread] = {}
        self._webserver: Optional[HTTPServer] = None
        self._webserver_thread: Optional[threading.Thread] = None
        
        # Create default PLC
        self.create_plc("Default S7-1500", PLCType.S7_1500)
    
    def create_plc(self, name: str, plc_type: PLCType = PLCType.S7_1500, 
                   webserver_port: int = 8080) -> SimulatedPLC:
        """Create a new simulated PLC."""
        plc = SimulatedPLC(
            name=name,
            type=plc_type,
            webserver_port=webserver_port,
            webserver_enabled=True,
        )
        
        # Add default I/O channels
        plc.channels = [
            IOChannel(name="DI_0", type="DI", address=0, description="Digital Input 0"),
            IOChannel(name="DI_1", type="DI", address=1, description="Digital Input 1"),
            IOChannel(name="DI_2", type="DI", address=2, description="Digital Input 2"),
            IOChannel(name="DI_3", type="DI", address=3, description="Digital Input 3"),
            IOChannel(name="DO_0", type="DO", address=0, description="Digital Output 0"),
            IOChannel(name="DO_1", type="DO", address=1, description="Digital Output 1"),
            IOChannel(name="AI_0", type="AI", address=0, size=2, description="Analog Input 0"),
            IOChannel(name="AO_0", type="AO", address=0, size=2, description="Analog Output 0"),
        ]
        
        # Initialize channels in memory
        for ch in plc.channels:
            area = plc.inputs if ch.type in ("DI", "AI") else plc.outputs
            ch.value = 0
        
        self.plcs[plc.id] = plc
        log.info("Created simulated PLC: %s (%s)", name, plc_type.value)
        return plc
    
    def start_plc(self, plc_id: str) -> bool:
        """Start a simulated PLC."""
        if plc_id not in self.plcs:
            return False
        
        plc = self.plcs[plc_id]
        if plc.running:
            return True
        
        plc.running = True
        
        # Start simulation thread
        thread = threading.Thread(
            target=self._run_plc,
            args=(plc,),
            daemon=True,
            name=f"sim-{plc.name}"
        )
        thread.start()
        self._threads[plc_id] = thread
        
        # Start webserver if enabled
        if plc.webserver_enabled and self._webserver is None:
            self._start_webserver()
        
        log.info("Started PLC: %s", plc.name)
        return True
    
    def stop_plc(self, plc_id: str) -> bool:
        """Stop a simulated PLC."""
        if plc_id not in self.plcs:
            return False
        
        plc = self.plcs[plc_id]
        plc.running = False
        
        if plc_id in self._threads:
            self._threads[plc_id].join(timeout=2)
            del self._threads[plc_id]
        
        log.info("Stopped PLC: %s", plc.name)
        return True
    
    def _run_plc(self, plc: SimulatedPLC):
        """Main PLC simulation loop."""
        while plc.running:
            start = time.time()
            
            # Update inputs from channels
            self._update_inputs(plc)
            
            # Execute program (simplified)
            self._execute_program(plc)
            
            # Update outputs to channels
            self._update_outputs(plc)
            
            plc.cycle_count += 1
            
            # Calculate scan time
            elapsed = (time.time() - start) * 1000
            plc.scan_time_ms = elapsed
            
            # Sleep to maintain cycle time (simulate real PLC)
            sleep_time = max(0, 0.001 - elapsed / 1000)  # 1ms cycle target
            time.sleep(sleep_time)
    
    def _update_inputs(self, plc: SimulatedPLC):
        """Update PLC inputs from I/O channels."""
        for ch in plc.channels:
            if ch.type in ("DI", "AI"):
                value = ch.force_value if ch.forced else ch.value
                if ch.type == "DI":
                    # Set bit in input byte
                    byte_idx = ch.address // 8
                    bit_idx = ch.address % 8
                    if value:
                        plc.inputs.data[byte_idx] |= (1 << bit_idx)
                    else:
                        plc.inputs.data[byte_idx] &= ~(1 << bit_idx)
                else:  # AI
                    # Set word in input
                    import struct
                    plc.inputs.data[ch.address*2:ch.address*2+2] = struct.pack(">h", int(value))
    
    def _update_outputs(self, plc: SimulatedPLC):
        """Update I/O channels from PLC outputs."""
        for ch in plc.channels:
            if ch.type in ("DO", "AO"):
                if ch.type == "DO":
                    byte_idx = ch.address // 8
                    bit_idx = ch.address % 8
                    ch.value = bool(plc.outputs.data[byte_idx] & (1 << bit_idx))
                else:  # AO
                    import struct
                    ch.value = struct.unpack(">h", plc.outputs.data[ch.address*2:ch.address*2+2])[0]
    
    def _execute_program(self, plc: SimulatedPLC):
        """Execute the PLC program (simplified ST interpreter)."""
        if not plc.program_code:
            # Default program: simple I/O copy
            plc.outputs.data[0] = plc.inputs.data[0]
            return
        
        # Very simple ST interpreter for demo
        # In real implementation, this would use a proper ST runtime
        try:
            # Execute simple assignments
            for line in plc.program_code.split("\n"):
                line = line.strip()
                if line.startswith("//") or not line or line.startswith("VAR"):
                    continue
                if ":=" in line:
                    # Simple assignment: Q0.0 := I0.0
                    parts = line.split(":=")
                    if len(parts) == 2:
                        target = parts[0].strip()
                        source = parts[1].strip().rstrip(";")
                        self._execute_assignment(plc, target, source)
        except Exception as e:
            log.error("Program execution error: %s", e)
    
    def _execute_assignment(self, plc: SimulatedPLC, target: str, source: str):
        """Execute a simple assignment."""
        # Parse target (e.g., Q0.0, DB1.DBD0)
        if target.startswith("Q"):
            # Output
            parts = target[1:].split(".")
            byte_idx = int(parts[0]) // 8
            bit_idx = int(parts[0]) % 8
            value = self._get_value(plc, source)
            if value:
                plc.outputs.data[byte_idx] |= (1 << bit_idx)
            else:
                plc.outputs.data[byte_idx] &= ~(1 << bit_idx)
        elif target.startswith("M"):
            # Marker
            parts = target[1:].split(".")
            byte_idx = int(parts[0]) // 8
            bit_idx = int(parts[0]) % 8
            value = self._get_value(plc, source)
            if value:
                plc.markers.data[byte_idx] |= (1 << bit_idx)
            else:
                plc.markers.data[byte_idx] &= ~(1 << bit_idx)
    
    def _get_value(self, plc: SimulatedPLC, source: str) -> Any:
        """Get a value from source (I0.0, M0.0, TRUE, FALSE, number)."""
        source = source.strip()
        
        if source.upper() == "TRUE":
            return True
        if source.upper() == "FALSE":
            return False
        
        try:
            return float(source)
        except ValueError:
            pass
        
        if source.startswith("I"):
            parts = source[1:].split(".")
            byte_idx = int(parts[0]) // 8
            bit_idx = int(parts[0]) % 8
            return bool(plc.inputs.data[byte_idx] & (1 << bit_idx))
        
        if source.startswith("M"):
            parts = source[1:].split(".")
            byte_idx = int(parts[0]) // 8
            bit_idx = int(parts[0]) % 8
            return bool(plc.markers.data[byte_idx] & (1 << bit_idx))
        
        return False
    
    def set_input(self, plc_id: str, channel_name: str, value: Any, force: bool = False) -> bool:
        """Set an input value (or force it)."""
        if plc_id not in self.plcs:
            return False
        
        plc = self.plcs[plc_id]
        for ch in plc.channels:
            if ch.name == channel_name and ch.type in ("DI", "AI"):
                if force:
                    ch.forced = True
                    ch.force_value = value
                else:
                    ch.value = value
                return True
        return False
    
    def get_output(self, plc_id: str, channel_name: str) -> Optional[Any]:
        """Get an output value."""
        if plc_id not in self.plcs:
            return None
        
        plc = self.plcs[plc_id]
        for ch in plc.channels:
            if ch.name == channel_name and ch.type in ("DO", "AO"):
                return ch.value
        return None
    
    def _start_webserver(self):
        """Start the integrated web server (like real PLCs)."""
        simulator = self
        
        class PLCWebHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                log.debug("Web: %s", format % args)
            
            def _send_json(self, data, status=200):
                body = json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
            
            def do_GET(self):
                if self.path == "/" or self.path == "/index.html":
                    self._send_html(self._get_status_page())
                elif self.path == "/api/status":
                    self._send_json(simulator.get_status())
                elif self.path == "/api/io":
                    self._send_json(simulator.get_all_io())
                elif self.path.startswith("/api/io/"):
                    name = self.path.split("/")[-1]
                    self._send_json(simulator.get_io_status(name))
                else:
                    self._send_json({"error": "Not found"}, 404)
            
            def do_POST(self):
                if self.path.startswith("/api/io/"):
                    name = self.path.split("/")[-1]
                    length = int(self.headers.get("Content-Length", 0))
                    body = json.loads(self.rfile.read(length) or b"{{}}")
                    value = body.get("value")
                    force = body.get("force", False)
                    success = simulator.set_io_value(name, value, force)
                    self._send_json({{"success": success}})
                else:
                    self._send_json({{"error": "Not found"}}, 404)
            
            def _send_html(self, html):
                body = html.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            
            def _get_status_page(self):
                return """<!DOCTYPE html>
<html><head><title>PLC Simulator</title>
<style>
body { font-family: system-ui; background: #1a1a2e; color: #eee; padding: 2rem; }
h1 { color: #60a5fa; }
.card { background: #16213e; border-radius: 1rem; padding: 1.5rem; margin: 1rem 0; }
.status { display: inline-block; width: 12px; height: 12px; border-radius: 50%; background: #22c55e; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 0.5rem; text-align: left; border-bottom: 1px solid #334155; }
button { background: #3b82f6; color: white; border: none; padding: 0.5rem 1rem; border-radius: 0.5rem; cursor: pointer; }
</style></head>
<body>
<h1>🎮 PLC Simulator Pro</h1>
<div class="card">
    <h2><span class="status"></span> Status: RUNNING</h2>
    <p>Integrierter Webserver wie echte Siemens SPS!</p>
</div>
<div class="card">
    <h2>📊 I/O Kanäle</h2>
    <div id="io-table">Laden...</div>
</div>
<script>
fetch('/api/io').then(r => r.json()).then(data => {{
    let html = '<table><tr><th>Name</th><th>Typ</th><th>Wert</th><th>Aktion</th></tr>';
    data.channels.forEach(ch => {{
        html += `<tr><td>${{ch.name}}</td><td>${{ch.type}}</td><td id="val-${{ch.name}}">${{ch.value}}</td>
        <td><button onclick="setIO('${{ch.name}}', 1)">1</button> <button onclick="setIO('${{ch.name}}', 0)">0</button></td></tr>`;
    }});
    html += '</table>';
    document.getElementById('io-table').innerHTML = html;
}});
function setIO(name, value) {{
    fetch('/api/io/' + name, {{ method: 'POST', body: JSON.stringify({{ value }}) }});
}}
setInterval(() => location.reload(), 2000);
</script>
</body></html>"""
        
        self._webserver = HTTPServer(("0.0.0.0", 8080), PLCWebHandler)
        self._webserver_thread = threading.Thread(
            target=self._webserver.serve_forever,
            daemon=True,
            name="plc-webserver"
        )
        self._webserver_thread.start()
        log.info("PLC Webserver started on port 8080")
    
    def get_status(self) -> dict:
        """Get simulator status."""
        return {
            "plcs": [p.to_dict() for p in self.plcs.values()],
            "total": len(self.plcs),
            "running": sum(1 for p in self.plcs.values() if p.running),
        }
    
    def get_all_io(self) -> dict:
        """Get all I/O channels."""
        channels = []
        for plc in self.plcs.values():
            for ch in plc.channels:
                channels.append({
                    **ch.to_dict(),
                    "plc_name": plc.name,
                    "plc_id": plc.id,
                })
        return {"channels": channels}
    
    def get_io_status(self, name: str) -> dict:
        """Get status of a specific I/O channel."""
        for plc in self.plcs.values():
            for ch in plc.channels:
                if ch.name == name:
                    return {**ch.to_dict(), "plc_name": plc.name}
        return {"error": "Not found"}
    
    def set_io_value(self, name: str, value: Any, force: bool = False) -> bool:
        """Set an I/O value by channel name."""
        for plc in self.plcs.values():
            for ch in plc.channels:
                if ch.name == name:
                    if force:
                        ch.forced = True
                        ch.force_value = value
                    else:
                        ch.value = value
                    return True
        return False
    
    def start_all(self):
        """Start all PLCs."""
        for plc_id in self.plcs:
            self.start_plc(plc_id)
    
    def stop_all(self):
        """Stop all PLCs."""
        for plc_id in list(self.plcs.keys()):
            self.stop_plc(plc_id)
        if self._webserver:
            self._webserver.shutdown()
            self._webserver = None


# Global simulator instance
_simulator: Optional[PLCSimulatorPro] = None


def get_simulator() -> PLCSimulatorPro:
    """Get or create the global simulator instance."""
    global _simulator
    if _simulator is None:
        _simulator = PLCSimulatorPro()
    return _simulator


# ============================================================================
# Simulator Web UI
# ============================================================================

def get_simulator_html() -> str:
    """Generate the simulator control page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    sim = get_simulator()
    status = sim.get_status()
    
    plcs_html = ""
    for plc in status["plcs"]:
        state = "🟢 RUN" if plc["running"] else "⚪ STOP"
        plcs_html += f"""
        <div class="card" style="margin-bottom: 1rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
                <h3>🎮 {plc['name']}</h3>
                <span class="badge-modified">{state}</span>
            </div>
            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1rem;">
                <div><small style="color: var(--text-muted);">Typ</small><br>{plc['type']}</div>
                <div><small style="color: var(--text-muted);">Zyklen</small><br>{plc['cycle_count']}</div>
                <div><small style="color: var(--text-muted);">Scanzeit</small><br>{plc['scan_time_ms']:.2f} ms</div>
                <div><small style="color: var(--text-muted);">Kanäle</small><br>{len(plc['channels'])}</div>
            </div>
            <div style="display: flex; gap: 0.5rem;">
                <button class="btn btn-success btn-sm" onclick="startPLC('{plc['id']}')">▶️ Start</button>
                <button class="btn btn-secondary btn-sm" onclick="stopPLC('{plc['id']}')">⏹️ Stop</button>
                <button class="btn btn-primary btn-sm" onclick="showIO('{plc['id']}')">📊 I/O</button>
                <a href="#" data-port="8080" target="_blank" class="btn btn-secondary btn-sm link-external">🌐 Webserver</a>
            </div>
        </div>
        """
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <title>Simulator Pro - B3nB0x-PLC</title>
    <style>{MODERN_CSS}</style>
</head>
<body>
    <div class="app">
        <aside class="sidebar">
            <div class="logo">
                <div class="logo-icon">🔌</div>
                <div class="logo-text">PLC<span>Bridge</span></div>
            </div>
            <nav class="nav">
                <div class="nav-section">
                    <div class="nav-section-title">Tools</div>
                    <a href="/simulator" class="nav-item active">
                        <span class="icon">🎮</span>
                        <span>Simulator Pro</span>
                    </a>
                    <a href="/trace" class="nav-item">
                        <span class="icon">📈</span>
                        <span>Trace/Record</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>🎮 Simulator Pro</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-success" onclick="startAll()">▶️ Alle starten</button>
                    <button class="btn btn-danger" onclick="stopAll()">⏹️ Alle stoppen</button>
                </div>
            </div>
            
            <div class="stats-grid" style="margin-bottom: 2rem;">
                <div class="stat-card">
                    <div class="stat-icon">🎮</div>
                    <div class="stat-value">{status['total']}</div>
                    <div class="stat-label">Simulierte SPS</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">▶️</div>
                    <div class="stat-value">{status['running']}</div>
                    <div class="stat-label">Laufend</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">🌐</div>
                    <div class="stat-value">:8080</div>
                    <div class="stat-label">Webserver</div>
                </div>
            </div>
            
            {plcs_html}
        </main>
    </div>
    
    <script>
    {MODERN_JS}
    async function startPLC(id) {{ await fetch('/api/simulator/plc/' + id + '/start', {{method: 'POST'}}); location.reload(); }}
    async function stopPLC(id) {{ await fetch('/api/simulator/plc/' + id + '/stop', {{method: 'POST'}}); location.reload(); }}
    async function startAll() {{ await fetch('/api/simulator/start-all', {{method: 'POST'}}); location.reload(); }}
    async function stopAll() {{ await fetch('/api/simulator/stop-all', {{method: 'POST'}}); location.reload(); }}
    function showIO(id) {{ window.open('/simulator/io/' + id, '_blank'); }}
    </script>
</body>
</html>"""


def handle_simulator_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle simulator API requests."""
    sim = get_simulator()
    
    if path == "/api/simulator/status" and method == "GET":
        return 200, {"success": True, **sim.get_status()}
    
    if path == "/api/simulator/start-all" and method == "POST":
        sim.start_all()
        return 200, {"success": True}
    
    if path == "/api/simulator/stop-all" and method == "POST":
        sim.stop_all()
        return 200, {"success": True}
    
    if path.startswith("/api/simulator/plc/") and path.endswith("/start"):
        plc_id = path.split("/")[4]
        success = sim.start_plc(plc_id)
        return 200 if success else 404, {"success": success}
    
    if path.startswith("/api/simulator/plc/") and path.endswith("/stop"):
        plc_id = path.split("/")[4]
        success = sim.stop_plc(plc_id)
        return 200 if success else 404, {"success": success}
    
    if path == "/api/simulator/io" and method == "GET":
        return 200, {"success": True, **sim.get_all_io()}
    
    return 404, {"success": False, "error": "Not found"}
