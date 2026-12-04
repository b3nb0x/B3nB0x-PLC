"""Online Diagnostics - Step 4: Live monitoring and control.

Provides TIA Portal-style online diagnostics:
- Watch Table: Monitor variable values in real-time
- Force/Modify: Override variable values
- Device Status: Online/offline, errors, diagnostics
- Program Status: Compare online/offline blocks
- Variable Monitor: Watch multiple variables

NO CODE FROM SIEMENS TIA PORTAL!
Uses only open protocols: S7comm (snap7), Modbus (pymodbus), OPC-UA (asyncua).
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Optional, Callable
from enum import Enum

log = logging.getLogger("b3nb0x_plc.online_diag")


class ConnectionState(Enum):
    OFFLINE = "offline"
    CONNECTING = "connecting"
    ONLINE = "online"
    ERROR = "error"


class VariableState(Enum):
    NORMAL = "normal"
    FORCED = "forced"  # Value is being forced
    MODIFIED = "modified"  # Value was modified


@dataclass
class WatchVariable:
    """A variable in the watch table."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    address: str = ""  # e.g., "DB1.DBD0", "%IW0", "40001"
    data_type: str = "BOOL"  # BOOL, INT, DINT, REAL, etc.
    device_id: str = ""
    device_name: str = ""
    # Current values
    value: Any = None
    last_value: Any = None
    timestamp: float = 0
    # State
    state: VariableState = VariableState.NORMAL
    forced_value: Any = None  # Value to force
    # History for trends
    history: list = field(default_factory=list)  # [(timestamp, value), ...]
    max_history: int = 100
    
    def update(self, value: Any):
        """Update the variable value."""
        self.last_value = self.value
        self.value = value
        self.timestamp = time.time()
        
        # Add to history
        self.history.append((self.timestamp, value))
        if len(self.history) > self.max_history:
            self.history.pop(0)
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "state": self.state.value,
        }


@dataclass
class DeviceStatus:
    """Status of a connected device."""
    device_id: str
    device_name: str
    host: str
    port: int
    protocol: str
    # Connection
    state: ConnectionState = ConnectionState.OFFLINE
    connected_at: float = 0
    last_seen: float = 0
    response_time_ms: float = 0
    # Errors
    error_count: int = 0
    last_error: str = ""
    # Statistics
    polls_total: int = 0
    polls_success: int = 0
    polls_failed: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    # Variables
    variables: list[str] = field(default_factory=list)  # Variable IDs
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "state": self.state.value,
        }


class WatchTable:
    """Watch table for monitoring variables."""
    
    def __init__(self):
        self.variables: dict[str, WatchVariable] = {}
        self._lock = threading.Lock()
        self._callbacks: list[Callable] = []
    
    def add_variable(self, var: WatchVariable) -> WatchVariable:
        """Add a variable to watch."""
        with self._lock:
            self.variables[var.id] = var
        self._notify({"action": "added", "variable": var.to_dict()})
        return var
    
    def remove_variable(self, var_id: str) -> bool:
        """Remove a variable from watch."""
        with self._lock:
            if var_id in self.variables:
                var = self.variables.pop(var_id)
                self._notify({"action": "removed", "variable_id": var_id})
                return True
        return False
    
    def update_variable(self, var_id: str, value: Any):
        """Update a variable value."""
        with self._lock:
            if var_id in self.variables:
                self.variables[var_id].update(value)
                self._notify({
                    "action": "updated",
                    "variable": self.variables[var_id].to_dict(),
                })
    
    def force_variable(self, var_id: str, value: Any) -> bool:
        """Force a variable to a specific value."""
        with self._lock:
            if var_id in self.variables:
                var = self.variables[var_id]
                var.forced_value = value
                var.state = VariableState.FORCED
                var.value = value
                self._notify({"action": "forced", "variable": var.to_dict()})
                return True
        return False
    
    def unforce_variable(self, var_id: str) -> bool:
        """Remove force from a variable."""
        with self._lock:
            if var_id in self.variables:
                var = self.variables[var_id]
                var.forced_value = None
                var.state = VariableState.NORMAL
                self._notify({"action": "unforced", "variable": var.to_dict()})
                return True
        return False
    
    def modify_variable(self, var_id: str, value: Any) -> bool:
        """Modify a variable value (write to PLC)."""
        with self._lock:
            if var_id in self.variables:
                var = self.variables[var_id]
                var.value = value
                var.state = VariableState.MODIFIED
                self._notify({"action": "modified", "variable": var.to_dict()})
                return True
        return False
    
    def get_all(self) -> list[dict]:
        """Get all watched variables."""
        with self._lock:
            return [v.to_dict() for v in self.variables.values()]
    
    def add_callback(self, callback: Callable):
        """Add a callback for updates."""
        self._callbacks.append(callback)
    
    def _notify(self, event: dict):
        """Notify all callbacks."""
        for cb in self._callbacks:
            try:
                cb(event)
            except Exception as e:
                log.error("Callback error: %s", e)


class OnlineDiagnostics:
    """Main online diagnostics manager.
    
    Manages:
    - Watch table
    - Device connections
    - Force/modify operations
    - Real-time monitoring
    """
    
    def __init__(self):
        self.watch_table = WatchTable()
        self.devices: dict[str, DeviceStatus] = {}
        self._lock = threading.Lock()
        self._running = False
        self._poll_thread: Optional[threading.Thread] = None
        
        # Device drivers (would connect to actual PLCs)
        self._drivers: dict[str, Any] = {}
    
    def add_device(self, status: DeviceStatus) -> DeviceStatus:
        """Add a device to monitor."""
        with self._lock:
            self.devices[status.device_id] = status
        return status
    
    def connect_device(self, device_id: str) -> bool:
        """Connect to a device."""
        with self._lock:
            if device_id not in self.devices:
                return False
            dev = self.devices[device_id]
            dev.state = ConnectionState.CONNECTING
        
        # Actual connection would happen here
        # For now, simulate
        time.sleep(0.1)
        
        with self._lock:
            dev = self.devices[device_id]
            dev.state = ConnectionState.ONLINE
            dev.connected_at = time.time()
            dev.last_seen = time.time()
        
        log.info("Device %s connected", dev.device_name)
        return True
    
    def disconnect_device(self, device_id: str) -> bool:
        """Disconnect from a device."""
        with self._lock:
            if device_id not in self.devices:
                return False
            dev = self.devices[device_id]
            dev.state = ConnectionState.OFFLINE
        
        log.info("Device %s disconnected", dev.device_name)
        return True
    
    def get_device_status(self, device_id: str) -> Optional[dict]:
        """Get device status."""
        with self._lock:
            if device_id in self.devices:
                return self.devices[device_id].to_dict()
        return None
    
    def get_all_devices(self) -> list[dict]:
        """Get all device statuses."""
        with self._lock:
            return [d.to_dict() for d in self.devices.values()]
    
    def start_monitoring(self, poll_interval: float = 0.5):
        """Start background monitoring."""
        if self._running:
            return
        
        self._running = True
        self._poll_thread = threading.Thread(
            target=self._monitor_loop,
            args=(poll_interval,),
            daemon=True,
            name="online-diag"
        )
        self._poll_thread.start()
        log.info("Monitoring started (interval: %ss)", poll_interval)
    
    def stop_monitoring(self):
        """Stop background monitoring."""
        self._running = False
        if self._poll_thread:
            self._poll_thread.join(timeout=2)
        log.info("Monitoring stopped")
    
    def _monitor_loop(self, interval: float):
        """Background monitoring loop."""
        while self._running:
            self._poll_all()
            time.sleep(interval)
    
    def _poll_all(self):
        """Poll all devices and update variables."""
        for device_id, device in self.devices.items():
            if device.state != ConnectionState.ONLINE:
                continue
            
            start = time.time()
            try:
                # Simulate polling
                # In real implementation, this would read from the PLC
                self._poll_device(device)
                
                device.last_seen = time.time()
                device.response_time_ms = (time.time() - start) * 1000
                device.polls_total += 1
                device.polls_success += 1
                
            except Exception as e:
                device.error_count += 1
                device.last_error = str(e)
                device.polls_failed += 1
                device.state = ConnectionState.ERROR
                log.error("Poll error for %s: %s", device.device_name, e)
    
    def _poll_device(self, device: DeviceStatus):
        """Poll a single device."""
        # Simulate reading values
        import random
        for var_id in device.variables:
            var = self.watch_table.variables.get(var_id)
            if var:
                # Simulate value change
                if var.data_type == "BOOL":
                    value = random.choice([True, False])
                elif var.data_type in ("INT", "DINT"):
                    value = random.randint(0, 100)
                elif var.data_type == "REAL":
                    value = round(random.uniform(0, 100), 2)
                else:
                    value = random.randint(0, 1000)
                
                # Don't override forced values
                if var.state != VariableState.FORCED:
                    self.watch_table.update_variable(var_id, value)
    
    def write_variable(self, var_id: str, value: Any) -> bool:
        """Write a value to a variable (Modify)."""
        # In real implementation, this would write to the PLC
        return self.watch_table.modify_variable(var_id, value)
    
    def force_variable(self, var_id: str, value: Any) -> bool:
        """Force a variable (override in PLC)."""
        # In real implementation, this would set a force in the PLC
        return self.watch_table.force_variable(var_id, value)
    
    def get_summary(self) -> dict:
        """Get diagnostics summary."""
        devices = list(self.devices.values())
        return {
            "devices": {
                "total": len(devices),
                "online": sum(1 for d in devices if d.state == ConnectionState.ONLINE),
                "offline": sum(1 for d in devices if d.state == ConnectionState.OFFLINE),
                "error": sum(1 for d in devices if d.state == ConnectionState.ERROR),
            },
            "variables": {
                "total": len(self.watch_table.variables),
                "forced": sum(1 for v in self.watch_table.variables.values() if v.state == VariableState.FORCED),
                "modified": sum(1 for v in self.watch_table.variables.values() if v.state == VariableState.MODIFIED),
            },
            "monitoring": self._running,
        }


# ============================================================================
# Online Diagnostics Web UI
# ============================================================================

ONLINE_DIAG_CSS = """
/* Online Diagnostics Styles */
.diag-container {
    display: grid;
    grid-template-columns: 1fr 350px;
    gap: 1.5rem;
    height: calc(100vh - 200px);
}

.watch-table {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    overflow: hidden;
    display: flex;
    flex-direction: column;
}

.watch-table-header {
    padding: 1rem 1.5rem;
    border-bottom: 1px solid var(--border-color);
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.watch-table-title {
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.watch-table-content {
    flex: 1;
    overflow: auto;
}

.watch-table table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.875rem;
}

.watch-table th {
    position: sticky;
    top: 0;
    background: var(--bg-tertiary);
    padding: 0.75rem 1rem;
    text-align: left;
    font-weight: 600;
    color: var(--text-secondary);
    border-bottom: 2px solid var(--border-color);
    z-index: 10;
}

.watch-table td {
    padding: 0.625rem 1rem;
    border-bottom: 1px solid var(--border-color);
}

.watch-table tr:hover {
    background: var(--bg-tertiary);
}

.watch-table tr.forced {
    background: rgba(245, 158, 11, 0.1);
}

.watch-table tr.modified {
    background: rgba(59, 130, 246, 0.1);
}

.watch-table tr.changed {
    animation: valueChange 0.5s ease;
}

@keyframes valueChange {
    0% { background: rgba(34, 197, 94, 0.3); }
    100% { background: transparent; }
}

.value-bool-true {
    color: var(--success);
    font-weight: 600;
}

.value-bool-false {
    color: var(--text-muted);
}

.value-number {
    font-family: monospace;
}

.badge-forced {
    background: var(--warning);
    color: white;
    padding: 0.125rem 0.5rem;
    border-radius: 9999px;
    font-size: 0.625rem;
    font-weight: 600;
}

.badge-modified {
    background: var(--accent-primary);
    color: white;
    padding: 0.125rem 0.5rem;
    border-radius: 9999px;
    font-size: 0.625rem;
    font-weight: 600;
}

/* Device Panel */
.device-panel {
    display: flex;
    flex-direction: column;
    gap: 1rem;
}

.device-card {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
}

.device-card-header {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 0.75rem;
}

.device-status-led {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--text-muted);
}

.device-status-led.online {
    background: var(--success);
    box-shadow: 0 0 8px var(--success);
}

.device-status-led.offline {
    background: var(--text-muted);
}

.device-status-led.error {
    background: var(--error);
    box-shadow: 0 0 8px var(--error);
}

.device-name {
    font-weight: 600;
    flex: 1;
}

.device-info {
    font-size: 0.75rem;
    color: var(--text-muted);
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.5rem;
}

.device-info-item {
    display: flex;
    flex-direction: column;
}

.device-info-label {
    font-size: 0.625rem;
    text-transform: uppercase;
    color: var(--text-muted);
}

.device-info-value {
    font-family: monospace;
    font-size: 0.75rem;
}

/* Trend Chart */
.trend-chart {
    height: 60px;
    background: var(--bg-tertiary);
    border-radius: var(--radius-sm);
    margin-top: 0.5rem;
    position: relative;
    overflow: hidden;
}

.trend-line {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 100%;
}

/* Control Buttons */
.diag-controls {
    display: flex;
    gap: 0.5rem;
    padding: 1rem 1.5rem;
    border-top: 1px solid var(--border-color);
    background: var(--bg-tertiary);
}

/* Add Variable Modal */
.var-form {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1rem;
}
"""


def get_online_diag_html(diag: OnlineDiagnostics) -> str:
    """Generate the online diagnostics page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    # Device cards - PLC types + Siemens devices (even without open ports)
    devices_html = ""
    all_devices = diag.get_all_devices()
    
    # Filter: supported PLC protocols OR siemens devices (by MAC)
    plc_devices = [
        d for d in all_devices 
        if d.get("protocol") in SUPPORTED_PLC_TYPES or d.get("protocol") == "s7?"
    ]
    
    # Icon mapping for PLC types
    plc_icons = {
        "logo": "🟡",
        "s7": "🔷",
        "s7?": "🟡",  # Siemens detected but not configured
        "modbus": "🔌",
        "opcua": "🔗",
    }
    
    for dev in plc_devices:
        state_class = dev["state"]
        protocol = dev.get("protocol", "unknown")
        icon = plc_icons.get(protocol, "📦")
        needs_config = dev.get("needs_config", False) or protocol == "s7?"
        
        # State badge
        if state_class == "online" and not needs_config:
            state_badge = '<span class="badge-modified" style="background: var(--success);">🟢 ONLINE</span>'
            border_color = "var(--success)"
        elif needs_config:
            state_badge = '<span class="badge-modified" style="background: var(--warning);">⚠️ KONFIGURATION ERFORDERLICH</span>'
            border_color = "var(--warning)"
        elif state_class == "offline":
            state_badge = '<span class="badge-modified" style="background: var(--text-muted);">⚪ OFFLINE</span>'
            border_color = "var(--text-muted)"
        else:
            state_badge = f'<span class="badge-modified">{state_class.upper()}</span>'
            border_color = "var(--text-muted)"
        
        # Config hint
        config_hint_html = ""
        if needs_config:
            config_hint_html = f"""
            <div style="margin-top: 0.75rem; padding: 0.75rem; background: var(--bg-tertiary); border-radius: var(--radius-md); font-size: 0.875rem;">
                <strong>⚠️ Konfiguration erforderlich (LOGO! 8 / 0BA8):</strong><br>
                <span style="color: var(--text-muted);">
                    In LOGO! Soft Comfort:<br>
                    1. <code>Extras → Ethernet-Verbindungen → S7-Verbindung (Server)</code><br>
                    2. <code>Tools → Parameter VM Mapping</code> - Variablen zuweisen<br>
                    3. Programm übertragen & RUN schalten<br><br>
                    <strong>VM-Speicher:</strong> 850 Bytes (V0.0 - V849.7)<br>
                    <strong>Ports:</strong> 102 (S7), 510 (Modbus), 80 (Webserver)
                </span>
            </div>
            """
        
        # LOGO! 8 specific info (VM map)
        logo_info_html = ""
        if protocol in ("logo", "s7?") and "LOGO" in dev.get('device_name', ''):
            logo_info_html = f"""
            <div style="margin-top: 0.75rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: var(--radius-md); font-size: 0.75rem;">
                <strong>🟡 LOGO! 8 VM-Mapping:</strong><br>
                <span style="color: var(--text-muted);">
                    📥 Eingänge I1-I24: V0-V23<br>
                    📤 Ausgänge Q1-Q20: V512-V531<br>
                    🧠 Merker M1-M64: V800-V863<br>
                    📊 Analog AI1-AI8: VW0-VW14<br>
                    📈 Analog AQ1-AQ4: VW32-VW38
                </span>
            </div>
            """
        
        devices_html += f"""
        <div class="device-card" style="border-left: 4px solid {border_color};">
            <div class="device-card-header">
                <div class="device-status-led {state_class if not needs_config else 'error'}"></div>
                <div style="font-size: 1.5rem;">{icon}</div>
                <div class="device-name">{dev['device_name']}</div>
                {state_badge}
            </div>
            <div class="device-info">
                <div class="device-info-item">
                    <span class="device-info-label">IP-Adresse</span>
                    <span class="device-info-value" style="font-family: monospace;">{dev['host']}</span>
                </div>
                <div class="device-info-item">
                    <span class="device-info-label">Port</span>
                    <span class="device-info-value">{dev['port']}</span>
                </div>
                <div class="device-info-item">
                    <span class="device-info-label">Protokoll</span>
                    <span class="device-info-value">{'S7 (nicht konfiguriert)' if needs_config else protocol.upper()}</span>
                </div>
                <div class="device-info-item">
                    <span class="device-info-label">Letzter Scan</span>
                    <span class="device-info-value">{time.strftime('%H:%M:%S', time.localtime(dev.get('last_seen', 0)))}</span>
                </div>
            </div>
            {config_hint_html}
            {logo_info_html}
            <div style="margin-top: 0.75rem; display: flex; gap: 0.5rem;">
                <button class="btn btn-primary btn-sm" onclick="connectDevice('{dev['device_id']}')" {'disabled' if needs_config else ''}>▶️ Verbinden</button>
                <button class="btn btn-secondary btn-sm" onclick="testDevice('{dev['device_id']}')">🔍 Testen</button>
                <button class="btn btn-secondary btn-sm" onclick="readVariables('{dev['device_id']}')" {'disabled' if needs_config else ''}>📖 Variablen</button>
            </div>
        </div>
        """
    
    if not devices_html:
        devices_html = """
        <div class="empty-project" style="padding: 2rem; text-align: center;">
            <div style="font-size: 3rem; margin-bottom: 1rem;">🔍</div>
            <h3>Keine PLCs gefunden</h3>
            <p style="color: var(--text-muted); margin-bottom: 1rem;">
                Es werden nur diese Gerätetypen angezeigt:<br>
                <strong>🟡 LOGO! | 🔷 S7 (Siemens) | 🔌 Modbus | 🔗 OPC-UA</strong>
            </p>
            <button class="btn btn-primary" onclick="scanNetwork()">🔍 Netzwerk scannen</button>
        </div>
        """
    
    # Supported types info
    supported_html = ""
    for proto, info in SUPPORTED_PLC_TYPES.items():
        supported_html += f'<span style="margin-right: 1rem;">{info["icon"]} {info["name"]} (Port {", ".join(map(str, info["ports"]))})</span>'
    
    # Watch table rows
    variables = diag.watch_table.get_all()
    rows_html = ""
    for var in variables:
        state_class = ""
        badge = ""
        if var["state"] == "forced":
            state_class = "forced"
            badge = '<span class="badge-forced">FORCE</span>'
        elif var["state"] == "modified":
            state_class = "modified"
            badge = '<span class="badge-modified">MOD</span>'
        
        # Format value
        value = var["value"]
        value_class = ""
        if var["data_type"] == "BOOL":
            value_class = "value-bool-true" if value else "value-bool-false"
            value = "TRUE" if value else "FALSE"
        elif isinstance(value, (int, float)):
            value_class = "value-number"
            if isinstance(value, float):
                value = f"{value:.2f}"
        
        rows_html += f"""
        <tr class="{state_class}" data-var-id="{var['id']}">
            <td><input type="checkbox" class="var-select"></td>
            <td><strong>{var['name']}</strong></td>
            <td><code>{var['address']}</code></td>
            <td>{var['data_type']}</td>
            <td>{var['device_name']}</td>
            <td class="{value_class} var-value">{value if value is not None else '-'}</td>
            <td>{badge}</td>
            <td>
                <button class="btn btn-secondary btn-sm" onclick="modifyVar('{var['id']}')">✏️</button>
                <button class="btn btn-secondary btn-sm" onclick="forceVar('{var['id']}')">🔒</button>
                <button class="btn btn-secondary btn-sm" onclick="removeVar('{var['id']}')">🗑️</button>
            </td>
        </tr>
        """
    
    if not rows_html:
        rows_html = '<tr><td colspan="8" style="text-align: center; color: var(--text-muted); padding: 2rem;">Keine Variablen in der Watch Table</td></tr>'
    
    summary = diag.get_summary()
    
    # Get network info
    subnet = get_local_network()
    
    # Count only PLC devices
    all_devices = diag.get_all_devices()
    plc_devices_count = sum(1 for d in all_devices if d.get("protocol") in SUPPORTED_PLC_TYPES)
    online_plc_count = sum(1 for d in all_devices if d.get("protocol") in SUPPORTED_PLC_TYPES and d.get("state") == "online")
    
    # Supported types HTML
    supported_html = ""
    for proto, info in SUPPORTED_PLC_TYPES.items():
        supported_html += f'<span style="margin-right: 1rem;">{info["icon"]} {info["name"]} (Port {", ".join(map(str, info["ports"]))})</span>'
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Online Diagnose - B3nB0x-PLC</title>
    <style>{MODERN_CSS}{ONLINE_DIAG_CSS}</style>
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
                    <div class="nav-section-title">Main</div>
                    <a href="/" class="nav-item">
                        <span class="icon">📊</span>
                        <span>Dashboard</span>
                    </a>
                    <a href="/online" class="nav-item active">
                        <span class="icon">🔍</span>
                        <span>Online Diagnose</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>🔍 Online Diagnose - Netzwerk Scan</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-success" onclick="scanNetwork()">🔍 Netzwerk scannen</button>
                    <button class="btn btn-secondary" onclick="refreshAll()">🔄 Aktualisieren</button>
                    <button class="btn btn-primary" onclick="showAddVarModal()">➕ Variable hinzufügen</button>
                </div>
            </div>
            
            <!-- Network Info & Settings -->
            <div class="card" style="margin-bottom: 1.5rem; background: var(--bg-tertiary);">
                <div style="display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;">
                    <span style="font-size: 1.5rem;">🌐</span>
                    <div>
                        <strong>Netzwerk:</strong> {subnet}
                        <span style="color: var(--text-muted); margin-left: 1rem;">
                            Letzter Scan: <span id="last-scan">nie</span>
                        </span>
                    </div>
                    <span style="flex: 1;"></span>
                    
                    <!-- Scan Interval Setting -->
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <label style="font-size: 0.875rem; color: var(--text-secondary);">Scan-Intervall:</label>
                        <input type="number" id="scan-interval" class="form-input" 
                               value="90" min="90" max="3600" step="30"
                               style="width: 80px; padding: 0.375rem 0.5rem;"
                               onchange="updateScanInterval(this.value)">
                        <span style="font-size: 0.875rem; color: var(--text-muted);">Sek.</span>
                        <button class="btn btn-secondary btn-sm" onclick="saveScanInterval()">💾</button>
                    </div>
                    
                    <span class="badge-modified" id="scan-status">Bereit</span>
                </div>
            </div>
            
            <!-- Supported PLC Types Info -->
            <div class="card" style="margin-bottom: 1.5rem; background: var(--bg-tertiary);">
                <div style="display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;">
                    <span style="font-size: 1.25rem;">🎯</span>
                    <strong>Nur diese PLC-Typen werden angezeigt:</strong>
                    <span style="flex: 1;">{supported_html}</span>
                </div>
            </div>
            
            <!-- Supported PLC Types Info -->
            <div class="card" style="margin-bottom: 1.5rem; background: var(--bg-tertiary);">
                <div style="display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;">
                    <span style="font-size: 1.25rem;">🎯</span>
                    <strong>Nur diese PLC-Typen werden angezeigt:</strong>
                    <span style="flex: 1;">{supported_html}</span>
                    <span style="color: var(--text-muted); font-size: 0.875rem;">
                        Auto-Scan alle {_scan_interval}s
                    </span>
                </div>
            </div>
            
            <!-- Summary Stats -->
            <div class="stats-grid" style="margin-bottom: 1.5rem;">
                <div class="stat-card">
                    <div class="stat-icon">🔷</div>
                    <div class="stat-value">{online_plc_count}/{plc_devices_count}</div>
                    <div class="stat-label">PLCs Online</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">🏷️</div>
                    <div class="stat-value">{summary['variables']['total']}</div>
                    <div class="stat-label">Variablen</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">🔒</div>
                    <div class="stat-value">{summary['variables']['forced']}</div>
                    <div class="stat-label">Forced</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">✏️</div>
                    <div class="stat-value">{summary['variables']['modified']}</div>
                    <div class="stat-label">Modified</div>
                </div>
            </div>
            
            <div class="diag-container">
                <!-- Watch Table -->
                <div class="watch-table">
                    <div class="watch-table-header">
                        <div class="watch-table-title">
                            <span>👁️</span> Watch Table
                        </div>
                        <div>
                            <button class="btn btn-secondary btn-sm" onclick="selectAll()">Alle</button>
                            <button class="btn btn-secondary btn-sm" onclick="forceSelected()">🔒 Force</button>
                            <button class="btn btn-secondary btn-sm" onclick="unforceSelected()">🔓 Unforce</button>
                        </div>
                    </div>
                    <div class="watch-table-content">
                        <table>
                            <thead>
                                <tr>
                                    <th style="width: 40px;"><input type="checkbox" id="select-all"></th>
                                    <th>Name</th>
                                    <th>Adresse</th>
                                    <th>Typ</th>
                                    <th>Gerät</th>
                                    <th>Wert</th>
                                    <th>Status</th>
                                    <th>Aktionen</th>
                                </tr>
                            </thead>
                            <tbody id="watch-tbody">
                                {rows_html}
                            </tbody>
                        </table>
                    </div>
                    <div class="diag-controls">
                        <span style="color: var(--text-muted); font-size: 0.875rem;">
                            {summary['variables']['total']} Variablen | Monitoring: {'🟢 Aktiv' if summary['monitoring'] else '🔴 Inaktiv'}
                        </span>
                    </div>
                </div>
                
                <!-- Device Panel -->
                <div class="device-panel">
                    <h3 style="margin-bottom: 0.5rem;">🔌 Geräte</h3>
                    {devices_html}
                    
                    <div class="device-card">
                        <div class="device-card-header">
                            <div class="device-name">📊 Statistiken</div>
                        </div>
                        <div class="device-info">
                            <div class="device-info-item">
                                <span class="device-info-label">Polls Gesamt</span>
                                <span class="device-info-value">{sum(d['polls_total'] for d in diag.get_all_devices())}</span>
                            </div>
                            <div class="device-info-item">
                                <span class="device-info-label">Erfolgreich</span>
                                <span class="device-info-value">{sum(d['polls_success'] for d in diag.get_all_devices())}</span>
                            </div>
                            <div class="device-info-item">
                                <span class="device-info-label">Fehler</span>
                                <span class="device-info-value">{sum(d['error_count'] for d in diag.get_all_devices())}</span>
                            </div>
                            <div class="device-info-item">
                                <span class="device-info-label">Uptime</span>
                                <span class="device-info-value">--</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </main>
    </div>
    
    <!-- Add Variable Modal -->
    <div class="modal-overlay hidden" id="add-var-modal">
        <div class="modal">
            <div class="modal-header">
                <div class="modal-title">➕ Variable hinzufügen</div>
                <button class="modal-close" onclick="hideAddVarModal()">✕</button>
            </div>
            <div class="modal-body">
                <div class="var-form">
                    <div class="form-group">
                        <label class="form-label">Name</label>
                        <input type="text" class="form-input" id="var-name" placeholder="Temperatur">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Datentyp</label>
                        <select class="form-select" id="var-type">
                            <option value="BOOL">BOOL</option>
                            <option value="INT">INT</option>
                            <option value="DINT">DINT</option>
                            <option value="REAL" selected>REAL</option>
                            <option value="WORD">WORD</option>
                            <option value="DWORD">DWORD</option>
                        </select>
                    </div>
                </div>
                <div class="form-group">
                    <label class="form-label">Adresse</label>
                    <input type="text" class="form-input" id="var-address" placeholder="DB1.DBD0, %IW0, 40001">
                </div>
                <div class="form-group">
                    <label class="form-label">Gerät</label>
                    <select class="form-select" id="var-device">
                        {''.join(f'<option value="{d["device_id"]}">{d["device_name"]}</option>' for d in diag.get_all_devices())}
                    </select>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="hideAddVarModal()">Abbrechen</button>
                <button class="btn btn-primary" onclick="addVariable()">Hinzufügen</button>
            </div>
        </div>
    </div>
    
    <!-- Modify Value Modal -->
    <div class="modal-overlay hidden" id="modify-modal">
        <div class="modal">
            <div class="modal-header">
                <div class="modal-title">✏️ Wert ändern</div>
                <button class="modal-close" onclick="hideModifyModal()">✕</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">Variable</label>
                    <div id="modify-var-name" style="font-weight: 600;"></div>
                </div>
                <div class="form-group">
                    <label class="form-label">Aktueller Wert</label>
                    <div id="modify-var-current" style="font-family: monospace;"></div>
                </div>
                <div class="form-group">
                    <label class="form-label">Neuer Wert</label>
                    <input type="text" class="form-input" id="modify-var-value">
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="hideModifyModal()">Abbrechen</button>
                <button class="btn btn-primary" onclick="confirmModify()">✏️ Ändern</button>
                <button class="btn btn-warning" onclick="confirmForce()">🔒 Force</button>
            </div>
        </div>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    
    let currentVarId = null;
    
    // Auto-refresh every 2 seconds
    setInterval(refreshWatchTable, 2000);
    
    async function refreshWatchTable() {{
        try {{
            const response = await fetch('/api/online/watch');
            const data = await response.json();
            if (data.success) {{
                updateWatchTable(data.variables);
            }}
        }} catch (err) {{
            console.error('Refresh failed:', err);
        }}
    }}
    
    function updateWatchTable(variables) {{
        variables.forEach(v => {{
            const row = document.querySelector(`tr[data-var-id="${{v.id}}"]`);
            if (row) {{
                const valueCell = row.querySelector('.var-value');
                let displayValue = v.value;
                if (v.data_type === 'BOOL') {{
                    displayValue = v.value ? 'TRUE' : 'FALSE';
                    valueCell.className = 'var-value ' + (v.value ? 'value-bool-true' : 'value-bool-false');
                }}
                if (valueCell.textContent !== String(displayValue)) {{
                    valueCell.textContent = displayValue;
                    row.classList.add('changed');
                    setTimeout(() => row.classList.remove('changed'), 500);
                }}
            }}
        }});
    }}
    
    function refreshAll() {{
        refreshWatchTable();
        showToast('Aktualisiert', 'success');
    }}
    
    function showAddVarModal() {{
        document.getElementById('add-var-modal').classList.remove('hidden');
    }}
    
    function hideAddVarModal() {{
        document.getElementById('add-var-modal').classList.add('hidden');
    }}
    
    async function addVariable() {{
        const name = document.getElementById('var-name').value;
        const type = document.getElementById('var-type').value;
        const address = document.getElementById('var-address').value;
        const device = document.getElementById('var-device').value;
        
        if (!name || !address) {{
            showToast('Name und Adresse erforderlich', 'error');
            return;
        }}
        
        try {{
            const response = await fetch('/api/online/watch', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ name, data_type: type, address, device_id: device }})
            }});
            const data = await response.json();
            if (data.success) {{
                showToast('Variable hinzugefügt', 'success');
                hideAddVarModal();
                setTimeout(() => location.reload(), 500);
            }}
        }} catch (err) {{
            showToast('Fehler', 'error');
        }}
    }}
    
    function modifyVar(id) {{
        currentVarId = id;
        // Find variable data
        fetch('/api/online/watch').then(r => r.json()).then(data => {{
            const v = data.variables.find(x => x.id === id);
            if (v) {{
                document.getElementById('modify-var-name').textContent = v.name + ' (' + v.address + ')';
                document.getElementById('modify-var-current').textContent = v.value;
                document.getElementById('modify-var-value').value = '';
                document.getElementById('modify-modal').classList.remove('hidden');
            }}
        }});
    }}
    
    function hideModifyModal() {{
        document.getElementById('modify-modal').classList.add('hidden');
        currentVarId = null;
    }}
    
    async function confirmModify() {{
        const value = document.getElementById('modify-var-value').value;
        if (!value) return;
        
        try {{
            const response = await fetch(`/api/online/watch/${{currentVarId}}/modify`, {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ value: parseValue(value) }})
            }});
            const data = await response.json();
            if (data.success) {{
                showToast('Wert geändert', 'success');
                hideModifyModal();
                refreshWatchTable();
            }}
        }} catch (err) {{
            showToast('Fehler', 'error');
        }}
    }}
    
    async function confirmForce() {{
        const value = document.getElementById('modify-var-value').value;
        if (!value) return;
        
        try {{
            const response = await fetch(`/api/online/watch/${{currentVarId}}/force`, {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ value: parseValue(value) }})
            }});
            const data = await response.json();
            if (data.success) {{
                showToast('Wert forciert', 'success');
                hideModifyModal();
                setTimeout(() => location.reload(), 500);
            }}
        }} catch (err) {{
            showToast('Fehler', 'error');
        }}
    }}
    
    function forceVar(id) {{
        modifyVar(id);
    }}
    
    async function removeVar(id) {{
        if (!confirm('Variable entfernen?')) return;
        try {{
            await fetch(`/api/online/watch/${{id}}`, {{ method: 'DELETE' }});
            showToast('Variable entfernt', 'success');
            setTimeout(() => location.reload(), 500);
        }} catch (err) {{
            showToast('Fehler', 'error');
        }}
    }}
    
    function parseValue(str) {{
        if (str === 'true' || str === 'TRUE') return true;
        if (str === 'false' || str === 'FALSE') return false;
        if (!isNaN(str)) return str.includes('.') ? parseFloat(str) : parseInt(str);
        return str;
    }}
    
    function selectAll() {{
        const cb = document.getElementById('select-all');
        document.querySelectorAll('.var-select').forEach(c => c.checked = cb.checked);
    }}
    
    async function forceSelected() {{
        const value = prompt('Force-Wert eingeben:');
        if (!value) return;
        // TODO: Implement batch force
        showToast('Force für ausgewählte Variablen', 'success');
    }}
    
    function unforceSelected() {{
        showToast('Force entfernt', 'success');
    }}
    
    async function connectDevice(id) {{
        await fetch(`/api/online/devices/${{id}}/connect`, {{ method: 'POST' }});
        showToast('Verbinde...', 'success');
        setTimeout(() => location.reload(), 1000);
    }}
    
    async function disconnectDevice(id) {{
        await fetch(`/api/online/devices/${{id}}/disconnect`, {{ method: 'POST' }});
        showToast('Trenne...', 'success');
        setTimeout(() => location.reload(), 1000);
    }}
    
    // Network Scan
    async function scanNetwork() {{
        const status = document.getElementById('scan-status');
        status.textContent = 'Scanne...';
        status.className = 'badge-modified';
        
        showToast('Netzwerk-Scan gestartet...', 'success');
        
        try {{
            const response = await fetch('/api/online/scan', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{}})
            }});
            const data = await response.json();
            
            if (data.success) {{
                showToast(`Scan abgeschlossen: ${{data.devices_found}} Geräte, ${{data.plcs_found}} PLCs gefunden`, 'success');
                status.textContent = `${{data.devices_found}} Geräte gefunden`;
                document.getElementById('last-scan').textContent = new Date().toLocaleTimeString();
                
                // Reload to show new devices
                setTimeout(() => location.reload(), 1000);
            }} else {{
                showToast('Scan fehlgeschlagen', 'error');
                status.textContent = 'Fehler';
            }}
        }} catch (err) {{
            showToast('Scan-Fehler: ' + err, 'error');
            status.textContent = 'Fehler';
        }}
    }}
    
    // Load scan config on page load
    async function loadScanConfig() {{
        try {{
            const response = await fetch('/api/online/config');
            const data = await response.json();
            if (data.success && data.config) {{
                document.getElementById('scan-interval').value = Math.round(data.config.scan_interval);
            }}
        }} catch (err) {{
            console.error('Failed to load scan config:', err);
        }}
    }}
    
    // Update scan interval (live preview)
    function updateScanInterval(value) {{
        const interval = parseInt(value);
        if (interval < 90) {{
            showToast('Minimum ist 90 Sekunden!', 'error');
            document.getElementById('scan-interval').value = 90;
        }}
    }}
    
    // Save scan interval
    async function saveScanInterval() {{
        const interval = parseInt(document.getElementById('scan-interval').value);
        
        if (interval < 90) {{
            showToast('Minimum ist 90 Sekunden!', 'error');
            return;
        }}
        
        try {{
            const response = await fetch('/api/online/config', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ scan_interval: interval }})
            }});
            const data = await response.json();
            
            if (data.success) {{
                showToast(data.message || `Scan-Intervall auf ${{interval}}s gesetzt`, 'success');
            }} else {{
                showToast('Fehler beim Speichern', 'error');
            }}
        }} catch (err) {{
            showToast('Fehler: ' + err, 'error');
        }}
    }}
    
    // Auto-scan on load
    window.addEventListener('load', () => {{
        loadScanConfig();
        // Check if we need to scan
        fetch('/api/online/devices')
            .then(r => r.json())
            .then(data => {{
                if (data.devices.length === 0) {{
                    scanNetwork();
                }}
            }});
    }});
    </script>
</body>
</html>"""


# Global diagnostics instance
_diag: Optional[OnlineDiagnostics] = None
_last_scan: float = 0
_scan_interval: float = 90.0  # Default: 90 seconds (minimum)

# Config file for scan settings
SCAN_CONFIG_FILE = "/etc/b3nb0x-plc/online_scan.json"


def load_scan_config() -> dict:
    """Load scan configuration from file."""
    global _scan_interval
    import os
    if os.path.exists(SCAN_CONFIG_FILE):
        try:
            with open(SCAN_CONFIG_FILE, "r") as fh:
                config = json.load(fh)
                _scan_interval = max(90.0, float(config.get("scan_interval", 90.0)))  # Minimum 90s
                return config
        except Exception as e:
            log.error(f"Failed to load scan config: {e}")
    return {"scan_interval": _scan_interval}


def save_scan_config(scan_interval: float) -> bool:
    """Save scan configuration to file."""
    global _scan_interval
    import os
    try:
        # Enforce minimum 90 seconds
        scan_interval = max(90.0, float(scan_interval))
        _scan_interval = scan_interval
        
        os.makedirs(os.path.dirname(SCAN_CONFIG_FILE), exist_ok=True)
        config = {
            "scan_interval": scan_interval,
            "min_interval": 90,
            "max_interval": 3600,
        }
        with open(SCAN_CONFIG_FILE, "w") as fh:
            json.dump(config, fh, indent=2)
        
        log.info(f"Scan interval set to {scan_interval}s")
        return True
    except Exception as e:
        log.error(f"Failed to save scan config: {e}")
        return False


def get_scan_config() -> dict:
    """Get current scan configuration."""
    return {
        "scan_interval": _scan_interval,
        "min_interval": 90,
        "max_interval": 3600,
        "last_scan": _last_scan,
        "next_scan_in": max(0, _scan_interval - (time.time() - _last_scan)) if _last_scan > 0 else 0,
    }


def get_local_network() -> str:
    """Get the local network subnet (e.g., '192.168.1.0/24')."""
    import socket
    import struct
    
    try:
        # Get local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        
        # Assume /24 subnet (most common)
        parts = local_ip.split(".")
        subnet = f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
        return subnet
    except Exception:
        return "127.0.0.0/8"  # Fallback to localhost


def ping_host(ip: str, timeout: float = 1.0) -> bool:
    """Ping a host to check if it's online."""
    import subprocess
    import platform
    
    param = "-n" if platform.system().lower() == "windows" else "-c"
    timeout_param = "-w" if platform.system().lower() == "windows" else "-W"
    
    try:
        result = subprocess.run(
            ["ping", param, "1", timeout_param, str(int(timeout * 1000)), ip],
            capture_output=True,
            timeout=timeout + 1
        )
        return result.returncode == 0
    except Exception:
        # Fallback: try TCP connect to common ports
        return check_port(ip, 80, timeout=0.3) or check_port(ip, 443, timeout=0.3) or check_port(ip, 22, timeout=0.3)


def get_arp_table() -> dict:
    """Get ARP table (IP -> MAC mapping)."""
    import subprocess
    arp_entries = {}
    try:
        # Try 'ip neigh' first (Linux)
        result = subprocess.run(["ip", "neigh", "show"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            for line in result.stdout.strip().split("\n"):
                parts = line.split()
                if len(parts) >= 5:
                    ip = parts[0]
                    mac = parts[4] if len(parts) > 4 else None
                    state = parts[-1] if parts else "UNKNOWN"
                    if state in ("REACHABLE", "STALE", "DELAY"):
                        arp_entries[ip] = {"mac": mac, "state": state}
            return arp_entries
    except Exception:
        pass
    
    try:
        # Fallback: 'arp -a' (Linux/Mac)
        result = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            for line in result.stdout.strip().split("\n"):
                # Parse: ? (192.168.1.1) at 00:11:22:33:44:55 [ether] on eth0
                if "(" in line and ")" in line:
                    ip = line.split("(")[1].split(")")[0]
                    mac = None
                    if " at " in line:
                        mac = line.split(" at ")[1].split(" ")[0]
                    arp_entries[ip] = {"mac": mac, "state": "REACHABLE"}
    except Exception:
        pass
    
    return arp_entries


def scan_network_arp(subnet: str = None, only_plc: bool = True, detect_by_mac: bool = True) -> list[dict]:
    """Scan network using ARP table - detects Siemens devices by MAC even without open ports.
    
    Args:
        subnet: Subnet to scan
        only_plc: If True, only return LOGO!, S7, Modbus, OPC-UA devices.
        detect_by_mac: If True, also detect Siemens devices by MAC address (even without open ports).
    """
    import ipaddress
    
    if subnet is None:
        subnet = get_local_network()
    
    log.info(f"Scanning network via ARP: {subnet} (only_plc={only_plc}, detect_by_mac={detect_by_mac})")
    
    # Get ARP table
    arp_table = get_arp_table()
    log.info(f"ARP table has {len(arp_table)} entries")
    
    devices = []
    
    # Parse subnet to get IP range
    try:
        network = ipaddress.ip_network(subnet, strict=False)
        subnet_ips = set(str(ip) for ip in network.hosts())
    except Exception:
        subnet_ips = set()
    
    # Add devices from ARP table that are in our subnet
    for ip, info in arp_table.items():
        if ip in subnet_ips or subnet is None:
            mac = info.get("mac")
            
            # Check for PLC protocols (open ports)
            plc_info = identify_device(ip, only_supported=only_plc)
            
            # Check MAC for Siemens devices (even without open ports)
            siemens_info = None
            if detect_by_mac and mac:
                siemens_info = identify_by_mac(mac)
            
            # Skip if only_plc and not a PLC (by port or MAC)
            if only_plc and not plc_info and not siemens_info:
                continue
            
            device_info = {
                "ip": ip,
                "online": True,
                "hostname": None,
                "mac": mac,
                "plc": plc_info,
                "siemens": siemens_info,
                "from_arp": True,
                "needs_config": False,
            }
            
            # Try to get hostname
            try:
                import socket
                device_info["hostname"] = socket.gethostbyaddr(ip)[0]
            except Exception:
                pass
            
            if plc_info:
                # Full PLC detected (open ports)
                device_info["device_type"] = plc_info["name"]
                device_info["protocol"] = plc_info["protocol"]
                device_info["port"] = plc_info["port"]
                device_info["icon"] = plc_info.get("icon", "📦")
                device_info["status"] = "online"
                device_info["config_hint"] = None
            elif siemens_info:
                # Siemens device detected by MAC but no open ports
                device_info["device_type"] = siemens_info["device_hint"]
                device_info["protocol"] = "s7?"  # Likely S7 but not configured
                device_info["port"] = 102  # Expected port
                device_info["icon"] = siemens_info["icon"]
                device_info["status"] = "needs_config"
                device_info["needs_config"] = True
                device_info["config_hint"] = "S7-Kommunikation aktivieren: Extras → Ethernet-Verbindungen → S7-Verbindung hinzufügen"
            else:
                device_info["device_type"] = "Host (ARP)"
                device_info["protocol"] = "unknown"
                device_info["port"] = None
                device_info["icon"] = "💻"
                device_info["status"] = "unknown"
                device_info["config_hint"] = None
            
            devices.append(device_info)
    
    # If no PLCs found, do TCP scan for PLC ports
    plc_devices = [d for d in devices if d.get("plc") or d.get("siemens")]
    if len(plc_devices) == 0 or len(devices) < 5:
        log.info("No PLCs in ARP, doing TCP port scan...")
        tcp_devices = scan_network_tcp(subnet, only_plc=only_plc)
        existing_ips = {d["ip"] for d in devices}
        for d in tcp_devices:
            if d["ip"] not in existing_ips:
                devices.append(d)
    
    plc_count = sum(1 for d in devices if d.get("plc") or d.get("siemens"))
    log.info(f"Found {len(devices)} devices ({plc_count} PLCs/Siemens) via ARP scan")
    return devices


def scan_network_tcp(subnet: str = None, only_plc: bool = True) -> list[dict]:
    """Scan network using TCP port scan - only supported PLC types by default.
    
    Args:
        subnet: Subnet to scan
        only_plc: If True, only return LOGO!, S7, Modbus, OPC-UA devices.
    """
    import ipaddress
    import concurrent.futures
    
    if subnet is None:
        subnet = get_local_network()
    
    log.info(f"TCP scanning network: {subnet} (only_plc={only_plc})")
    
    # PLC ports to check (only supported types)
    plc_ports = []
    for proto, info in SUPPORTED_PLC_TYPES.items():
        for port in info["ports"]:
            plc_ports.append((port, proto, info["name"], info["icon"]))
    
    # Also check common ports if not only_plc
    common_ports = []
    if not only_plc:
        common_ports = [22, 80, 443, 8080, 8088, 8089, 8090]
    
    all_ports = plc_ports + [(p, "other", "Other", "💻") for p in common_ports]
    
    try:
        network = ipaddress.ip_network(subnet, strict=False)
        ips = [str(ip) for ip in network.hosts()]
    except Exception:
        return []
    
    if len(ips) > 254:
        ips = ips[:254]
    
    def scan_ip_tcp(ip: str) -> Optional[dict]:
        open_ports = []
        plc_found = None
        
        for port, proto, name, icon in all_ports:
            if check_port(ip, port, timeout=0.2):
                open_ports.append(port)
                if proto != "other" and plc_found is None:
                    plc_found = {
                        "port": port,
                        "protocol": proto,
                        "name": name,
                        "icon": icon,
                    }
        
        # Skip if only_plc and no PLC found
        if only_plc and not plc_found:
            return None
        
        if open_ports:
            device_info = {
                "ip": ip,
                "online": True,
                "hostname": None,
                "mac": None,
                "open_ports": open_ports,
                "plc": plc_found,
                "from_tcp": True,
            }
            
            # Try hostname
            try:
                import socket
                device_info["hostname"] = socket.gethostbyaddr(ip)[0]
            except Exception:
                pass
            
            if plc_found:
                device_info["device_type"] = plc_found["name"]
                device_info["protocol"] = plc_found["protocol"]
                device_info["port"] = plc_found["port"]
                device_info["icon"] = plc_found["icon"]
            else:
                device_info["device_type"] = f"Host (Ports: {', '.join(map(str, open_ports[:3]))})"
                device_info["protocol"] = "tcp"
                device_info["port"] = open_ports[0] if open_ports else None
                device_info["icon"] = "💻"
            
            return device_info
        return None
    
    devices = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=100) as executor:
        results = list(executor.map(scan_ip_tcp, ips))
    
    devices = [d for d in results if d is not None]
    plc_count = sum(1 for d in devices if d.get("plc"))
    log.info(f"TCP scan found {len(devices)} devices ({plc_count} PLCs)")
    return devices


def check_port(ip: str, port: int, timeout: float = 0.5) -> bool:
    """Check if a TCP port is open."""
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((ip, port))
        sock.close()
        return result == 0
    except Exception:
        return False


# Only these device types are shown in Online Diagnostics
SUPPORTED_PLC_TYPES = {
    "logo": {"name": "LOGO!", "icon": "🟡", "ports": [510, 102], "priority": 1},
    "s7": {"name": "S7 (Siemens)", "icon": "🔷", "ports": [102], "priority": 2},
    "modbus": {"name": "Modbus TCP", "icon": "🔌", "ports": [502], "priority": 3},
    "opcua": {"name": "OPC-UA", "icon": "🔗", "ports": [4840], "priority": 4},
}

# Siemens MAC OUI (Organizationally Unique Identifier) prefixes
SIEMENS_MAC_PREFIXES = {
    "00:1c:06": ("LOGO! / Siemens", "🟡"),
    "00:0e:c6": ("Siemens", "🔷"),
    "00:50:c2": ("Siemens", "🔷"),
    "00:80:e1": ("Siemens", "🔷"),
    "00:1b:1b": ("Siemens", "🔷"),
    "08:00:06": ("Siemens", "🔷"),
    "00:1c:06:10": ("LOGO! 8 (0BA8)", "🟡"),  # LOGO! 8 specific
}

# LOGO! 8 (0BA8) VM Memory Map
LOGO8_VM_MAP = {
    "digital_inputs": {"range": "V0-V23", "description": "Digitale Eingänge I1-I24", "icon": "📥"},
    "digital_outputs": {"range": "V512-V531", "description": "Digitale Ausgänge Q1-Q20", "icon": "📤"},
    "markers": {"range": "V800-V863", "description": "Merker M1-M64", "icon": "🧠"},
    "analog_inputs": {"range": "VW0-VW14", "description": "Analoge Eingänge AI1-AI8", "icon": "📊"},
    "analog_outputs": {"range": "VW32-VW38", "description": "Analoge Ausgänge AQ1-AQ4", "icon": "📈"},
}

# LOGO! 8 specific ports and protocols
LOGO8_PORTS = {
    102: {"protocol": "s7", "name": "S7/LOGO! Protocol", "description": "Hauptport für snap7 (VM-Zugriff)"},
    510: {"protocol": "modbus", "name": "Modbus TCP (LOGO!)", "description": "LOGO!-spezifischer Modbus"},
    502: {"protocol": "modbus", "name": "Modbus TCP", "description": "Standard Modbus"},
    80: {"protocol": "http", "name": "Webserver", "description": "Integrierter Webserver (HTML)"},
    8080: {"protocol": "http", "name": "Webserver (Alt)", "description": "Alternativer Webserver-Port"},
}


def identify_logo8(ip: str) -> Optional[dict]:
    """Specific detection for LOGO! 8 (0BA8) devices.
    
    Checks:
    - MAC address (OUI 00:1C:06)
    - S7 port (102)
    - LOGO! Modbus port (510)
    - Webserver ports (80, 8080)
    """
    info = {
        "model": "LOGO! 8 (0BA8)",
        "mac_detected": False,
        "s7_available": False,
        "modbus_available": False,
        "webserver_available": False,
        "ports_open": [],
        "vm_size": 850,  # Bytes
        "config_status": "unknown",
    }
    
    # Check MAC
    mac = get_mac_from_arp(ip)
    if mac and identify_by_mac(mac):
        info["mac_detected"] = True
        info["mac"] = mac
    
    # Check ports
    for port, port_info in LOGO8_PORTS.items():
        if check_port(ip, port, timeout=0.3):
            info["ports_open"].append(port)
            if port == 102:
                info["s7_available"] = True
            elif port in (502, 510):
                info["modbus_available"] = True
            elif port in (80, 8080):
                info["webserver_available"] = True
    
    # Determine config status
    if info["s7_available"]:
        info["config_status"] = "ready"
        info["status_text"] = "Bereit für S7-Verbindung"
    elif info["webserver_available"]:
        info["config_status"] = "webserver_only"
        info["status_text"] = "Nur Webserver aktiv (S7 nicht konfiguriert)"
    elif info["mac_detected"]:
        info["config_status"] = "needs_config"
        info["status_text"] = "Erkannt, aber keine Kommunikation aktiv"
    else:
        info["config_status"] = "unknown"
        info["status_text"] = "Nicht als LOGO! erkannt"
    
    return info if info["mac_detected"] or info["ports_open"] else None


def identify_by_mac(mac: str) -> Optional[dict]:
    """Identify device manufacturer by MAC address OUI."""
    if not mac:
        return None
    
    mac = mac.lower().strip()
    
    # Check 3-byte prefix first (most common)
    prefix3 = ":".join(mac.split(":")[:3])
    
    # Check 4-byte prefix for more specific (e.g., LOGO!)
    prefix4 = ":".join(mac.split(":")[:4])
    
    if prefix4 in SIEMENS_MAC_PREFIXES:
        name, icon = SIEMENS_MAC_PREFIXES[prefix4]
        return {"manufacturer": "Siemens", "device_hint": name, "icon": icon, "match": "specific"}
    
    if prefix3 in SIEMENS_MAC_PREFIXES:
        name, icon = SIEMENS_MAC_PREFIXES[prefix3]
        return {"manufacturer": "Siemens", "device_hint": name, "icon": icon, "match": "oui"}
    
    return None


def get_mac_from_arp(ip: str) -> Optional[str]:
    """Get MAC address for an IP from ARP table."""
    import subprocess
    
    try:
        # Try 'ip neigh' first
        result = subprocess.run(
            ["ip", "neigh", "show", ip],
            capture_output=True, text=True, timeout=2
        )
        if result.returncode == 0 and "lladdr" in result.stdout:
            parts = result.stdout.split()
            for i, part in enumerate(parts):
                if part == "lladdr" and i + 1 < len(parts):
                    return parts[i + 1].lower()
    except Exception:
        pass
    
    try:
        # Fallback: 'arp'
        result = subprocess.run(
            ["arp", "-n", ip],
            capture_output=True, text=True, timeout=2
        )
        if result.returncode == 0:
            for line in result.stdout.split("\n"):
                if ip in line:
                    # Parse MAC from line
                    import re
                    mac_match = re.search(r'([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}', line)
                    if mac_match:
                        return mac_match.group().lower().replace("-", ":")
    except Exception:
        pass
    
    return None


def identify_device(ip: str, only_supported: bool = True) -> Optional[dict]:
    """Identify what kind of PLC device is at this IP.
    
    Args:
        ip: IP address to check
        only_supported: If True, only return LOGO!, S7, Modbus, OPC-UA devices.
                       If False, also return other industrial devices.
    """
    found = []
    
    # Check supported PLC types first
    for proto, info in SUPPORTED_PLC_TYPES.items():
        for port in info["ports"]:
            if check_port(ip, port, timeout=0.3):
                found.append({
                    "port": port,
                    "protocol": proto,
                    "name": info["name"],
                    "icon": info["icon"],
                    "priority": info["priority"],
                })
    
    # If not only_supported, also check other industrial protocols
    if not only_supported:
        other_ports = {
            44818: ("ethernetip", "EtherNet/IP", "🟠", 5),
            2404: ("iec104", "IEC 60870-5-104", "⚡", 6),
            20000: ("dnp3", "DNP3", "🔌", 7),
            5020: ("sim", "PLC Simulator", "🎮", 8),
        }
        for port, (proto, name, icon, priority) in other_ports.items():
            if check_port(ip, port, timeout=0.3):
                found.append({
                    "port": port,
                    "protocol": proto,
                    "name": name,
                    "icon": icon,
                    "priority": priority,
                })
    
    if found:
        # Sort by priority (LOGO! first, then S7, etc.)
        found.sort(key=lambda x: x["priority"])
        return found[0]
    
    return None


def is_supported_plc(device: dict) -> bool:
    """Check if a device is a supported PLC type (LOGO!, S7, Modbus, OPC-UA)."""
    if not device:
        return False
    protocol = device.get("protocol", "")
    return protocol in SUPPORTED_PLC_TYPES


def scan_network_for_devices(subnet: str = None, use_nmap: bool = False, method: str = "auto", only_plc: bool = True) -> list[dict]:
    """Scan network for PLC devices (LOGO!, S7, Modbus, OPC-UA).
    
    Args:
        subnet: Subnet to scan (e.g., '192.168.1.0/24'). If None, auto-detect.
        use_nmap: Use nmap for more detailed scanning (if installed).
        method: Scan method - 'auto', 'arp', 'tcp', 'ping', or 'nmap'.
        only_plc: If True (default), only return LOGO!, S7, Modbus, OPC-UA devices.
    """
    import ipaddress
    import concurrent.futures
    
    if subnet is None:
        subnet = get_local_network()
    
    log.info(f"Scanning network: {subnet} (method: {method}, only_plc: {only_plc})")
    
    devices = []
    
    if method == "arp":
        return scan_network_arp(subnet, only_plc=only_plc)
    elif method == "tcp":
        return scan_network_tcp(subnet, only_plc=only_plc)
    elif method == "nmap" and use_nmap:
        return scan_network_nmap(subnet)
    
    # Auto method: Try ARP first (fast), then TCP scan for PLCs
    arp_devices = scan_network_arp(subnet, only_plc=only_plc)
    devices.extend(arp_devices)
    
    # Also do ping scan for PLC devices not in ARP
    try:
        network = ipaddress.ip_network(subnet, strict=False)
        ips = [str(ip) for ip in network.hosts()]
        if len(ips) > 254:
            ips = ips[:254]
        
        existing_ips = {d["ip"] for d in devices}
        
        def ping_scan(ip: str) -> Optional[dict]:
            if ip in existing_ips:
                return None
            if ping_host(ip, timeout=0.3):
                # Check for PLC (only supported types)
                plc_info = identify_device(ip, only_supported=only_plc)
                
                # Skip if only_plc and not a supported PLC
                if only_plc and not plc_info:
                    return None
                
                device_info = {
                    "ip": ip,
                    "online": True,
                    "hostname": None,
                    "mac": None,
                    "plc": plc_info,
                    "from_ping": True,
                }
                try:
                    import socket
                    device_info["hostname"] = socket.gethostbyaddr(ip)[0]
                except Exception:
                    pass
                
                if plc_info:
                    device_info["device_type"] = plc_info["name"]
                    device_info["protocol"] = plc_info["protocol"]
                    device_info["port"] = plc_info["port"]
                    device_info["icon"] = plc_info.get("icon", "📦")
                else:
                    device_info["device_type"] = "Host (Ping)"
                    device_info["protocol"] = "icmp"
                    device_info["port"] = None
                    device_info["icon"] = "💻"
                
                return device_info
            return None
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=100) as executor:
            results = list(executor.map(ping_scan, ips))
        
        devices.extend([d for d in results if d is not None])
    except Exception as e:
        log.error(f"Ping scan error: {e}")
    
    plc_count = sum(1 for d in devices if d.get("plc"))
    log.info(f"Found {len(devices)} devices total, {plc_count} PLCs")
    return devices


def scan_network_nmap(subnet: str = None) -> list[dict]:
    """Scan network using nmap (if installed)."""
    import subprocess
    
    if subnet is None:
        subnet = get_local_network()
    
    devices = []
    
    try:
        # Quick host discovery with nmap
        result = subprocess.run(
            ["nmap", "-sn", "-oG", "-", subnet],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            for line in result.stdout.split("\n"):
                if line.startswith("Host:"):
                    parts = line.split()
                    ip = parts[1].strip("()")
                    
                    device_info = {
                        "ip": ip,
                        "online": True,
                        "hostname": parts[2].strip("()") if len(parts) > 2 else None,
                        "mac": None,
                        "plc": None,
                        "from_nmap": True,
                    }
                    
                    # Check for PLC
                    plc_info = identify_device(ip)
                    if plc_info:
                        device_info["plc"] = plc_info
                        device_info["device_type"] = plc_info["name"]
                        device_info["protocol"] = plc_info["protocol"]
                        device_info["port"] = plc_info["port"]
                    else:
                        device_info["device_type"] = "Host (nmap)"
                        device_info["protocol"] = "unknown"
                        device_info["port"] = None
                    
                    devices.append(device_info)
    except FileNotFoundError:
        log.warning("nmap not installed, falling back to ARP/TCP scan")
        return scan_network_arp(subnet)
    except Exception as e:
        log.error(f"nmap scan error: {e}")
    
    return devices


def scan_and_update_devices(diag: OnlineDiagnostics, only_plc: bool = True):
    """Scan network and update device list in diagnostics.
    
    Connected devices remain in the list even if they go offline.
    New devices are added automatically.
    
    Args:
        diag: OnlineDiagnostics instance
        only_plc: If True, only scan for LOGO!, S7, Modbus, OPC-UA devices.
    """
    global _last_scan
    
    # Rate limit scans
    if time.time() - _last_scan < _scan_interval:
        return
    
    _last_scan = time.time()
    
    subnet = get_local_network()
    log.info(f"Scanning network for PLCs: {subnet}")
    
    # Scan for supported PLC devices only
    devices = scan_network_for_devices(subnet, only_plc=only_plc)
    
    # Track which devices we've seen in this scan
    seen_ips = set()
    
    for dev in devices:
        ip = dev["ip"]
        seen_ips.add(ip)
        plc_info = dev.get("plc")
        
        # Create or update device status
        device_id = f"net-{ip.replace('.', '-')}"
        
        # Check if device already exists (by IP)
        existing = None
        for d in diag.devices.values():
            if d.host == ip:
                existing = d
                break
        
        if existing:
            # Update existing device - KEEP IT (don't remove!)
            existing.last_seen = time.time()
            existing.state = ConnectionState.ONLINE
            
            if plc_info:
                existing.device_name = plc_info["name"]
                existing.protocol = plc_info["protocol"]
                existing.port = plc_info["port"]
                existing.response_time_ms = 1.0  # Simulated
                existing.error_count = 0
                existing.last_error = ""
            
            log.debug(f"Updated existing device: {ip}")
        else:
            # Add new device (only if it's a supported PLC or only_plc=False)
            if plc_info or not only_plc:
                diag.add_device(DeviceStatus(
                    device_id=device_id,
                    device_name=plc_info["name"] if plc_info else dev.get("device_type", f"Host {ip}"),
                    host=ip,
                    port=plc_info["port"] if plc_info else (dev.get("port", 0) or 0),
                    protocol=plc_info["protocol"] if plc_info else dev.get("protocol", "unknown"),
                    state=ConnectionState.ONLINE,
                    connected_at=time.time(),
                    last_seen=time.time(),
                    response_time_ms=1.0,
                ))
                log.info(f"Added new device: {ip} ({plc_info['name'] if plc_info else 'Host'})")
    
    # Mark devices as offline if not seen in this scan
    # BUT KEEP THEM IN THE LIST (don't delete!)
    for d in list(diag.devices.values()):
        if d.host not in seen_ips and d.device_id.startswith("net-"):
            if d.state != ConnectionState.OFFLINE:
                d.state = ConnectionState.OFFLINE
                log.info(f"Device offline: {d.host} ({d.device_name})")
    
    plc_count = sum(1 for d in diag.devices.values() if d.device_id.startswith("net-"))
    online_count = sum(1 for d in diag.devices.values() if d.state == ConnectionState.ONLINE)
    log.info(f"Scan complete: {plc_count} PLCs total, {online_count} online")


def get_diagnostics() -> OnlineDiagnostics:
    """Get or create the global diagnostics instance.
    
    Only scans for supported PLC types: LOGO!, S7, Modbus, OPC-UA.
    Devices remain in list even when offline.
    Scan interval is configurable (minimum 90 seconds).
    """
    global _diag
    if _diag is None:
        # Load scan configuration
        load_scan_config()
        
        _diag = OnlineDiagnostics()
        
        # Initial network scan (only PLCs)
        scan_and_update_devices(_diag, only_plc=True)
        
        # Start background monitoring and periodic rescans
        _diag.start_monitoring(1.0)
        
        # Start periodic network rescan thread (configurable interval)
        def rescan_loop():
            while True:
                time.sleep(_scan_interval)
                try:
                    scan_and_update_devices(_diag, only_plc=True)
                except Exception as e:
                    log.error(f"Rescan error: {e}")
        
        threading.Thread(target=rescan_loop, daemon=True, name="net-scan").start()
    
    return _diag


# API handlers
def handle_online_api(path: str, method: str, body: dict, diag: OnlineDiagnostics) -> tuple[int, dict]:
    """Handle online diagnostics API requests."""
    
    # GET /api/online/watch - Get watch table
    if path == "/api/online/watch" and method == "GET":
        return 200, {
            "success": True,
            "variables": diag.watch_table.get_all(),
        }
    
    # POST /api/online/watch - Add variable
    if path == "/api/online/watch" and method == "POST":
        var = WatchVariable(
            name=body.get("name", ""),
            address=body.get("address", ""),
            data_type=body.get("data_type", "BOOL"),
            device_id=body.get("device_id", ""),
        )
        diag.watch_table.add_variable(var)
        
        # Add to device
        if var.device_id in diag.devices:
            diag.devices[var.device_id].variables.append(var.id)
        
        return 200, {
            "success": True,
            "variable": var.to_dict(),
        }
    
    # DELETE /api/online/watch/<id> - Remove variable
    if path.startswith("/api/online/watch/") and method == "DELETE":
        var_id = path.split("/")[-1]
        success = diag.watch_table.remove_variable(var_id)
        return 200 if success else 404, {"success": success}
    
    # POST /api/online/watch/<id>/modify - Modify value
    if path.startswith("/api/online/watch/") and path.endswith("/modify") and method == "POST":
        var_id = path.split("/")[4]
        success = diag.write_variable(var_id, body.get("value"))
        return 200 if success else 404, {"success": success}
    
    # POST /api/online/watch/<id>/force - Force value
    if path.startswith("/api/online/watch/") and path.endswith("/force") and method == "POST":
        var_id = path.split("/")[4]
        success = diag.force_variable(var_id, body.get("value"))
        return 200 if success else 404, {"success": success}
    
    # GET /api/online/devices - Get devices
    if path == "/api/online/devices" and method == "GET":
        return 200, {
            "success": True,
            "devices": diag.get_all_devices(),
        }
    
    # POST /api/online/devices/<id>/connect
    if path.startswith("/api/online/devices/") and path.endswith("/connect") and method == "POST":
        device_id = path.split("/")[4]
        success = diag.connect_device(device_id)
        return 200 if success else 404, {"success": success}
    
    # POST /api/online/devices/<id>/disconnect
    if path.startswith("/api/online/devices/") and path.endswith("/disconnect") and method == "POST":
        device_id = path.split("/")[4]
        success = diag.disconnect_device(device_id)
        return 200 if success else 404, {"success": success}
    
    # GET /api/online/summary - Get summary
    if path == "/api/online/summary" and method == "GET":
        return 200, {
            "success": True,
            "summary": diag.get_summary(),
        }
    
    # POST /api/online/scan - Trigger manual network scan
    if path == "/api/online/scan" and method == "POST":
        global _last_scan
        _last_scan = 0  # Force rescan
        subnet = body.get("subnet") if body else None
        method = body.get("method", "auto") if body else "auto"
        only_plc = body.get("only_plc", True) if body else True  # Default: only PLCs
        
        devices = scan_network_for_devices(
            subnet,
            method=method,
            only_plc=only_plc
        )
        
        # Update diagnostics
        scan_and_update_devices(diag, only_plc=only_plc)
        
        plcs = [d for d in devices if d.get("plc")]
        
        return 200, {
            "success": True,
            "devices_found": len(devices),
            "devices": devices,
            "plcs_found": len(plcs),
            "supported_types": list(SUPPORTED_PLC_TYPES.keys()),
            "message": f"Gefunden: {len(plcs)} PLCs ({', '.join(set(d['plc']['name'] for d in plcs))})" if plcs else "Keine PLCs gefunden",
        }
    
    # GET /api/online/devices - Get devices (with network info)
    if path == "/api/online/devices" and method == "GET":
        devices = diag.get_all_devices()
        return 200, {
            "success": True,
            "devices": devices,
            "subnet": get_local_network(),
            "last_scan": _last_scan,
        }
    
    # GET /api/online/config - Get scan configuration
    if path == "/api/online/config" and method == "GET":
        return 200, {
            "success": True,
            "config": get_scan_config(),
        }
    
    # POST /api/online/config - Set scan configuration
    if path == "/api/online/config" and method == "POST":
        scan_interval = body.get("scan_interval", 90) if body else 90
        success = save_scan_config(scan_interval)
        return 200 if success else 500, {
            "success": success,
            "config": get_scan_config(),
            "message": f"Scan-Intervall auf {max(90, int(scan_interval))} Sekunden gesetzt" if success else "Fehler beim Speichern",
        }
    
    return 404, {"success": False, "error": "Not found"}
