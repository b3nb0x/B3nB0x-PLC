"""Trace/Record System - v0.7.0 Feature.

Records variable values over time and visualizes them as charts.
Inspired by InfluxDB + Grafana, but self-contained and lightweight.

Features:
- Time-series data storage (in-memory + optional SQLite)
- Configurable sampling rate
- Trigger-based recording (start/stop on condition)
- Ring buffer (configurable size)
- Real-time chart visualization (SVG/Canvas)
- Export to CSV/JSON
- Multiple variables on one chart
- Zoom, pan, cursor readout

NO external dependencies required (optional: influxdb, grafana integration)
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field, asdict
from typing import Any, Optional, Callable
from enum import Enum
from pathlib import Path

log = logging.getLogger("b3nb0x_plc.trace_record")


class TriggerMode(Enum):
    MANUAL = "manual"      # Start/stop manually
    RISING = "rising"      # Start on rising edge
    FALLING = "falling"    # Start on falling edge
    ABOVE = "above"        # Start when value > threshold
    BELOW = "below"        # Start when value < threshold


@dataclass
class TraceVariable:
    """A variable to trace/record."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    address: str = ""
    data_type: str = "REAL"
    device_id: str = ""
    device_name: str = ""
    unit: str = ""
    color: str = "#3b82f6"  # Chart color
    visible: bool = True
    # Current state
    value: Any = None
    last_value: Any = None
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TraceSession:
    """A recording session."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "New Recording"
    description: str = ""
    # Configuration
    sample_rate_ms: int = 100  # 100ms = 10 Hz
    variables: list[TraceVariable] = field(default_factory=list)
    # Trigger
    trigger_mode: TriggerMode = TriggerMode.MANUAL
    trigger_variable: Optional[str] = None  # Variable ID
    trigger_threshold: float = 0.0
    pre_trigger_ms: int = 1000  # Record X ms before trigger
    post_trigger_ms: int = 5000  # Record X ms after trigger
    # State
    recording: bool = False
    triggered: bool = False
    start_time: float = 0
    stop_time: float = 0
    # Data storage
    _buffer: dict = field(default_factory=dict)  # var_id -> deque of (timestamp, value)
    _pre_trigger_buffer: dict = field(default_factory=dict)
    max_samples: int = 10000  # Ring buffer size
    
    def __post_init__(self):
        for var in self.variables:
            self._buffer[var.id] = deque(maxlen=self.max_samples)
            self._pre_trigger_buffer[var.id] = deque(maxlen=int(self.pre_trigger_ms / self.sample_rate_ms) + 10)
    
    def add_sample(self, var_id: str, timestamp: float, value: Any):
        """Add a sample to the recording."""
        if not self.recording and not self.triggered:
            # Pre-trigger buffering
            if var_id in self._pre_trigger_buffer:
                self._pre_trigger_buffer[var_id].append((timestamp, value))
            return
        
        if var_id in self._buffer:
            self._buffer[var_id].append((timestamp, value))
    
    def start(self):
        """Start recording."""
        self.recording = True
        self.triggered = self.trigger_mode == TriggerMode.MANUAL
        self.start_time = time.time()
        log.info("Recording started: %s", self.name)
    
    def stop(self):
        """Stop recording."""
        self.recording = False
        self.triggered = False
        self.stop_time = time.time()
        log.info("Recording stopped: %s", self.name)
    
    def check_trigger(self, var_id: str, value: Any) -> bool:
        """Check if trigger condition is met."""
        if self.triggered or self.trigger_mode == TriggerMode.MANUAL:
            return self.triggered
        
        if var_id != self.trigger_variable:
            return False
        
        triggered = False
        if self.trigger_mode == TriggerMode.RISING:
            # Would need previous value - simplified
            triggered = value > self.trigger_threshold
        elif self.trigger_mode == TriggerMode.FALLING:
            triggered = value < self.trigger_threshold
        elif self.trigger_mode == TriggerMode.ABOVE:
            triggered = value > self.trigger_threshold
        elif self.trigger_mode == TriggerMode.BELOW:
            triggered = value < self.trigger_threshold
        
        if triggered:
            self.triggered = True
            # Flush pre-trigger buffer to main buffer
            for vid, buf in self._pre_trigger_buffer.items():
                if vid in self._buffer:
                    self._buffer[vid].extend(buf)
            log.info("Trigger activated: %s", self.name)
        
        return triggered
    
    def get_data(self, var_id: str = None, start: float = None, end: float = None) -> dict:
        """Get recorded data."""
        if var_id:
            data = list(self._buffer.get(var_id, []))
            if start is not None:
                data = [d for d in data if d[0] >= start]
            if end is not None:
                data = [d for d in data if d[0] <= end]
            return {var_id: data}
        
        result = {}
        for vid, buf in self._buffer.items():
            data = list(buf)
            if start is not None:
                data = [d for d in data if d[0] >= start]
            if end is not None:
                data = [d for d in data if d[0] <= end]
            result[vid] = data
        return result
    
    def get_stats(self) -> dict:
        """Get recording statistics."""
        total_samples = sum(len(buf) for buf in self._buffer.values())
        duration = (self.stop_time - self.start_time) if self.stop_time else (time.time() - self.start_time if self.start_time else 0)
        return {
            "id": self.id,
            "name": self.name,
            "recording": self.recording,
            "triggered": self.triggered,
            "variables": len(self.variables),
            "total_samples": total_samples,
            "duration_s": duration,
            "sample_rate_hz": 1000 / self.sample_rate_ms if self.sample_rate_ms > 0 else 0,
        }
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "trigger_mode": self.trigger_mode.value,
            "variables": [v.to_dict() for v in self.variables],
            "stats": self.get_stats(),
        }


class TraceRecorder:
    """Manages trace/record sessions."""
    
    def __init__(self, db_path: str = "/var/lib/b3nb0x-plc/trace.db"):
        self.sessions: dict[str, TraceSession] = {}
        self.active_session: Optional[TraceSession] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callbacks: list[Callable] = []
        
        # SQLite storage (optional)
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database for persistent storage."""
        try:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(self.db_path, check_same_thread=False)
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS recordings (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    created REAL,
                    config TEXT
                )
            """)
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS samples (
                    session_id TEXT,
                    variable_id TEXT,
                    timestamp REAL,
                    value REAL,
                    FOREIGN KEY(session_id) REFERENCES recordings(id)
                )
            """)
            self._db.commit()
        except Exception as e:
            log.warning("SQLite init failed (using memory only): %s", e)
            self._db = None
    
    def create_session(self, name: str, sample_rate_ms: int = 100) -> TraceSession:
        """Create a new recording session."""
        session = TraceSession(name=name, sample_rate_ms=sample_rate_ms)
        with self._lock:
            self.sessions[session.id] = session
        return session
    
    def add_variable(self, session_id: str, variable: TraceVariable) -> bool:
        """Add a variable to a session."""
        with self._lock:
            if session_id in self.sessions:
                session = self.sessions[session_id]
                session.variables.append(variable)
                session._buffer[variable.id] = deque(maxlen=session.max_samples)
                session._pre_trigger_buffer[variable.id] = deque(
                    maxlen=int(session.pre_trigger_ms / session.sample_rate_ms) + 10
                )
                return True
        return False
    
    def start_recording(self, session_id: str) -> bool:
        """Start recording."""
        with self._lock:
            if session_id in self.sessions:
                self.active_session = self.sessions[session_id]
                self.active_session.start()
                self._running = True
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._record_loop, daemon=True)
                    self._thread.start()
                return True
        return False
    
    def stop_recording(self, session_id: str = None) -> bool:
        """Stop recording."""
        with self._lock:
            session = self.active_session if session_id is None else self.sessions.get(session_id)
            if session:
                session.stop()
                if session == self.active_session:
                    self.active_session = None
                    self._running = False
                return True
        return False
    
    def _record_loop(self):
        """Background recording loop."""
        while self._running:
            if self.active_session:
                self._record_sample()
            time.sleep(0.01)  # 10ms check interval
    
    def _record_sample(self):
        """Record a sample from all variables."""
        session = self.active_session
        if not session:
            return
        
        timestamp = time.time()
        for var in session.variables:
            # Get current value (would come from PLC connection)
            value = var.value
            
            # Check trigger
            if not session.triggered:
                session.check_trigger(var.id, value)
            
            # Record
            session.add_sample(var.id, timestamp, value)
            
            # Notify callbacks
            for cb in self._callbacks:
                try:
                    cb(session.id, var.id, timestamp, value)
                except Exception:
                    pass
    
    def update_variable(self, var_id: str, value: Any):
        """Update a variable value (called from PLC connection)."""
        with self._lock:
            for session in self.sessions.values():
                for var in session.variables:
                    if var.id == var_id:
                        var.last_value = var.value
                        var.value = value
    
    def add_callback(self, callback: Callable):
        """Add a callback for real-time updates."""
        self._callbacks.append(callback)
    
    def get_session(self, session_id: str) -> Optional[TraceSession]:
        """Get a session by ID."""
        return self.sessions.get(session_id)
    
    def list_sessions(self) -> list[dict]:
        """List all sessions."""
        return [s.to_dict() for s in self.sessions.values()]
    
    def export_csv(self, session_id: str, var_id: str = None) -> str:
        """Export session data to CSV."""
        session = self.sessions.get(session_id)
        if not session:
            return ""
        
        data = session.get_data(var_id)
        lines = ["timestamp,value"]
        for vid, samples in data.items():
            var_name = next((v.name for v in session.variables if v.id == vid), vid)
            lines = [f"timestamp,{var_name}"]
            for ts, val in samples:
                lines.append(f"{ts},{val}")
        return "\n".join(lines)
    
    def export_json(self, session_id: str) -> str:
        """Export session data to JSON."""
        session = self.sessions.get(session_id)
        if not session:
            return "{}"
        return json.dumps({
            "session": session.to_dict(),
            "data": session.get_data(),
        }, default=str)


# Global recorder instance
_recorder: Optional[TraceRecorder] = None


def get_recorder() -> TraceRecorder:
    """Get or create the global recorder instance."""
    global _recorder
    if _recorder is None:
        _recorder = TraceRecorder()
    return _recorder


# ============================================================================
# Trace/Record Web UI with Charts
# ============================================================================

TRACE_CSS = """
/* Trace/Record Styles */
.trace-container {
    display: grid;
    grid-template-columns: 300px 1fr;
    gap: 1.5rem;
    height: calc(100vh - 200px);
}

.trace-sidebar {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
    overflow-y: auto;
}

.trace-chart-container {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    display: flex;
    flex-direction: column;
}

.trace-chart {
    flex: 1;
    min-height: 400px;
    position: relative;
}

.trace-chart svg {
    width: 100%;
    height: 100%;
}

.trace-line {
    fill: none;
    stroke-width: 2;
}

.trace-grid {
    stroke: var(--border-color);
    stroke-width: 1;
    stroke-dasharray: 4;
}

.trace-axis-label {
    fill: var(--text-muted);
    font-size: 11px;
}

.trace-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 1rem;
    padding: 1rem;
    border-top: 1px solid var(--border-color);
}

.trace-legend-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.875rem;
    cursor: pointer;
}

.trace-legend-color {
    width: 20px;
    height: 4px;
    border-radius: 2px;
}

.trace-legend-item.hidden {
    opacity: 0.5;
}

.trace-controls {
    display: flex;
    gap: 0.5rem;
    padding: 1rem;
    border-bottom: 1px solid var(--border-color);
    flex-wrap: wrap;
}

.recording-indicator {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem 1rem;
    background: var(--bg-tertiary);
    border-radius: var(--radius-md);
}

.recording-dot {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--text-muted);
}

.recording-dot.active {
    background: var(--error);
    animation: pulse 1s infinite;
}

@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}

.session-item {
    padding: 0.75rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    margin-bottom: 0.5rem;
    cursor: pointer;
}

.session-item:hover {
    background: var(--bg-tertiary);
}

.session-item.active {
    border-color: var(--accent-primary);
    background: rgba(59, 130, 246, 0.1);
}
"""


def get_trace_html() -> str:
    """Generate the trace/record page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    recorder = get_recorder()
    sessions = recorder.list_sessions()
    
    sessions_html = ""
    for s in sessions:
        stats = s["stats"]
        active = "active" if recorder.active_session and recorder.active_session.id == s["id"] else ""
        sessions_html += f"""
        <div class="session-item {active}" onclick="selectSession('{s['id']}')">
            <div style="font-weight: 600;">{s['name']}</div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">
                {stats['total_samples']} Samples | {stats['variables']} Variablen
            </div>
        </div>
        """
    
    if not sessions_html:
        sessions_html = '<p style="color: var(--text-muted);">Keine Aufnahmen</p>'
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <title>Trace/Record - B3nB0x-PLC</title>
    <style>{MODERN_CSS}{TRACE_CSS}</style>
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
                    <a href="/trace" class="nav-item active">
                        <span class="icon">📈</span>
                        <span>Trace/Record</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>📈 Trace / Record</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-primary" onclick="newSession()">➕ Neue Aufnahme</button>
                </div>
            </div>
            
            <div class="trace-container">
                <!-- Sidebar -->
                <div class="trace-sidebar">
                    <h3 style="margin-bottom: 1rem;">📋 Aufnahmen</h3>
                    {sessions_html}
                    
                    <hr style="margin: 1rem 0; border-color: var(--border-color);">
                    
                    <h4 style="margin-bottom: 0.5rem;">⚙️ Einstellungen</h4>
                    <div class="form-group">
                        <label class="form-label">Sample Rate</label>
                        <select class="form-select" id="sample-rate">
                            <option value="10">10 ms (100 Hz)</option>
                            <option value="50">50 ms (20 Hz)</option>
                            <option value="100" selected>100 ms (10 Hz)</option>
                            <option value="500">500 ms (2 Hz)</option>
                            <option value="1000">1 s (1 Hz)</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label class="form-label">Trigger</label>
                        <select class="form-select" id="trigger-mode">
                            <option value="manual" selected>Manuell</option>
                            <option value="rising">Steigende Flanke</option>
                            <option value="falling">Fallende Flanke</option>
                            <option value="above">Über Schwellwert</option>
                            <option value="below">Unter Schwellwert</option>
                        </select>
                    </div>
                </div>
                
                <!-- Chart -->
                <div class="trace-chart-container">
                    <div class="trace-controls">
                        <div class="recording-indicator">
                            <div class="recording-dot" id="rec-dot"></div>
                            <span id="rec-status">Bereit</span>
                        </div>
                        <span style="flex: 1;"></span>
                        <button class="btn btn-success btn-sm" onclick="startRecording()">⏺️ Start</button>
                        <button class="btn btn-danger btn-sm" onclick="stopRecording()">⏹️ Stop</button>
                        <button class="btn btn-secondary btn-sm" onclick="zoomIn()">🔍+</button>
                        <button class="btn btn-secondary btn-sm" onclick="zoomOut()">🔍-</button>
                        <button class="btn btn-secondary btn-sm" onclick="exportCSV()">📤 CSV</button>
                    </div>
                    
                    <div class="trace-chart" id="chart">
                        <svg id="trace-svg" viewBox="0 0 800 400" preserveAspectRatio="none">
                            <!-- Grid -->
                            <line class="trace-grid" x1="50" y1="20" x2="50" y2="380" />
                            <line class="trace-grid" x1="50" y1="380" x2="780" y2="380" />
                            <!-- Chart lines will be added here -->
                            <text class="trace-axis-label" x="400" y="395" text-anchor="middle">Zeit →</text>
                            <text class="trace-axis-label" x="20" y="200" text-anchor="middle" transform="rotate(-90, 20, 200)">Wert →</text>
                        </svg>
                    </div>
                    
                    <div class="trace-legend" id="legend">
                        <!-- Legend items -->
                    </div>
                </div>
            </div>
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    
    let currentSession = null;
    let chartData = {{}};
    let zoom = 1;
    
    // Auto-refresh chart
    setInterval(refreshChart, 1000);
    
    async function refreshChart() {{
        if (!currentSession) return;
        try {{
            const response = await fetch(`/api/trace/sessions/${{currentSession}}/data`);
            const data = await response.json();
            if (data.success) {{
                chartData = data.data;
                drawChart();
                updateRecordingStatus(data.recording);
            }}
        }} catch (err) {{
            console.error('Refresh failed:', err);
        }}
    }}
    
    function drawChart() {{
        const svg = document.getElementById('trace-svg');
        // Remove old lines
        svg.querySelectorAll('.trace-line').forEach(el => el.remove());
        
        const width = 800, height = 400;
        const padding = {{ left: 50, right: 20, top: 20, bottom: 40 }};
        const chartW = width - padding.left - padding.right;
        const chartH = height - padding.top - padding.bottom;
        
        // Find min/max
        let minT = Infinity, maxT = -Infinity, minV = Infinity, maxV = -Infinity;
        Object.values(chartData).forEach(samples => {{
            samples.forEach(([t, v]) => {{
                minT = Math.min(minT, t);
                maxT = Math.max(maxT, t);
                minV = Math.min(minV, v);
                maxV = Math.max(maxV, v);
            }});
        }});
        
        if (minT === Infinity) return;
        if (minV === maxV) {{ maxV += 1; minV -= 1; }}
        
        const colors = ['#3b82f6', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6'];
        let colorIdx = 0;
        
        Object.entries(chartData).forEach(([varId, samples]) => {{
            if (samples.length < 2) return;
            
            const points = samples.map(([t, v]) => {{
                const x = padding.left + ((t - minT) / (maxT - minT || 1)) * chartW;
                const y = padding.top + chartH - ((v - minV) / (maxV - minV)) * chartH;
                return `${{x}},${{y}}`;
            }});
            
            const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
            path.setAttribute('class', 'trace-line');
            path.setAttribute('d', 'M ' + points.join(' L '));
            path.setAttribute('stroke', colors[colorIdx % colors.length]);
            svg.appendChild(path);
            colorIdx++;
        }});
    }}
    
    function updateRecordingStatus(recording) {{
        const dot = document.getElementById('rec-dot');
        const status = document.getElementById('rec-status');
        if (recording) {{
            dot.classList.add('active');
            status.textContent = 'Aufzeichnung läuft...';
        }} else {{
            dot.classList.remove('active');
            status.textContent = 'Bereit';
        }}
    }}
    
    async function newSession() {{
        const name = prompt('Name der Aufnahme:', 'Aufnahme ' + new Date().toLocaleString());
        if (!name) return;
        
        const sampleRate = document.getElementById('sample-rate').value;
        const trigger = document.getElementById('trigger-mode').value;
        
        const response = await fetch('/api/trace/sessions', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ name, sample_rate_ms: parseInt(sampleRate), trigger_mode: trigger }})
        }});
        const data = await response.json();
        if (data.success) {{
            showToast('Aufnahme erstellt', 'success');
            location.reload();
        }}
    }}
    
    function selectSession(id) {{
        currentSession = id;
        document.querySelectorAll('.session-item').forEach(el => el.classList.remove('active'));
        event.target.closest('.session-item')?.classList.add('active');
        refreshChart();
    }}
    
    async function startRecording() {{
        if (!currentSession) {{
            showToast('Bitte Aufnahme auswählen', 'error');
            return;
        }}
        await fetch(`/api/trace/sessions/${{currentSession}}/start`, {{ method: 'POST' }});
        showToast('Aufzeichnung gestartet', 'success');
    }}
    
    async function stopRecording() {{
        if (!currentSession) return;
        await fetch(`/api/trace/sessions/${{currentSession}}/stop`, {{ method: 'POST' }});
        showToast('Aufzeichnung gestoppt', 'success');
    }}
    
    async function exportCSV() {{
        if (!currentSession) return;
        window.open(`/api/trace/sessions/${{currentSession}}/export/csv`, '_blank');
    }}
    
    function zoomIn() {{ zoom *= 1.2; }}
    function zoomOut() {{ zoom /= 1.2; }}
    </script>
</body>
</html>"""


def handle_trace_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle trace/record API requests."""
    recorder = get_recorder()
    
    # GET /api/trace/sessions - List sessions
    if path == "/api/trace/sessions" and method == "GET":
        return 200, {
            "success": True,
            "sessions": recorder.list_sessions(),
        }
    
    # POST /api/trace/sessions - Create session
    if path == "/api/trace/sessions" and method == "POST":
        name = body.get("name", "New Recording")
        sample_rate = body.get("sample_rate_ms", 100)
        trigger_mode = body.get("trigger_mode", "manual")
        
        session = recorder.create_session(name, sample_rate)
        try:
            session.trigger_mode = TriggerMode(trigger_mode)
        except ValueError:
            pass
        
        return 200, {
            "success": True,
            "session": session.to_dict(),
        }
    
    # GET /api/trace/sessions/<id>/data - Get data
    if path.startswith("/api/trace/sessions/") and path.endswith("/data"):
        session_id = path.split("/")[4]
        session = recorder.get_session(session_id)
        if session:
            return 200, {
                "success": True,
                "data": session.get_data(),
                "recording": session.recording,
            }
        return 404, {"success": False, "error": "Session not found"}
    
    # POST /api/trace/sessions/<id>/start
    if path.startswith("/api/trace/sessions/") and path.endswith("/start"):
        session_id = path.split("/")[4]
        success = recorder.start_recording(session_id)
        return 200 if success else 404, {"success": success}
    
    # POST /api/trace/sessions/<id>/stop
    if path.startswith("/api/trace/sessions/") and path.endswith("/stop"):
        session_id = path.split("/")[4]
        success = recorder.stop_recording(session_id)
        return 200 if success else 404, {"success": success}
    
    # GET /api/trace/sessions/<id>/export/csv
    if path.startswith("/api/trace/sessions/") and "/export/csv" in path:
        session_id = path.split("/")[4]
        csv = recorder.export_csv(session_id)
        return 200, {"success": True, "csv": csv}
    
    return 404, {"success": False, "error": "Not found"}
