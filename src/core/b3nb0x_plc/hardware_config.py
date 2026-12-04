"""Hardware Configurator - Step 2: Graphical hardware configuration.

Provides a TIA Portal-style hardware configurator:
- Device library/catalog (S7-300/400/1200/1500, LOGO!, Modbus, OPC-UA)
- Graphical rack/slot visualization
- Drag & Drop device configuration
- IP address configuration
- Device properties editor

NO CODE FROM SIEMENS TIA PORTAL!
Pure open-source implementation based on:
- IEC 61131-3 standards
- Our own designs and visualizations
- Open protocols (S7comm, Modbus, OPC-UA)
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Optional

log = logging.getLogger("b3nb0x_plc.hardware_config")


# ============================================================================
# Device Library (Catalog)
# ============================================================================

@dataclass
class DeviceTemplate:
    """A device template in the hardware library."""
    id: str
    name: str
    manufacturer: str
    type: str  # plc, io, hmi, drive, gateway
    family: str  # S7-300, S7-1200, S7-1500, LOGO, etc.
    description: str
    icon: str
    # Technical specs
    protocol: str  # s7, modbus, opcua, profinet
    default_port: int
    rack_slots: int = 1  # How many slots it occupies
    # Capabilities
    has_webserver: bool = False
    has_opcua: bool = False
    max_io: int = 0
    # Configuration schema
    config_schema: dict = field(default_factory=dict)


# Device Library - Open source device descriptions
DEVICE_LIBRARY: list[DeviceTemplate] = [
    # Siemens S7 Family (using open S7comm protocol)
    DeviceTemplate(
        id="s7-300-cpu314",
        name="CPU 314",
        manufacturer="Siemens",
        type="plc",
        family="S7-300",
        description="S7-300 CPU 314 - Kompakte SPS für mittlere Anwendungen",
        icon="🔷",
        protocol="s7",
        default_port=102,
        rack_slots=1,
        has_webserver=True,
        max_io=1024,
        config_schema={
            "rack": {"type": "int", "default": 0, "min": 0, "max": 3},
            "slot": {"type": "int", "default": 2, "min": 1, "max": 11},
        },
    ),
    DeviceTemplate(
        id="s7-1200-cpu1214",
        name="CPU 1214C",
        manufacturer="Siemens",
        type="plc",
        family="S7-1200",
        description="S7-1200 CPU 1214C - Kompakte SPS mit integriertem PROFINET",
        icon="🔷",
        protocol="s7",
        default_port=102,
        rack_slots=1,
        has_webserver=True,
        has_opcua=True,
        max_io=1024,
        config_schema={
            "rack": {"type": "int", "default": 0, "min": 0, "max": 0},
            "slot": {"type": "int", "default": 1, "min": 1, "max": 1},
        },
    ),
    DeviceTemplate(
        id="s7-1500-cpu1511",
        name="CPU 1511-1 PN",
        manufacturer="Siemens",
        type="plc",
        family="S7-1500",
        description="S7-1500 CPU 1511-1 PN - High-Performance SPS mit PROFINET",
        icon="🔶",
        protocol="s7",
        default_port=102,
        rack_slots=1,
        has_webserver=True,
        has_opcua=True,
        max_io=2048,
        config_schema={
            "rack": {"type": "int", "default": 0, "min": 0, "max": 0},
            "slot": {"type": "int", "default": 1, "min": 1, "max": 1},
        },
    ),
    DeviceTemplate(
        id="s7-1500-cpu1515",
        name="CPU 1515-2 PN",
        manufacturer="Siemens",
        type="plc",
        family="S7-1500",
        description="S7-1500 CPU 1515-2 PN - Dual PROFINET, High-Performance",
        icon="🔶",
        protocol="s7",
        default_port=102,
        rack_slots=1,
        has_webserver=True,
        has_opcua=True,
        max_io=4096,
        config_schema={},
    ),
    # Siemens LOGO!
    DeviceTemplate(
        id="logo-0ba8",
        name="LOGO! 8",
        manufacturer="Siemens",
        type="plc",
        family="LOGO!",
        description="LOGO! 8 - Logikmodul für kleine Automatisierungsaufgaben",
        icon="🟡",
        protocol="s7",
        default_port=102,
        rack_slots=1,
        has_webserver=True,
        max_io=24,
        config_schema={
            "logo_mode": {"type": "bool", "default": True},
            "rack": {"type": "int", "default": 1, "min": 1, "max": 1},
            "slot": {"type": "int", "default": 1, "min": 1, "max": 1},
        },
    ),
    # Modbus Devices
    DeviceTemplate(
        id="modbus-tcp-gateway",
        name="Modbus TCP Gateway",
        manufacturer="Generic",
        type="gateway",
        family="Modbus",
        description="Generisches Modbus TCP Gateway (Wago, Moxa, etc.)",
        icon="🔌",
        protocol="modbus",
        default_port=502,
        rack_slots=1,
        max_io=512,
        config_schema={
            "unit_id": {"type": "int", "default": 1, "min": 1, "max": 247},
        },
    ),
    DeviceTemplate(
        id="modbus-rtu-gateway",
        name="Modbus RTU Gateway",
        manufacturer="Generic",
        type="gateway",
        family="Modbus",
        description="Modbus RTU zu TCP Gateway",
        icon="🔌",
        protocol="modbus",
        default_port=502,
        rack_slots=1,
        config_schema={},
    ),
    # OPC-UA Devices
    DeviceTemplate(
        id="opcua-server",
        name="OPC-UA Server",
        manufacturer="Generic",
        type="gateway",
        family="OPC-UA",
        description="OPC-UA Server (Unified Architecture)",
        icon="🔗",
        protocol="opcua",
        default_port=4840,
        rack_slots=1,
        has_opcua=True,
        config_schema={
            "security_mode": {"type": "string", "default": "none", "options": ["none", "sign", "sign_and_encrypt"]},
            "namespace": {"type": "int", "default": 2, "min": 0, "max": 100},
        },
    ),
    # Wago
    DeviceTemplate(
        id="wago-750-841",
        name="750-841",
        manufacturer="Wago",
        type="plc",
        family="PFC200",
        description="Wago PFC200 Controller - CODESYS basiert",
        icon="🟢",
        protocol="modbus",
        default_port=502,
        rack_slots=1,
        has_webserver=True,
        has_opcua=True,
        max_io=512,
        config_schema={},
    ),
    # Raspberry Pi (as PLC)
    DeviceTemplate(
        id="raspberry-pi-plc",
        name="Raspberry Pi (OpenPLC)",
        manufacturer="Raspberry Pi",
        type="plc",
        family="OpenPLC",
        description="Raspberry Pi mit OpenPLC Runtime - Open Source SPS!",
        icon="🍓",
        protocol="modbus",
        default_port=502,
        rack_slots=1,
        has_webserver=True,
        max_io=32,
        config_schema={},
    ),
    # B3nB0x-PLC Simulator
    DeviceTemplate(
        id="b3nb0x-plc-sim",
        name="B3nB0x-PLC Simulator",
        manufacturer="B3nB0x-PLC",
        type="plc",
        family="Simulator",
        description="Unser eigener Soft-SPS Simulator für Tests",
        icon="🎮",
        protocol="modbus",
        default_port=5020,
        rack_slots=1,
        has_webserver=False,
        max_io=256,
        config_schema={},
    ),
]


# ============================================================================
# Rack Configuration
# ============================================================================

@dataclass
class RackSlot:
    """A slot in a rack."""
    slot_number: int
    device: Optional[DeviceTemplate] = None
    device_instance_id: Optional[str] = None
    # Module info (for IO modules)
    module_type: str = "cpu"  # cpu, di, do, ai, ao, comm
    channels: int = 0


@dataclass
class Rack:
    """A hardware rack (like S7-300/400 rack)."""
    rack_number: int
    name: str
    slots: list[RackSlot] = field(default_factory=list)
    max_slots: int = 11
    
    def __post_init__(self):
        if not self.slots:
            # Create default slots
            self.slots = [RackSlot(slot_number=i) for i in range(1, self.max_slots + 1)]
    
    def add_device(self, slot: int, device: DeviceTemplate, instance_id: str) -> bool:
        """Add a device to a slot."""
        if 1 <= slot <= self.max_slots:
            # Check if slots are occupied
            for s in range(slot, slot + device.rack_slots):
                if s > self.max_slots:
                    return False
                if self.slots[s - 1].device is not None:
                    return False
            
            # Place device
            for s in range(slot, slot + device.rack_slots):
                self.slots[s - 1].device = device
                self.slots[s - 1].device_instance_id = instance_id
            return True
        return False
    
    def remove_device(self, instance_id: str) -> bool:
        """Remove a device by instance ID."""
        removed = False
        for slot in self.slots:
            if slot.device_instance_id == instance_id:
                slot.device = None
                slot.device_instance_id = None
                removed = True
        return removed
    
    def to_dict(self) -> dict:
        return {
            "rack_number": self.rack_number,
            "name": self.name,
            "max_slots": self.max_slots,
            "slots": [
                {
                    "slot_number": s.slot_number,
                    "device_id": s.device.id if s.device else None,
                    "device_name": s.device.name if s.device else None,
                    "instance_id": s.device_instance_id,
                    "module_type": s.module_type,
                }
                for s in self.slots
            ],
        }


# ============================================================================
# Hardware Configuration UI
# ============================================================================

HARDWARE_CONFIG_CSS = """
/* Hardware Configurator Styles */
.hw-toolbar {
    display: flex;
    gap: 0.5rem;
    padding: 1rem;
    background: var(--bg-tertiary);
    border-radius: var(--radius-lg);
    margin-bottom: 1.5rem;
    flex-wrap: wrap;
}

.hw-library {
    width: 280px;
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
    max-height: 600px;
    overflow-y: auto;
}

.hw-library-title {
    font-weight: 600;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.hw-category {
    margin-bottom: 1rem;
}

.hw-category-title {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    color: var(--text-muted);
    padding: 0.5rem;
    cursor: pointer;
}

.hw-device {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.75rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    margin-bottom: 0.5rem;
    cursor: grab;
    transition: var(--transition);
    background: var(--bg-primary);
}

.hw-device:hover {
    border-color: var(--accent-primary);
    box-shadow: var(--shadow-sm);
}

.hw-device:active {
    cursor: grabbing;
}

.hw-device-icon {
    width: 40px;
    height: 40px;
    border-radius: var(--radius-md);
    background: var(--bg-tertiary);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.25rem;
}

.hw-device-info {
    flex: 1;
}

.hw-device-name {
    font-weight: 500;
    font-size: 0.875rem;
}

.hw-device-desc {
    font-size: 0.75rem;
    color: var(--text-muted);
}

.hw-workspace {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 1.5rem;
}

.rack {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
}

.rack-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid var(--border-color);
}

.rack-title {
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.rack-slots {
    display: flex;
    gap: 4px;
    background: #1a1a2e;
    padding: 8px;
    border-radius: var(--radius-md);
    overflow-x: auto;
}

.rack-slot {
    width: 60px;
    height: 120px;
    background: #16213e;
    border: 2px solid #0f3460;
    border-radius: 4px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    position: relative;
    transition: var(--transition);
}

.rack-slot:hover {
    border-color: var(--accent-primary);
}

.rack-slot.occupied {
    background: linear-gradient(180deg, #1e3a5f 0%, #0f3460 100%);
    border-color: var(--accent-primary);
}

.rack-slot.drag-over {
    background: rgba(59, 130, 246, 0.2);
    border-color: var(--accent-primary);
    border-style: dashed;
}

.slot-number {
    position: absolute;
    top: 4px;
    font-size: 0.625rem;
    color: #64748b;
    font-weight: 600;
}

.slot-device {
    font-size: 1.5rem;
}

.slot-name {
    font-size: 0.5rem;
    color: #94a3b8;
    text-align: center;
    padding: 0 4px;
    margin-top: 4px;
}

.slot-leds {
    display: flex;
    gap: 2px;
    margin-top: 8px;
}

.slot-led {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #22c55e;
}

.slot-led.off {
    background: #334155;
}

/* Device Properties Panel */
.props-panel {
    width: 320px;
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
}

.props-title {
    font-weight: 600;
    margin-bottom: 1rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid var(--border-color);
}

.prop-group {
    margin-bottom: 1rem;
}

.prop-label {
    font-size: 0.75rem;
    font-weight: 500;
    color: var(--text-muted);
    text-transform: uppercase;
    margin-bottom: 0.5rem;
}

.prop-value {
    font-size: 0.875rem;
}

/* Network View */
.network-view {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    min-height: 400px;
    position: relative;
}

.network-device {
    position: absolute;
    width: 80px;
    height: 80px;
    background: var(--bg-tertiary);
    border: 2px solid var(--border-color);
    border-radius: var(--radius-lg);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    cursor: move;
    transition: var(--transition);
}

.network-device:hover {
    border-color: var(--accent-primary);
    box-shadow: var(--shadow-md);
}

.network-device.selected {
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2);
}

.network-device-icon {
    font-size: 1.75rem;
}

.network-device-name {
    font-size: 0.625rem;
    text-align: center;
    margin-top: 0.25rem;
}

.network-device-ip {
    font-size: 0.5rem;
    color: var(--text-muted);
}
"""


def get_hardware_config_html() -> str:
    """Generate the hardware configurator page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    # Group devices by family
    families = {}
    for dev in DEVICE_LIBRARY:
        if dev.family not in families:
            families[dev.family] = []
        families[dev.family].append(dev)
    
    # Library HTML
    library_html = ""
    for family, devices in sorted(families.items()):
        devices_html = "".join([
            f"""
            <div class="hw-device" draggable="true" data-device-id="{d.id}"
                 ondragstart="dragDevice(event, '{d.id}')">
                <div class="hw-device-icon">{d.icon}</div>
                <div class="hw-device-info">
                    <div class="hw-device-name">{d.name}</div>
                    <div class="hw-device-desc">{d.manufacturer}</div>
                </div>
            </div>
            """
            for d in devices
        ])
        library_html += f"""
        <div class="hw-category">
            <div class="hw-category-title" onclick="toggleCategory(this)">▼ {family}</div>
            <div class="hw-category-items">{devices_html}</div>
        </div>
        """
    
    # Default rack (empty)
    rack_html = generate_rack_html(0, "Rack 0", 11)
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Hardware Konfiguration - B3nB0x-PLC</title>
    <style>{MODERN_CSS}{HARDWARE_CONFIG_CSS}</style>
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
                    <a href="/projects" class="nav-item">
                        <span class="icon">📁</span>
                        <span>Projekte</span>
                    </a>
                    <a href="/hardware" class="nav-item active">
                        <span class="icon">🔧</span>
                        <span>Hardware</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>🔧 Hardware Konfiguration</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-secondary" onclick="addRack()">➕ Rack hinzufügen</button>
                    <button class="btn btn-primary" onclick="saveConfiguration()">💾 Speichern</button>
                </div>
            </div>
            
            <div class="hw-toolbar">
                <button class="btn btn-secondary btn-sm" onclick="setView('rack')">📋 Rack-Ansicht</button>
                <button class="btn btn-secondary btn-sm" onclick="setView('network')">🌐 Netzwerk-Ansicht</button>
                <button class="btn btn-secondary btn-sm" onclick="setView('table')">📊 Tabellen-Ansicht</button>
            </div>
            
            <div style="display: flex; gap: 1.5rem;">
                <!-- Device Library -->
                <div class="hw-library">
                    <div class="hw-library-title">
                        <span>📚</span> Geräte-Bibliothek
                    </div>
                    <input type="text" class="form-input" placeholder="Suchen..." oninput="filterLibrary(this.value)" style="margin-bottom: 1rem;">
                    {library_html}
                </div>
                
                <!-- Workspace -->
                <div class="hw-workspace" id="workspace">
                    <div class="rack" id="rack-0">
                        <div class="rack-header">
                            <div class="rack-title">
                                <span>🗄️</span> Rack 0
                            </div>
                            <div>
                                <button class="btn btn-secondary btn-sm" onclick="scanDevices()">🔍 Geräte suchen</button>
                            </div>
                        </div>
                        <div class="rack-slots" id="rack-slots-0">
                            {rack_html}
                        </div>
                    </div>
                </div>
                
                <!-- Properties Panel -->
                <div class="props-panel" id="props-panel">
                    <div class="props-title">Eigenschaften</div>
                    <div id="props-content">
                        <p style="color: var(--text-muted); font-size: 0.875rem;">
                            Wählen Sie ein Gerät aus, um Eigenschaften anzuzeigen.
                        </p>
                    </div>
                </div>
            </div>
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    
    const deviceLibrary = {json.dumps([{
        "id": d.id, "name": d.name, "manufacturer": d.manufacturer,
        "type": d.type, "family": d.family, "icon": d.icon,
        "protocol": d.protocol, "default_port": d.default_port,
        "description": d.description, "rack_slots": d.rack_slots,
    } for d in DEVICE_LIBRARY])};
    
    let draggedDevice = null;
    let rackCount = 1;
    let placedDevices = [];
    
    function dragDevice(event, deviceId) {{
        draggedDevice = deviceLibrary.find(d => d.id === deviceId);
        event.dataTransfer.effectAllowed = 'copy';
    }}
    
    function toggleCategory(el) {{
        const items = el.nextElementSibling;
        items.style.display = items.style.display === 'none' ? 'block' : 'none';
        el.textContent = items.style.display === 'none' ? '▶ ' + el.textContent.substring(2) : '▼ ' + el.textContent.substring(2);
    }}
    
    function filterLibrary(query) {{
        query = query.toLowerCase();
        document.querySelectorAll('.hw-device').forEach(dev => {{
            const name = dev.querySelector('.hw-device-name').textContent.toLowerCase();
            const desc = dev.querySelector('.hw-device-desc').textContent.toLowerCase();
            dev.style.display = (name.includes(query) || desc.includes(query)) ? 'flex' : 'none';
        }});
    }}
    
    function setView(view) {{
        showToast('Ansicht: ' + view, 'success');
        // TODO: Implement view switching
    }}
    
    function addRack() {{
        rackCount++;
        showToast('Rack ' + (rackCount - 1) + ' hinzugefügt', 'success');
    }}
    
    function scanDevices() {{
        showToast('Suche nach Geräten... (Discovery)', 'success');
        // TODO: Call discovery module
    }}
    
    function saveConfiguration() {{
        showToast('Konfiguration gespeichert', 'success');
    }}
    
    // Initialize rack slots with drag & drop
    document.addEventListener('DOMContentLoaded', () => {{
        document.querySelectorAll('.rack-slot').forEach(slot => {{
            slot.addEventListener('dragover', (e) => {{
                e.preventDefault();
                slot.classList.add('drag-over');
            }});
            
            slot.addEventListener('dragleave', () => {{
                slot.classList.remove('drag-over');
            }});
            
            slot.addEventListener('drop', (e) => {{
                e.preventDefault();
                slot.classList.remove('drag-over');
                
                if (draggedDevice) {{
                    placeDevice(slot, draggedDevice);
                }}
            }});
            
            slot.addEventListener('click', () => selectSlot(slot));
        }});
    }});
    
    function placeDevice(slot, device) {{
        const slotNum = slot.dataset.slot;
        const rackId = slot.closest('.rack').id;
        
        // Check if slot is occupied
        if (slot.classList.contains('occupied')) {{
            showToast('Slot bereits belegt!', 'error');
            return;
        }}
        
        // Place device
        slot.classList.add('occupied');
        slot.innerHTML = `
            <div class="slot-number">${{slotNum}}</div>
            <div class="slot-device">${{device.icon}}</div>
            <div class="slot-name">${{device.name}}</div>
            <div class="slot-leds">
                <div class="slot-led"></div>
                <div class="slot-led"></div>
                <div class="slot-led off"></div>
            </div>
        `;
        
        // Add to placed devices
        const instanceId = 'dev-' + Date.now();
        placedDevices.push({{
            instanceId,
            deviceId: device.id,
            rack: rackId,
            slot: parseInt(slotNum),
            name: device.name,
            type: device.protocol,
        }});
        
        // Show properties
        showProperties(device, instanceId);
        
        showToast(device.name + ' platziert in Slot ' + slotNum, 'success');
    }}
    
    function selectSlot(slot) {{
        document.querySelectorAll('.rack-slot').forEach(s => s.style.outline = '');
        slot.style.outline = '2px solid var(--accent-primary)';
    }}
    
    function showProperties(device, instanceId) {{
        const panel = document.getElementById('props-content');
        panel.innerHTML = `
            <div class="prop-group">
                <div class="prop-label">Gerät</div>
                <div class="prop-value">${{device.icon}} ${{device.name}}</div>
            </div>
            <div class="prop-group">
                <div class="prop-label">Hersteller</div>
                <div class="prop-value">${{device.manufacturer}}</div>
            </div>
            <div class="prop-group">
                <div class="prop-label">Protokoll</div>
                <div class="prop-value">${{device.protocol.toUpperCase()}}</div>
            </div>
            <div class="form-group">
                <label class="form-label">Name</label>
                <input type="text" class="form-input" value="${{device.name}}_1" id="prop-name">
            </div>
            <div class="form-group">
                <label class="form-label">IP-Adresse</label>
                <input type="text" class="form-input" placeholder="192.168.1.x" id="prop-ip">
            </div>
            <div class="form-group">
                <label class="form-label">Port</label>
                <input type="number" class="form-input" value="${{device.default_port}}" id="prop-port">
            </div>
            <div class="form-group">
                <label class="form-label">Beschreibung</label>
                <textarea class="form-textarea" rows="2">${{device.description}}</textarea>
            </div>
            <button class="btn btn-primary" style="width: 100%;" onclick="saveDeviceProps('${{instanceId}}')">💾 Übernehmen</button>
            <button class="btn btn-danger" style="width: 100%; margin-top: 0.5rem;" onclick="removeDevice('${{instanceId}}')">🗑️ Entfernen</button>
        `;
    }}
    
    function saveDeviceProps(instanceId) {{
        showToast('Eigenschaften gespeichert', 'success');
    }}
    
    function removeDevice(instanceId) {{
        placedDevices = placedDevices.filter(d => d.instanceId !== instanceId);
        // Reset slots
        document.querySelectorAll('.rack-slot.occupied').forEach(slot => {{
            slot.classList.remove('occupied');
            const num = slot.dataset.slot;
            slot.innerHTML = `<div class="slot-number">${{num}}</div>`;
        }});
        showToast('Gerät entfernt', 'success');
        document.getElementById('props-content').innerHTML = '<p style="color: var(--text-muted);">Kein Gerät ausgewählt</p>';
    }}
    </script>
</body>
</html>"""


def generate_rack_html(rack_num: int, name: str, max_slots: int) -> str:
    """Generate HTML for rack slots."""
    slots = ""
    for i in range(1, max_slots + 1):
        slots += f"""
        <div class="rack-slot" data-slot="{i}" data-rack="{rack_num}">
            <div class="slot-number">{i}</div>
        </div>
        """
    return slots


# API for hardware configuration
def handle_hardware_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle hardware configuration API requests."""
    
    # GET /api/hardware/library - Get device library
    if path == "/api/hardware/library" and method == "GET":
        return 200, {
            "success": True,
            "devices": [
                {
                    "id": d.id,
                    "name": d.name,
                    "manufacturer": d.manufacturer,
                    "type": d.type,
                    "family": d.family,
                    "description": d.description,
                    "icon": d.icon,
                    "protocol": d.protocol,
                    "default_port": d.default_port,
                    "rack_slots": d.rack_slots,
                }
                for d in DEVICE_LIBRARY
            ],
        }
    
    # GET /api/hardware/racks - Get rack configuration
    if path == "/api/hardware/racks" and method == "GET":
        return 200, {
            "success": True,
            "racks": [],  # TODO: Load from project
        }
    
    return 404, {"success": False, "error": "Not found"}
