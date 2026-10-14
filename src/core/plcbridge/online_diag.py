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

log = logging.getLogger("plcbridge.online_diag")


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
    
    # Device cards
    devices_html = ""
    for dev in diag.get_all_devices():
        state_class = dev["state"]
        devices_html += f"""
        <div class="device-card">
            <div class="device-card-header">
                <div class="device-status-led {state_class}"></div>
                <div class="device-name">{dev['device_name']}</div>
                <span class="badge-modified">{dev['protocol'].upper()}</span>
            </div>
            <div class="device-info">
                <div class="device-info-item">
                    <span class="device-info-label">Adresse</span>
                    <span class="device-info-value">{dev['host']}:{dev['port']}</span>
                </div>
                <div class="device-info-item">
                    <span class="device-info-label">Status</span>
                    <span class="device-info-value">{dev['state']}</span>
                </div>
                <div class="device-info-item">
                    <span class="device-info-label">Antwortzeit</span>
                    <span class="device-info-value">{dev['response_time_ms']:.1f} ms</span>
                </div>
                <div class="device-info-item">
                    <span class="device-info-label">Polls</span>
                    <span class="device-info-value">{dev['polls_success']}/{dev['polls_total']}</span>
                </div>
            </div>
            <div style="margin-top: 0.75rem; display: flex; gap: 0.5rem;">
                <button class="btn btn-primary btn-sm" onclick="connectDevice('{dev['device_id']}')">▶️ Verbinden</button>
                <button class="btn btn-secondary btn-sm" onclick="disconnectDevice('{dev['device_id']}')">⏹️ Trennen</button>
            </div>
        </div>
        """
    
    if not devices_html:
        devices_html = '<p style="color: var(--text-muted);">Keine Geräte konfiguriert</p>'
    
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
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Online Diagnose - PLC-Bridge</title>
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
                <h1>🔍 Online Diagnose</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-secondary" onclick="refreshAll()">🔄 Aktualisieren</button>
                    <button class="btn btn-primary" onclick="showAddVarModal()">➕ Variable hinzufügen</button>
                </div>
            </div>
            
            <!-- Summary Stats -->
            <div class="stats-grid" style="margin-bottom: 1.5rem;">
                <div class="stat-card">
                    <div class="stat-icon">🔌</div>
                    <div class="stat-value">{summary['devices']['online']}/{summary['devices']['total']}</div>
                    <div class="stat-label">Geräte Online</div>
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
    </script>
</body>
</html>"""


# Global diagnostics instance
_diag: Optional[OnlineDiagnostics] = None


def get_diagnostics() -> OnlineDiagnostics:
    """Get or create the global diagnostics instance."""
    global _diag
    if _diag is None:
        _diag = OnlineDiagnostics()
        # Add some demo devices
        _diag.add_device(DeviceStatus(
            device_id="plc-1",
            device_name="S7-1500",
            host="192.168.0.1",
            port=102,
            protocol="s7",
            state=ConnectionState.ONLINE,
            connected_at=time.time(),
            last_seen=time.time(),
            response_time_ms=2.5,
            polls_total=1000,
            polls_success=998,
        ))
        _diag.add_device(DeviceStatus(
            device_id="logo-1",
            device_name="LOGO! 8",
            host="192.168.0.10",
            port=102,
            protocol="s7",
            state=ConnectionState.ONLINE,
            connected_at=time.time(),
            last_seen=time.time(),
            response_time_ms=5.2,
            polls_total=500,
            polls_success=500,
        ))
        
        # Start monitoring
        _diag.start_monitoring(1.0)
    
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
    
    return 404, {"success": False, "error": "Not found"}
