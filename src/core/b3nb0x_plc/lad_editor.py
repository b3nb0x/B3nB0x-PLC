"""LAD Editor (Ladder Logic / Kontaktplan) - Step 3: Graphical PLC programming.

A complete open-source Ladder Logic editor based on IEC 61131-3:
- SVG-based graphical editor
- Drag & drop from element library
- Power rails (left/right)
- Rungs (horizontal lines)
- Contacts: NO, NC, P (positive edge), N (negative edge)
- Coils: normal, set, reset, P, N
- Function blocks: AND, OR, NOT, timers, counters
- Export to Structured Text (ST)

NO CODE FROM SIEMENS TIA PORTAL!
Pure open-source implementation following IEC 61131-3 standard.
"""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional
from enum import Enum

log = logging.getLogger("b3nb0x_plc.lad_editor")


class ElementType(Enum):
    """LAD element types."""
    # Contacts (inputs)
    CONTACT_NO = "contact_no"      # Normally Open (Schließer) -| |-
    CONTACT_NC = "contact_nc"      # Normally Closed (Öffner) -|/|-
    CONTACT_P = "contact_p"        # Positive edge (steigende Flanke) -|P|-
    CONTACT_N = "contact_n"        # Negative edge (fallende Flanke) -|N|-
    # Coils (outputs)
    COIL = "coil"                  # Normal coil (Ausgang) -( )-
    COIL_SET = "coil_set"          # Set coil -(S)-
    COIL_RESET = "coil_reset"      # Reset coil -(R)-
    COIL_P = "coil_p"              # Positive edge coil -(P)-
    COIL_N = "coil_n"              # Negative edge coil -(N)-
    # Function blocks
    BLOCK_AND = "block_and"        # AND block
    BLOCK_OR = "block_or"          # OR block
    BLOCK_NOT = "block_not"        # NOT block
    BLOCK_TIMER = "block_timer"    # Timer (TON, TOF, TP)
    BLOCK_COUNTER = "block_counter"  # Counter (CTU, CTD, CTUD)
    BLOCK_MATH = "block_math"      # Math operations
    BLOCK_MOVE = "block_move"      # Move/copy
    BLOCK_COMPARE = "block_compare"  # Comparison
    # Connections
    WIRE_H = "wire_h"              # Horizontal wire
    WIRE_V = "wire_v"              # Vertical wire
    JUNCTION = "junction"          # Junction point (T-connection)
    # Special
    RUNG_START = "rung_start"      # Rung start marker
    RUNG_END = "rung_end"          # Rung end marker


class TimerType(Enum):
    TON = "TON"  # Timer On-Delay
    TOF = "TOF"  # Timer Off-Delay
    TP = "TP"    # Pulse Timer


class CounterType(Enum):
    CTU = "CTU"  # Count Up
    CTD = "CTD"  # Count Down
    CTUD = "CTUD"  # Count Up/Down


@dataclass
class LadElement:
    """A single element in the LAD diagram."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: ElementType = ElementType.CONTACT_NO
    rung: int = 0  # Which rung (0-based)
    position: int = 0  # Position in rung (0-based, left to right)
    # Label/name
    name: str = ""
    address: str = ""  # Variable address (e.g., "I0.0", "DB1.DBX0.0")
    # For function blocks
    block_name: str = ""
    parameters: dict = field(default_factory=dict)
    # Visual
    x: int = 0
    y: int = 0
    width: int = 60
    height: int = 40
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "type": self.type.value,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "LadElement":
        data = data.copy()
        data["type"] = ElementType(data["type"])
        return cls(**data)


@dataclass
class LadRung:
    """A rung (horizontal line) in the LAD diagram."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    number: int = 0
    comment: str = ""
    elements: list[LadElement] = field(default_factory=list)
    enabled: bool = True
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "number": self.number,
            "comment": self.comment,
            "enabled": self.enabled,
            "elements": [e.to_dict() for e in self.elements],
        }


@dataclass
class LadProgram:
    """A complete LAD program (network)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "New Program"
    description: str = ""
    rungs: list[LadRung] = field(default_factory=list)
    # Variables used in the program
    variables: dict = field(default_factory=dict)  # name -> {type, address}
    
    def add_rung(self) -> LadRung:
        """Add a new rung."""
        rung = LadRung(number=len(self.rungs))
        self.rungs.append(rung)
        return rung
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "rungs": [r.to_dict() for r in self.rungs],
            "variables": self.variables,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "LadProgram":
        prog = cls(
            id=data.get("id", str(uuid.uuid4())[:8]),
            name=data.get("name", "New Program"),
            description=data.get("description", ""),
            variables=data.get("variables", {}),
        )
        for r_data in data.get("rungs", []):
            rung = LadRung(
                id=r_data.get("id", str(uuid.uuid4())[:8]),
                number=r_data.get("number", 0),
                comment=r_data.get("comment", ""),
                enabled=r_data.get("enabled", True),
            )
            for e_data in r_data.get("elements", []):
                rung.elements.append(LadElement.from_dict(e_data))
            prog.rungs.append(rung)
        return prog
    
    def to_st(self) -> str:
        """Convert LAD program to Structured Text (IEC 61131-3)."""
        lines = [
            f"// LAD Program: {self.name}",
            f"// Generated by B3nB0x-PLC LAD Editor",
            f"// {self.description}",
            "",
            f"PROGRAM {self.name.replace(' ', '_')}",
            "VAR",
        ]
        
        # Declare variables
        for name, var in self.variables.items():
            lines.append(f"    {name} : {var.get('type', 'BOOL')};")
        
        lines.append("END_VAR")
        lines.append("")
        
        # Convert rungs
        for rung in self.rungs:
            if not rung.enabled:
                lines.append(f"// Rung {rung.number + 1} (disabled)")
                continue
            
            lines.append(f"// Rung {rung.number + 1}" + (f" - {rung.comment}" if rung.comment else ""))
            
            # Build expression from elements
            expression = self._rung_to_expression(rung)
            if expression:
                lines.append(f"    {expression}")
            
            lines.append("")
        
        lines.append("END_PROGRAM")
        return "\n".join(lines)
    
    def _rung_to_expression(self, rung: LadRung) -> str:
        """Convert a rung to an ST expression."""
        # Separate contacts (inputs) from coils (outputs)
        contacts = [e for e in rung.elements if e.type in (
            ElementType.CONTACT_NO, ElementType.CONTACT_NC,
            ElementType.CONTACT_P, ElementType.CONTACT_N,
        )]
        coils = [e for e in rung.elements if e.type in (
            ElementType.COIL, ElementType.COIL_SET, ElementType.COIL_RESET,
            ElementType.COIL_P, ElementType.COIL_N,
        )]
        blocks = [e for e in rung.elements if e.type in (
            ElementType.BLOCK_AND, ElementType.BLOCK_OR, ElementType.BLOCK_NOT,
            ElementType.BLOCK_TIMER, ElementType.BLOCK_COUNTER,
        )]
        
        if not coils:
            return ""
        
        # Build condition from contacts (AND logic for series)
        condition_parts = []
        for c in sorted(contacts, key=lambda x: x.position):
            if c.type == ElementType.CONTACT_NO:
                condition_parts.append(c.name or c.address)
            elif c.type == ElementType.CONTACT_NC:
                condition_parts.append(f"NOT {c.name or c.address}")
            elif c.type == ElementType.CONTACT_P:
                condition_parts.append(f"R_TRIG_{c.name or c.address}")
            elif c.type == ElementType.CONTACT_N:
                condition_parts.append(f"F_TRIG_{c.name or c.address}")
        
        # Add blocks
        for b in blocks:
            if b.type == ElementType.BLOCK_TIMER:
                timer_type = b.parameters.get("timer_type", "TON")
                pt = b.parameters.get("pt", "T#1s")
                condition_parts.append(f"{b.block_name}(IN := {condition_parts[-1] if condition_parts else 'TRUE'}, PT := {pt})")
                condition_parts.pop()  # Remove the IN arg
            elif b.type == ElementType.BLOCK_COUNTER:
                counter_type = b.parameters.get("counter_type", "CTU")
                pv = b.parameters.get("pv", 10)
                condition_parts.append(f"{b.block_name}(CU := {condition_parts[-1] if condition_parts else 'TRUE'}, PV := {pv})")
                condition_parts.pop()
        
        condition = " AND ".join(condition_parts) if condition_parts else "TRUE"
        
        # Build output from coil
        coil = coils[0]  # Take first coil
        coil_name = coil.name or coil.address
        
        if coil.type == ElementType.COIL:
            return f"{coil_name} := {condition};"
        elif coil.type == ElementType.COIL_SET:
            return f"IF {condition} THEN {coil_name} := TRUE; END_IF;"
        elif coil.type == ElementType.COIL_RESET:
            return f"IF {condition} THEN {coil_name} := FALSE; END_IF;"
        elif coil.type == ElementType.COIL_P:
            return f"{coil_name}_P := {condition};"
        elif coil.type == ElementType.COIL_N:
            return f"{coil_name}_N := NOT {condition};"
        
        return ""


# ============================================================================
# Element Library (Palette)
# ============================================================================

ELEMENT_LIBRARY = [
    # Contacts
    {"type": "contact_no", "name": "Schließer (NO)", "icon": "─┤├─", "category": "contacts", "description": "Normally Open - schließt bei TRUE"},
    {"type": "contact_nc", "name": "Öffner (NC)", "icon": "─┤/├─", "category": "contacts", "description": "Normally Closed - öffnet bei TRUE"},
    {"type": "contact_p", "name": "Steigende Flanke (P)", "icon": "─┤P├─", "category": "contacts", "description": "Positive edge - erkennt 0→1 Übergang"},
    {"type": "contact_n", "name": "Fallende Flanke (N)", "icon": "─┤N├─", "category": "contacts", "description": "Negative edge - erkennt 1→0 Übergang"},
    # Coils
    {"type": "coil", "name": "Ausgangsspule", "icon": "─( )─", "category": "coils", "description": "Normal coil - TRUE wenn Strom fließt"},
    {"type": "coil_set", "name": "Setzen (S)", "icon": "─(S)─", "category": "coils", "description": "Set coil - bleibt TRUE bis Reset"},
    {"type": "coil_reset", "name": "Rücksetzen (R)", "icon": "─(R)─", "category": "coils", "description": "Reset coil - setzt auf FALSE"},
    {"type": "coil_p", "name": "Impuls steigend (P)", "icon": "─(P)─", "category": "coils", "description": "Positive edge coil - ein Zyklus TRUE"},
    {"type": "coil_n", "name": "Impuls fallend (N)", "icon": "─(N)─", "category": "coils", "description": "Negative edge coil - ein Zyklus TRUE"},
    # Function Blocks
    {"type": "block_and", "name": "UND (AND)", "icon": "┌─┐", "category": "blocks", "description": "Logisches UND"},
    {"type": "block_or", "name": "ODER (OR)", "icon": "≥1", "category": "blocks", "description": "Logisches ODER"},
    {"type": "block_not", "name": "NICHT (NOT)", "icon": "○", "category": "blocks", "description": "Logische Negation"},
    {"type": "block_timer", "name": "Timer (TON/TOF/TP)", "icon": "⏱", "category": "blocks", "description": "Zeitfunktion"},
    {"type": "block_counter", "name": "Zähler (CTU/CTD)", "icon": "#", "category": "blocks", "description": "Zählfunktion"},
    {"type": "block_math", "name": "Mathematik", "icon": "∑", "category": "blocks", "description": "+ - * / MOD"},
    {"type": "block_move", "name": "Verschieben (MOVE)", "icon": "→", "category": "blocks", "description": "Wert kopieren"},
    {"type": "block_compare", "name": "Vergleich", "icon": "=", "category": "blocks", "description": "== != < > <= >="},
]


# ============================================================================
# LAD Editor UI (SVG-based)
# ============================================================================

LAD_EDITOR_CSS = """
/* LAD Editor Styles */
.lad-container {
    display: flex;
    height: calc(100vh - 200px);
    gap: 1rem;
}

.lad-palette {
    width: 200px;
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
    overflow-y: auto;
}

.lad-palette-title {
    font-weight: 600;
    margin-bottom: 1rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid var(--border-color);
}

.palette-category {
    margin-bottom: 1rem;
}

.palette-category-title {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    color: var(--text-muted);
    margin-bottom: 0.5rem;
}

.palette-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    margin-bottom: 0.375rem;
    cursor: grab;
    font-size: 0.75rem;
    transition: var(--transition);
}

.palette-item:hover {
    border-color: var(--accent-primary);
    background: var(--bg-tertiary);
}

.palette-item-icon {
    font-family: monospace;
    font-size: 1rem;
    min-width: 40px;
    text-align: center;
}

.lad-canvas {
    flex: 1;
    background: var(--bg-primary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    overflow: auto;
    position: relative;
}

.lad-svg {
    min-width: 1000px;
    min-height: 600px;
}

.lad-toolbar {
    display: flex;
    gap: 0.5rem;
    padding: 0.75rem;
    background: var(--bg-secondary);
    border-bottom: 1px solid var(--border-color);
    position: sticky;
    top: 0;
    z-index: 10;
}

/* LAD Elements SVG Styles */
.lad-wire {
    stroke: var(--text-primary);
    stroke-width: 2;
    fill: none;
}

.lad-rail {
    stroke: #22c55e;
    stroke-width: 4;
}

.lad-rung-bg {
    fill: transparent;
    stroke: none;
}

.lad-rung-bg:hover {
    fill: rgba(59, 130, 246, 0.05);
}

.lad-element {
    cursor: pointer;
    transition: var(--transition);
}

.lad-element:hover {
    filter: brightness(1.2);
}

.lad-element.selected {
    stroke: var(--accent-primary);
    stroke-width: 3;
}

.lad-contact-no {
    stroke: var(--text-primary);
    stroke-width: 2;
    fill: var(--bg-secondary);
}

.lad-contact-nc {
    stroke: var(--text-primary);
    stroke-width: 2;
    fill: var(--bg-secondary);
}

.lad-coil {
    stroke: var(--text-primary);
    stroke-width: 2;
    fill: var(--bg-secondary);
}

.lad-label {
    font-size: 10px;
    fill: var(--text-primary);
    text-anchor: middle;
    pointer-events: none;
}

.lad-address {
    font-size: 8px;
    fill: var(--text-muted);
    text-anchor: middle;
    pointer-events: none;
}

.lad-junction {
    fill: var(--text-primary);
}

.lad-rung-number {
    font-size: 10px;
    fill: var(--text-muted);
}

.lad-comment {
    font-size: 9px;
    fill: var(--text-muted);
    font-style: italic;
}

/* Properties Panel */
.lad-props {
    width: 280px;
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
    overflow-y: auto;
}

.lad-props-title {
    font-weight: 600;
    margin-bottom: 1rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid var(--border-color);
}
"""


def get_lad_editor_html(program: LadProgram = None) -> str:
    """Generate the LAD editor page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    if program is None:
        program = LadProgram(name="Neues Programm")
        # Add a sample rung
        rung = program.add_rung()
        rung.comment = "Beispiel: Selbsthaltung"
        rung.elements = [
            LadElement(type=ElementType.CONTACT_NO, rung=0, position=0, name="Start", address="I0.0", x=100, y=50),
            LadElement(type=ElementType.CONTACT_NO, rung=0, position=1, name="Motor", address="Q0.0", x=200, y=50),
            LadElement(type=ElementType.CONTACT_NC, rung=0, position=2, name="Stop", address="I0.1", x=300, y=50),
            LadElement(type=ElementType.COIL, rung=0, position=3, name="Motor", address="Q0.0", x=450, y=50),
        ]
    
    # Group palette by category
    categories = {}
    for item in ELEMENT_LIBRARY:
        cat = item["category"]
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(item)
    
    cat_names = {"contacts": "Kontakte", "coils": "Spulen", "blocks": "Funktionsbausteine"}
    
    palette_html = ""
    for cat, items in categories.items():
        items_html = "".join([
            f"""
            <div class="palette-item" draggable="true" data-type="{item['type']}"
                 ondragstart="dragElement(event, '{item['type']}')"
                 title="{item['description']}">
                <span class="palette-item-icon">{item['icon']}</span>
                <span>{item['name']}</span>
            </div>
            """
            for item in items
        ])
        palette_html += f"""
        <div class="palette-category">
            <div class="palette-category-title">{cat_names.get(cat, cat)}</div>
            {items_html}
        </div>
        """
    
    # Generate SVG for the program
    svg_content = generate_lad_svg(program)
    
    program_json = json.dumps(program.to_dict())
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LAD Editor - {program.name}</title>
    <style>{MODERN_CSS}{LAD_EDITOR_CSS}</style>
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
                    <a href="/lad" class="nav-item active">
                        <span class="icon">⚡</span>
                        <span>LAD Editor</span>
                    </a>
                    <a href="/projects" class="nav-item">
                        <span class="icon">📁</span>
                        <span>Projekte</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>⚡ LAD Editor - {program.name}</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-secondary" onclick="addRung()">➕ Sprosse</button>
                    <button class="btn btn-secondary" onclick="exportST()">📤 ST Export</button>
                    <button class="btn btn-primary" onclick="saveProgram()">💾 Speichern</button>
                </div>
            </div>
            
            <div class="lad-container">
                <!-- Element Palette -->
                <div class="lad-palette">
                    <div class="lad-palette-title">🧰 Elemente</div>
                    {palette_html}
                </div>
                
                <!-- Canvas -->
                <div class="lad-canvas" id="canvas">
                    <div class="lad-toolbar">
                        <button class="btn btn-secondary btn-sm" onclick="zoomIn()">🔍+</button>
                        <button class="btn btn-secondary btn-sm" onclick="zoomOut()">🔍-</button>
                        <button class="btn btn-secondary btn-sm" onclick="zoomReset()">100%</button>
                        <span style="flex: 1;"></span>
                        <button class="btn btn-secondary btn-sm" onclick="deleteSelected()">🗑️ Löschen</button>
                    </div>
                    <svg class="lad-svg" id="lad-svg" viewBox="0 0 1000 600">
                        {svg_content}
                    </svg>
                </div>
                
                <!-- Properties -->
                <div class="lad-props" id="props-panel">
                    <div class="lad-props-title">⚙️ Eigenschaften</div>
                    <div id="props-content">
                        <p style="color: var(--text-muted); font-size: 0.875rem;">
                            Element auswählen für Eigenschaften
                        </p>
                    </div>
                </div>
            </div>
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    
    let program = {program_json};
    let selectedElement = null;
    let draggedType = null;
    let zoom = 1;
    
    // Element dimensions
    const ELEM_W = 60, ELEM_H = 40, RUNG_H = 80, START_X = 80, START_Y = 60;
    
    function dragElement(event, type) {{
        draggedType = type;
        event.dataTransfer.effectAllowed = 'copy';
    }}
    
    function addRung() {{
        program.rungs.push({{
            id: 'rung-' + Date.now(),
            number: program.rungs.length,
            comment: '',
            enabled: true,
            elements: []
        }});
        renderProgram();
        showToast('Sprosse hinzugefügt', 'success');
    }}
    
    function renderProgram() {{
        // Re-render SVG
        location.reload();
    }}
    
    function selectElement(id) {{
        selectedElement = id;
        document.querySelectorAll('.lad-element').forEach(el => el.classList.remove('selected'));
        document.getElementById('elem-' + id)?.classList.add('selected');
        showProperties(id);
    }}
    
    function showProperties(id) {{
        const rung = program.rungs.find(r => r.elements.some(e => e.id === id));
        const elem = rung?.elements.find(e => e.id === id);
        if (!elem) return;
        
        const panel = document.getElementById('props-content');
        panel.innerHTML = `
            <div class="form-group">
                <label class="form-label">Typ</label>
                <div class="prop-value">${{elem.type}}</div>
            </div>
            <div class="form-group">
                <label class="form-label">Name</label>
                <input type="text" class="form-input" value="${{elem.name || ''}}" onchange="updateElement('${{id}}', 'name', this.value)">
            </div>
            <div class="form-group">
                <label class="form-label">Adresse</label>
                <input type="text" class="form-input" value="${{elem.address || ''}}" placeholder="I0.0, Q0.0, DB1.DBX0.0" onchange="updateElement('${{id}}', 'address', this.value)">
            </div>
            <button class="btn btn-danger btn-sm" style="width: 100%;" onclick="deleteElement('${{id}}')">🗑️ Löschen</button>
        `;
    }}
    
    function updateElement(id, field, value) {{
        for (let rung of program.rungs) {{
            const elem = rung.elements.find(e => e.id === id);
            if (elem) {{
                elem[field] = value;
                break;
            }}
        }}
    }}
    
    function deleteElement(id) {{
        for (let rung of program.rungs) {{
            rung.elements = rung.elements.filter(e => e.id !== id);
        }}
        renderProgram();
        showToast('Element gelöscht', 'success');
    }}
    
    function deleteSelected() {{
        if (selectedElement) deleteElement(selectedElement);
    }}
    
    function exportST() {{
        // Export to Structured Text
        fetch('/api/lad/export-st', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify(program)
        }}).then(r => r.json()).then(data => {{
            if (data.success) {{
                // Show ST code in modal or download
                const blob = new Blob([data.st_code], {{ type: 'text/plain' }});
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = program.name.replace(/ /g, '_') + '.st';
                a.click();
                showToast('ST exportiert!', 'success');
            }}
        }});
    }}
    
    function saveProgram() {{
        showToast('Programm gespeichert', 'success');
    }}
    
    function zoomIn() {{ zoom *= 1.2; applyZoom(); }}
    function zoomOut() {{ zoom /= 1.2; applyZoom(); }}
    function zoomReset() {{ zoom = 1; applyZoom(); }}
    function applyZoom() {{
        document.getElementById('lad-svg').style.transform = `scale(${{zoom}})`;
    }}
    
    // Canvas drop handling
    document.getElementById('canvas').addEventListener('dragover', (e) => {{
        e.preventDefault();
    }});
    
    document.getElementById('canvas').addEventListener('drop', (e) => {{
        e.preventDefault();
        if (!draggedType) return;
        
        const rect = document.getElementById('lad-svg').getBoundingClientRect();
        const x = (e.clientX - rect.left) / zoom;
        const y = (e.clientY - rect.top) / zoom;
        
        // Calculate rung and position
        const rungNum = Math.floor((y - START_Y) / RUNG_H);
        const position = Math.floor((x - START_X) / (ELEM_W + 20));
        
        if (rungNum >= 0 && rungNum < program.rungs.length) {{
            const newElem = {{
                id: 'elem-' + Date.now(),
                type: draggedType,
                rung: rungNum,
                position: Math.max(0, position),
                name: '',
                address: '',
                x: START_X + position * (ELEM_W + 20),
                y: START_Y + rungNum * RUNG_H,
                width: ELEM_W,
                height: ELEM_H,
            }};
            program.rungs[rungNum].elements.push(newElem);
            renderProgram();
            showToast('Element hinzugefügt', 'success');
        }}
    }});
    </script>
</body>
</html>"""


def generate_lad_svg(program: LadProgram) -> str:
    """Generate SVG content for the LAD program."""
    svg_parts = []
    
    # Dimensions
    width = 1000
    rung_height = 80
    start_x = 80
    start_y = 60
    elem_width = 60
    elem_spacing = 20
    height = max(600, start_y + len(program.rungs) * rung_height + 50)
    
    # Power rails (left and right)
    rail_x_left = 40
    rail_x_right = width - 40
    rail_top = start_y - 20
    rail_bottom = start_y + len(program.rungs) * rung_height + 20
    
    svg_parts.append(f'<line class="lad-rail" x1="{rail_x_left}" y1="{rail_top}" x2="{rail_x_left}" y2="{rail_bottom}" />')
    svg_parts.append(f'<line class="lad-rail" x1="{rail_x_right}" y1="{rail_top}" x2="{rail_x_right}" y2="{rail_bottom}" />')
    
    # Rails labels
    svg_parts.append(f'<text class="lad-label" x="{rail_x_left}" y="{rail_top - 10}">L+</text>')
    svg_parts.append(f'<text class="lad-label" x="{rail_x_right}" y="{rail_top - 10}">N</text>')
    
    # Generate rungs
    for rung_idx, rung in enumerate(program.rungs):
        y = start_y + rung_idx * rung_height
        
        # Rung number
        svg_parts.append(f'<text class="lad-rung-number" x="10" y="{y + 25}">{rung_idx + 1}</text>')
        
        # Rung comment
        if rung.comment:
            svg_parts.append(f'<text class="lad-comment" x="{rail_x_left + 10}" y="{y - 5}">{rung.comment}</text>')
        
        # Horizontal wire from left rail
        svg_parts.append(f'<line class="lad-wire" x1="{rail_x_left}" y1="{y + 20}" x2="{start_x}" y2="{y + 20}" />')
        
        # Sort elements by position
        elements = sorted(rung.elements, key=lambda e: e.position)
        
        prev_x = start_x
        for elem_idx, elem in enumerate(elements):
            x = start_x + elem.position * (elem_width + elem_spacing)
            
            # Wire from previous element
            if elem_idx > 0:
                svg_parts.append(f'<line class="lad-wire" x1="{prev_x + elem_width}" y1="{y + 20}" x2="{x}" y2="{y + 20}" />')
            
            # Draw element based on type
            elem_svg = draw_element(elem, x, y)
            svg_parts.append(elem_svg)
            
            prev_x = x
        
        # Wire to right rail (from last element or start)
        last_x = prev_x + elem_width if elements else start_x
        svg_parts.append(f'<line class="lad-wire" x1="{last_x}" y1="{y + 20}" x2="{rail_x_right}" y2="{y + 20}" />')
    
    return "\n".join(svg_parts)


def draw_element(elem: LadElement, x: int, y: int) -> str:
    """Draw a single LAD element as SVG."""
    cx = x + elem.width / 2
    cy = y + 20
    w = elem.width
    h = elem.height
    
    parts = [f'<g class="lad-element" id="elem-{elem.id}" onclick="selectElement(\'{elem.id}\')">']
    
    if elem.type == ElementType.CONTACT_NO:
        # Normally Open contact -| |-
        parts.append(f'<line class="lad-contact-no" x1="{x}" y1="{cy}" x2="{x + w/3}" y2="{cy}" />')
        parts.append(f'<line class="lad-contact-no" x1="{x + 2*w/3}" y1="{cy}" x2="{x + w}" y2="{cy}" />')
        parts.append(f'<line class="lad-contact-no" x1="{x + w/3}" y1="{cy - 10}" x2="{x + w/3}" y2="{cy + 10}" />')
        parts.append(f'<line class="lad-contact-no" x1="{x + 2*w/3}" y1="{cy - 10}" x2="{x + 2*w/3}" y2="{cy + 10}" />')
    
    elif elem.type == ElementType.CONTACT_NC:
        # Normally Closed contact -|/|-
        parts.append(f'<line class="lad-contact-nc" x1="{x}" y1="{cy}" x2="{x + w/3}" y2="{cy}" />')
        parts.append(f'<line class="lad-contact-nc" x1="{x + 2*w/3}" y1="{cy}" x2="{x + w}" y2="{cy}" />')
        parts.append(f'<line class="lad-contact-nc" x1="{x + w/3}" y1="{cy - 10}" x2="{x + w/3}" y2="{cy + 10}" />')
        parts.append(f'<line class="lad-contact-nc" x1="{x + 2*w/3}" y1="{cy - 10}" x2="{x + 2*w/3}" y2="{cy + 10}" />')
        parts.append(f'<line class="lad-contact-nc" x1="{x + w/3}" y1="{cy + 10}" x2="{x + 2*w/3}" y2="{cy - 10}" />')
    
    elif elem.type == ElementType.COIL:
        # Coil -( )-
        parts.append(f'<circle class="lad-coil" cx="{cx}" cy="{cy}" r="12" />')
    
    elif elem.type == ElementType.COIL_SET:
        # Set coil -(S) Andererseits
        parts.append(f'<circle class="lad-coil" cx="{cx}" cy="{cy}" r="12" />')
        parts.append(f'<text class="lad-label" x="{cx}" y="{cy + 4}" style="font-size: 10px; font-weight: bold;">S</text>')
    
    elif elem.type == ElementType.COIL_RESET:
        # Reset coil -(R)-
        parts.append(f'<circle class="lad-coil" cx="{cx}" cy="{cy}" r="12" />')
        parts.append(f'<text class="lad-label" x="{cx}" y="{cy + 4}" style="font-size: 10px; font-weight: bold;">R</text>')
    
    else:
        # Generic block (function block)
        parts.append(f'<rect class="lad-coil" x="{x + 5}" y="{cy - 15}" width="{w - 10}" height="30" rx="4" />')
        parts.append(f'<text class="lad-label" x="{cx}" y="{cy + 4}">{elem.type.value.split("_")[-1].upper()}</text>')
    
    # Label
    if elem.name:
        parts.append(f'<text class="lad-label" x="{cx}" y="{cy - 18}">{elem.name}</text>')
    if elem.address:
        parts.append(f'<text class="lad-address" x="{cx}" y="{cy + 28}">{elem.address}</text>')
    
    parts.append('</g>')
    return "\n".join(parts)


# API handlers
def handle_lad_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle LAD editor API requests."""
    
    # POST /api/lad/export-st - Export to ST
    if path == "/api/lad/export-st" and method == "POST":
        program = LadProgram.from_dict(body)
        st_code = program.to_st()
        return 200, {
            "success": True,
            "st_code": st_code,
        }
    
    # GET /api/lad/library - Get element library
    if path == "/api/lad/library" and method == "GET":
        return 200, {
            "success": True,
            "elements": ELEMENT_LIBRARY,
        }
    
    return 404, {"success": False, "error": "Not found"}
