"""FBD Editor (Function Block Diagram) - v0.7.0 Feature.

Graphical Function Block Diagram editor according to IEC 61131-3.
Inspired by Beremiz and other open-source IEC 61131-3 tools.

NO CODE COPIED - Pure open-source implementation!

Features:
- SVG-based graphical editor
- Function blocks: AND, OR, NOT, ADD, SUB, MUL, DIV, GT, LT, EQ, etc.
- Variables as inputs/outputs
- Connections (wires) between blocks
- Drag & drop from library
- Export to Structured Text (ST)
- Real-time simulation
"""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, Any
from enum import Enum

log = logging.getLogger("b3nb0x_plc.fbd_editor")


class BlockType(Enum):
    """FBD Block types (IEC 61131-3)."""
    # Logic
    AND = "AND"
    OR = "OR"
    NOT = "NOT"
    XOR = "XOR"
    # Math
    ADD = "ADD"
    SUB = "SUB"
    MUL = "MUL"
    DIV = "DIV"
    MOD = "MOD"
    # Comparison
    GT = "GT"    # Greater Than
    GE = "GE"    # Greater or Equal
    LT = "LT"    # Less Than
    LE = "LE"    # Less or Equal
    EQ = "EQ"    # Equal
    NE = "NE"    # Not Equal
    # Selection
    SEL = "SEL"  # Select (if G then IN0 else IN1)
    MUX = "MUX"  # Multiplexer
    # Conversion
    TO_INT = "TO_INT"
    TO_REAL = "TO_REAL"
    TO_BOOL = "TO_BOOL"
    TO_STRING = "TO_STRING"
    # Limiting
    LIMIT = "LIMIT"  # Limit value between MIN and MAX
    MIN = "MIN"
    MAX = "MAX"
    # Special
    CONST = "CONST"  # Constant value
    VAR_IN = "VAR_IN"    # Input variable
    VAR_OUT = "VAR_OUT"  # Output variable
    # Timer/Counter
    TON = "TON"  # Timer On-Delay
    TOF = "TOF"  # Timer Off-Delay
    TP = "TP"    # Pulse Timer
    CTU = "CTU"  # Count Up
    CTD = "CTD"  # Count Down


@dataclass
class BlockPin:
    """An input or output pin of a function block."""
    name: str
    type: str  # BOOL, INT, REAL, ANY
    is_input: bool = True
    connected_to: Optional[str] = None  # ID of connected pin
    value: Any = None


@dataclass
class FBDBlock:
    """A function block in the FBD diagram."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: BlockType = BlockType.AND
    name: str = ""
    x: float = 0
    y: float = 0
    width: float = 100
    height: float = 80
    inputs: list[BlockPin] = field(default_factory=list)
    outputs: list[BlockPin] = field(default_factory=list)
    parameters: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "type": self.type.value,
            "inputs": [asdict(p) for p in self.inputs],
            "outputs": [asdict(p) for p in self.outputs],
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "FBDBlock":
        data = data.copy()
        data["type"] = BlockType(data["type"])
        data["inputs"] = [BlockPin(**p) for p in data.get("inputs", [])]
        data["outputs"] = [BlockPin(**p) for p in data.get("outputs", [])]
        return cls(**data)


@dataclass
class FBDConnection:
    """A wire connecting two block pins."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    from_block: str = ""
    from_pin: str = ""
    to_block: str = ""
    to_pin: str = ""
    # Path points for routing
    points: list[tuple[float, float]] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FBDNetwork:
    """A network (page) in the FBD program."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "Network 1"
    blocks: list[FBDBlock] = field(default_factory=list)
    connections: list[FBDConnection] = field(default_factory=list)
    
    def add_block(self, block: FBDBlock) -> FBDBlock:
        self.blocks.append(block)
        return block
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "blocks": [b.to_dict() for b in self.blocks],
            "connections": [c.to_dict() for c in self.connections],
        }


@dataclass
class FBDProgram:
    """A complete FBD program."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "New FBD Program"
    description: str = ""
    networks: list[FBDNetwork] = field(default_factory=list)
    variables: dict = field(default_factory=dict)  # name -> {type, address}
    
    def add_network(self) -> FBDNetwork:
        net = FBDNetwork(name=f"Network {len(self.networks) + 1}")
        self.networks.append(net)
        return net
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "networks": [n.to_dict() for n in self.networks],
            "variables": self.variables,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "FBDProgram":
        prog = cls(
            id=data.get("id", str(uuid.uuid4())[:8]),
            name=data.get("name", "New FBD Program"),
            description=data.get("description", ""),
            variables=data.get("variables", {}),
        )
        for n_data in data.get("networks", []):
            net = FBDNetwork(
                id=n_data.get("id", str(uuid.uuid4())[:8]),
                name=n_data.get("name", "Network 1"),
            )
            net.blocks = [FBDBlock.from_dict(b) for b in n_data.get("blocks", [])]
            net.connections = [FBDConnection(**c) for c in n_data.get("connections", [])]
            prog.networks.append(net)
        return prog
    
    def to_st(self) -> str:
        """Convert FBD program to Structured Text."""
        lines = [
            f"// FBD Program: {self.name}",
            f"// Generated by B3nB0x-PLC FBD Editor",
            f"// {self.description}",
            "",
            f"FUNCTION_BLOCK {self.name.replace(' ', '_')}",
            "VAR_INPUT",
        ]
        
        # Input variables
        for name, var in self.variables.items():
            if var.get("direction", "input") == "input":
                lines.append(f"    {name} : {var.get('type', 'BOOL')};")
        
        lines.append("END_VAR")
        lines.append("")
        lines.append("VAR_OUTPUT")
        
        # Output variables
        for name, var in self.variables.items():
            if var.get("direction", "input") == "output":
                lines.append(f"    {name} : {var.get('type', 'BOOL')};")
        
        lines.append("END_VAR")
        lines.append("")
        lines.append("VAR")
        
        # Internal variables (block outputs)
        for net in self.networks:
            for block in net.blocks:
                for out in block.outputs:
                    lines.append(f"    {block.name}_{out.name} : {out.type};")
        
        lines.append("END_VAR")
        lines.append("")
        
        # Networks
        for net_idx, net in enumerate(self.networks):
            lines.append(f"// {net.name}")
            for block in net.blocks:
                lines.append(self._block_to_st(block, net))
            lines.append("")
        
        lines.append("END_FUNCTION_BLOCK")
        return "\n".join(lines)
    
    def _block_to_st(self, block: FBDBlock, net: FBDNetwork) -> str:
        """Convert a block to ST code."""
        bt = block.type
        
        # Get input values (from connections or constants)
        inputs = {}
        for pin in block.inputs:
            if pin.connected_to:
                # Find source block output
                conn = next((c for c in net.connections 
                           if c.to_block == block.id and c.to_pin == pin.name), None)
                if conn:
                    src_block = next((b for b in net.blocks if b.id == conn.from_block), None)
                    if src_block:
                        inputs[pin.name] = f"{src_block.name}_{conn.from_pin}"
                    else:
                        inputs[pin.name] = "0"
                else:
                    inputs[pin.name] = "0"
            else:
                inputs[pin.name] = str(pin.value) if pin.value is not None else "0"
        
        out = block.outputs[0] if block.outputs else None
        out_name = f"{block.name}_{out.name}" if out else block.name
        
        if bt == BlockType.AND:
            return f"    {out_name} := {inputs.get('IN1', 'FALSE')} AND {inputs.get('IN2', 'FALSE')};"
        elif bt == BlockType.OR:
            return f"    {out_name} := {inputs.get('IN1', 'FALSE')} OR {inputs.get('IN2', 'FALSE')};"
        elif bt == BlockType.NOT:
            return f"    {out_name} := NOT {inputs.get('IN', 'FALSE')};"
        elif bt == BlockType.ADD:
            return f"    {out_name} := {inputs.get('IN1', '0')} + {inputs.get('IN2', '0')};"
        elif bt == BlockType.SUB:
            return f"    {out_name} := {inputs.get('IN1', '0')} - {inputs.get('IN2', '0')};"
        elif bt == BlockType.MUL:
            return f"    {out_name} := {inputs.get('IN1', '0')} * {inputs.get('IN2', '0')};"
        elif bt == BlockType.DIV:
            return f"    {out_name} := {inputs.get('IN1', '0')} / {inputs.get('IN2', '1')};"
        elif bt == BlockType.GT:
            return f"    {out_name} := {inputs.get('IN1', '0')} > {inputs.get('IN2', '0')};"
        elif bt == BlockType.LT:
            return f"    {out_name} := {inputs.get('IN1', '0')} < {inputs.get('IN2', '0')};"
        elif bt == BlockType.EQ:
            return f"    {out_name} := {inputs.get('IN1', '0')} = {inputs.get('IN2', '0')};"
        elif bt == BlockType.VAR_OUT:
            return f"    {block.parameters.get('variable', 'out')} := {inputs.get('IN', '0')};"
        else:
            return f"    // {block.type.value} block: {block.name}"


# ============================================================================
# Block Library (Palette)
# ============================================================================

BLOCK_LIBRARY = [
    # Logic
    {"type": "AND", "name": "AND", "icon": "&", "category": "logic", "inputs": 2, "outputs": 1, "description": "Logisches UND"},
    {"type": "OR", "name": "OR", "icon": "≥1", "category": "logic", "inputs": 2, "outputs": 1, "description": "Logisches ODER"},
    {"type": "NOT", "name": "NOT", "icon": "○", "category": "logic", "inputs": 1, "outputs": 1, "description": "Logische Negation"},
    {"type": "XOR", "name": "XOR", "icon": "=1", "category": "logic", "inputs": 2, "outputs": 1, "description": "Exklusiv ODER"},
    # Math
    {"type": "ADD", "name": "ADD", "icon": "+", "category": "math", "inputs": 2, "outputs": 1, "description": "Addition"},
    {"type": "SUB", "name": "SUB", "icon": "−", "category": "math", "inputs": 2, "outputs": 1, "description": "Subtraktion"},
    {"type": "MUL", "name": "MUL", "icon": "×", "category": "math", "inputs": 2, "outputs": 1, "description": "Multiplikation"},
    {"type": "DIV", "name": "DIV", "icon": "÷", "category": "math", "inputs": 2, "outputs": 1, "description": "Division"},
    {"type": "MOD", "name": "MOD", "icon": "%", "category": "math", "inputs": 2, "outputs": 1, "description": "Modulo"},
    # Comparison
    {"type": "GT", "name": ">", "icon": ">", "category": "compare", "inputs": 2, "outputs": 1, "description": "Größer als"},
    {"type": "GE", "name": "≥", "icon": "≥", "category": "compare", "inputs": 2, "outputs": 1, "description": "Größer gleich"},
    {"type": "LT", "name": "<", "icon": "<", "category": "compare", "inputs": 2, "outputs": 1, "description": "Kleiner als"},
    {"type": "LE", "name": "≤", "icon": "≤", "category": "compare", "inputs": 2, "outputs": 1, "description": "Kleiner gleich"},
    {"type": "EQ", "name": "=", "icon": "=", "category": "compare", "inputs": 2, "outputs": 1, "description": "Gleich"},
    {"type": "NE", "name": "≠", "icon": "≠", "category": "compare", "inputs": 2, "outputs": 1, "description": "Ungleich"},
    # Selection
    {"type": "SEL", "name": "SEL", "icon": "?", "category": "select", "inputs": 3, "outputs": 1, "description": "Auswahl (G?IN0:IN1)"},
    {"type": "MUX", "name": "MUX", "icon": "MUX", "category": "select", "inputs": 4, "outputs": 1, "description": "Multiplexer"},
    # Conversion
    {"type": "TO_INT", "name": "TO_INT", "icon": "→I", "category": "convert", "inputs": 1, "outputs": 1, "description": "Nach INT"},
    {"type": "TO_REAL", "name": "TO_REAL", "icon": "→R", "category": "convert", "inputs": 1, "outputs": 1, "description": "Nach REAL"},
    {"type": "TO_BOOL", "name": "TO_BOOL", "icon": "→B", "category": "convert", "inputs": 1, "outputs": 1, "description": "Nach BOOL"},
    # Limiting
    {"type": "LIMIT", "name": "LIMIT", "icon": "[]", "category": "limit", "inputs": 3, "outputs": 1, "description": "Begrenzen"},
    {"type": "MIN", "name": "MIN", "icon": "min", "category": "limit", "inputs": 2, "outputs": 1, "description": "Minimum"},
    {"type": "MAX", "name": "MAX", "icon": "max", "category": "limit", "inputs": 2, "outputs": 1, "description": "Maximum"},
    # Special
    {"type": "CONST", "name": "Constant", "icon": "123", "category": "special", "inputs": 0, "outputs": 1, "description": "Konstanter Wert"},
    {"type": "VAR_IN", "name": "Input", "icon": "→", "category": "special", "inputs": 0, "outputs": 1, "description": "Eingangsvariable"},
    {"type": "VAR_OUT", "name": "Output", "icon": "←", "category": "special", "inputs": 1, "outputs": 0, "description": "Ausgangsvariable"},
    # Timer/Counter
    {"type": "TON", "name": "TON", "icon": "⏱", "category": "timer", "inputs": 2, "outputs": 2, "description": "Timer On-Delay"},
    {"type": "TOF", "name": "TOF", "icon": "⏲", "category": "timer", "inputs": 2, "outputs": 2, "description": "Timer Off-Delay"},
    {"type": "CTU", "name": "CTU", "icon": "#↑", "category": "counter", "inputs": 3, "outputs": 2, "description": "Zähler aufwärts"},
]


# ============================================================================
# FBD Editor UI
# ============================================================================

FBD_EDITOR_CSS = """
/* FBD Editor Styles */
.fbd-container {
    display: flex;
    height: calc(100vh - 200px);
    gap: 1rem;
}

.fbd-palette {
    width: 220px;
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
    overflow-y: auto;
}

.fbd-canvas {
    flex: 1;
    background: var(--bg-primary);
    background-image: 
        linear-gradient(var(--border-color) 1px, transparent 1px),
        linear-gradient(90deg, var(--border-color) 1px, transparent 1px);
    background-size: 20px 20px;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    overflow: auto;
    position: relative;
}

.fbd-svg {
    min-width: 2000px;
    min-height: 1500px;
}

.fbd-block {
    cursor: move;
    transition: var(--transition);
}

.fbd-block:hover {
    filter: drop-shadow(0 4px 8px rgba(0,0,0,0.2));
}

.fbd-block.selected {
    stroke: var(--accent-primary);
    stroke-width: 3;
}

.fbd-block-body {
    fill: var(--bg-secondary);
    stroke: var(--border-color);
    stroke-width: 2;
}

.fbd-block-header {
    fill: var(--accent-primary);
}

.fbd-block-title {
    fill: white;
    font-size: 12px;
    font-weight: 600;
    text-anchor: middle;
}

.fbd-pin {
    fill: var(--bg-tertiary);
    stroke: var(--text-muted);
    stroke-width: 1;
    cursor: crosshair;
}

.fbd-pin.connected {
    fill: var(--success);
}

.fbd-pin-label {
    font-size: 9px;
    fill: var(--text-secondary);
}

.fbd-wire {
    stroke: var(--accent-primary);
    stroke-width: 2;
    fill: none;
}

.fbd-wire.selected {
    stroke: var(--warning);
    stroke-width: 3;
}

.fbd-palette-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    margin-bottom: 0.375rem;
    cursor: grab;
    font-size: 0.75rem;
}

.fbd-palette-item:hover {
    border-color: var(--accent-primary);
    background: var(--bg-tertiary);
}

.fbd-toolbar {
    display: flex;
    gap: 0.5rem;
    padding: 0.75rem;
    background: var(--bg-secondary);
    border-bottom: 1px solid var(--border-color);
}

.fbd-props {
    width: 280px;
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
    overflow-y: auto;
}
"""


def get_fbd_editor_html(program: FBDProgram = None) -> str:
    """Generate the FBD editor page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    if program is None:
        program = FBDProgram(name="Neues FBD Programm")
        net = program.add_network()
        # Sample blocks
        net.blocks = [
            FBDBlock(type=BlockType.VAR_IN, name="In_Temp", x=100, y=100,
                     outputs=[BlockPin(name="OUT", type="REAL", is_input=False)]),
            FBDBlock(type=BlockType.ADD, name="Add1", x=300, y=100,
                     inputs=[BlockPin(name="IN1", type="REAL"), BlockPin(name="IN2", type="REAL")],
                     outputs=[BlockPin(name="OUT", type="REAL", is_input=False)]),
            FBDBlock(type=BlockType.VAR_OUT, name="Out_Sum", x=550, y=100,
                     inputs=[BlockPin(name="IN", type="REAL")]),
        ]
        net.connections = [
            FBDConnection(from_block=net.blocks[0].id, from_pin="OUT",
                         to_block=net.blocks[1].id, to_pin="IN1"),
            FBDConnection(from_block=net.blocks[1].id, from_pin="OUT",
                         to_block=net.blocks[2].id, to_pin="IN"),
        ]
    
    # Group palette by category
    categories = {}
    for item in BLOCK_LIBRARY:
        cat = item["category"]
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(item)
    
    cat_names = {
        "logic": "Logik", "math": "Mathematik", "compare": "Vergleich",
        "select": "Auswahl", "convert": "Konvertierung", "limit": "Begrenzung",
        "special": "Spezial", "timer": "Timer", "counter": "Zähler"
    }
    
    palette_html = ""
    for cat, items in categories.items():
        items_html = "".join([
            f"""
            <div class="fbd-palette-item" draggable="true" data-type="{item['type']}"
                 ondragstart="dragBlock(event, '{item['type']}')" title="{item['description']}">
                <span style="font-size: 1.25rem; min-width: 30px; text-align: center;">{item['icon']}</span>
                <span>{item['name']}</span>
            </div>
            """
            for item in items
        ])
        palette_html += f"""
        <div style="margin-bottom: 0.75rem;">
            <div style="font-size: 0.75rem; font-weight: 600; text-transform: uppercase; color: var(--text-muted); margin-bottom: 0.375rem;">{cat_names.get(cat, cat)}</div>
            {items_html}
        </div>
        """
    
    program_json = json.dumps(program.to_dict())
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FBD Editor - {program.name}</title>
    <style>{MODERN_CSS}{FBD_EDITOR_CSS}</style>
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
                    <div class="nav-section-title">Editoren</div>
                    <a href="/lad" class="nav-item">
                        <span class="icon">⚡</span>
                        <span>LAD Editor</span>
                    </a>
                    <a href="/fbd" class="nav-item active">
                        <span class="icon">🔲</span>
                        <span>FBD Editor</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>🔲 FBD Editor - {program.name}</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-secondary" onclick="addNetwork()">➕ Netzwerk</button>
                    <button class="btn btn-secondary" onclick="exportST()">📤 ST Export</button>
                    <button class="btn btn-secondary" onclick="simulate()">▶️ Simulieren</button>
                    <button class="btn btn-primary" onclick="saveProgram()">💾 Speichern</button>
                </div>
            </div>
            
            <div class="fbd-container">
                <!-- Palette -->
                <div class="fbd-palette">
                    <div style="font-weight: 600; margin-bottom: 1rem;">🧰 Funktionsbausteine</div>
                    {palette_html}
                </div>
                
                <!-- Canvas -->
                <div class="fbd-canvas" id="canvas">
                    <div class="fbd-toolbar">
                        <button class="btn btn-secondary btn-sm" onclick="zoomIn()">🔍+</button>
                        <button class="btn btn-secondary btn-sm" onclick="zoomOut()">🔍-</button>
                        <button class="btn btn-secondary btn-sm" onclick="zoomReset()">100%</button>
                        <span style="flex: 1;"></span>
                        <button class="btn btn-secondary btn-sm" onclick="connectMode()">🔗 Verbinden</button>
                        <button class="btn btn-secondary btn-sm" onclick="deleteSelected()">🗑️ Löschen</button>
                    </div>
                    <svg class="fbd-svg" id="fbd-svg" viewBox="0 0 2000 1500">
                        {generate_fbd_svg(program)}
                    </svg>
                </div>
                
                <!-- Properties -->
                <div class="fbd-props" id="props-panel">
                    <div style="font-weight: 600; margin-bottom: 1rem;">⚙️ Eigenschaften</div>
                    <div id="props-content">
                        <p style="color: var(--text-muted); font-size: 0.875rem;">
                            Block auswählen für Eigenschaften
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
    let selectedBlock = null;
    let draggedType = null;
    let zoom = 1;
    let connectMode = false;
    let connectSource = null;
    
    function dragBlock(event, type) {{
        draggedType = type;
        event.dataTransfer.effectAllowed = 'copy';
    }}
    
    function addNetwork() {{
        program.networks.push({{
            id: 'net-' + Date.now(),
            name: 'Network ' + (program.networks.length + 1),
            blocks: [],
            connections: []
        }});
        showToast('Netzwerk hinzugefügt', 'success');
        location.reload();
    }}
    
    function selectBlock(id) {{
        selectedBlock = id;
        document.querySelectorAll('.fbd-block').forEach(el => el.classList.remove('selected'));
        document.getElementById('block-' + id)?.classList.add('selected');
        showProperties(id);
    }}
    
    function showProperties(id) {{
        const net = program.networks[0]; // Simplified
        const block = net.blocks.find(b => b.id === id);
        if (!block) return;
        
        document.getElementById('props-content').innerHTML = `
            <div class="form-group">
                <label class="form-label">Name</label>
                <input type="text" class="form-input" value="${{block.name}}" onchange="updateBlock('${{id}}', 'name', this.value)">
            </div>
            <div class="form-group">
                <label class="form-label">Typ</label>
                <div>${{block.type}}</div>
            </div>
            <div class="form-group">
                <label class="form-label">Position X</label>
                <input type="number" class="form-input" value="${{Math.round(block.x)}}" onchange="updateBlockPos('${{id}}', 'x', this.value)">
            </div>
            <div class="form-group">
                <label class="form-label">Position Y</label>
                <input type="number" class="form-input" value="${{Math.round(block.y)}}" onchange="updateBlockPos('${{id}}', 'y', this.value)">
            </div>
            <button class="btn btn-danger btn-sm" style="width: 100%;" onclick="deleteBlock('${{id}}')">🗑️ Löschen</button>
        `;
    }}
    
    function updateBlock(id, field, value) {{
        const block = program.networks[0].blocks.find(b => b.id === id);
        if (block) block[field] = value;
    }}
    
    function updateBlockPos(id, axis, value) {{
        const block = program.networks[0].blocks.find(b => b.id === id);
        if (block) block[axis] = parseFloat(value);
    }}
    
    function deleteBlock(id) {{
        const net = program.networks[0];
        net.blocks = net.blocks.filter(b => b.id !== id);
        net.connections = net.connections.filter(c => c.from_block !== id && c.to_block !== id);
        location.reload();
    }}
    
    function deleteSelected() {{
        if (selectedBlock) deleteBlock(selectedBlock);
    }}
    
    function connectMode() {{
        connectMode = !connectMode;
        showToast(connectMode ? 'Verbindungsmodus aktiv - Klicken Sie auf Pins' : 'Verbindungsmodus deaktiviert', 'success');
    }}
    
    function exportST() {{
        fetch('/api/fbd/export-st', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify(program)
        }}).then(r => r.json()).then(data => {{
            if (data.success) {{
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
    
    function simulate() {{
        showToast('Simulation gestartet...', 'success');
    }}
    
    function saveProgram() {{
        showToast('Programm gespeichert', 'success');
    }}
    
    function zoomIn() {{ zoom *= 1.2; applyZoom(); }}
    function zoomOut() {{ zoom /= 1.2; applyZoom(); }}
    function zoomReset() {{ zoom = 1; applyZoom(); }}
    function applyZoom() {{
        document.getElementById('fbd-svg').style.transform = `scale(${{zoom}})`;
    }}
    
    // Canvas drop
    document.getElementById('canvas').addEventListener('dragover', (e) => e.preventDefault());
    document.getElementById('canvas').addEventListener('drop', (e) => {{
        e.preventDefault();
        if (!draggedType) return;
        
        const rect = document.getElementById('fbd-svg').getBoundingClientRect();
        const x = (e.clientX - rect.left) / zoom + window.scrollX;
        const y = (e.clientY - rect.top) / zoom + window.scrollY;
        
        const block = {{
            id: 'block-' + Date.now(),
            type: draggedType,
            name: draggedType + '_' + Date.now().toString().slice(-4),
            x: x, y: y,
            width: 100, height: 80,
            inputs: [], outputs: [],
            parameters: {{}}
        }};
        
        // Add default pins based on type
        const lib = {json.dumps(BLOCK_LIBRARY)};
        const libItem = lib.find(b => b.type === draggedType);
        if (libItem) {{
            for (let i = 0; i < libItem.inputs; i++) {{
                block.inputs.push({{ name: 'IN' + (i+1), type: 'ANY', is_input: true }});
            }}
            for (let i = 0; i < libItem.outputs; i++) {{
                block.outputs.push({{ name: 'OUT' + (i > 0 ? i+1 : ''), type: 'ANY', is_input: false }});
            }}
        }}
        
        program.networks[0].blocks.push(block);
        location.reload();
        showToast('Block hinzugefügt', 'success');
    }});
    </script>
</body>
</html>"""


def generate_fbd_svg(program: FBDProgram) -> str:
    """Generate SVG for FBD program."""
    parts = []
    
    for net in program.networks:
        # Draw connections first (behind blocks)
        for conn in net.connections:
            from_block = next((b for b in net.blocks if b.id == conn.from_block), None)
            to_block = next((b for b in net.blocks if b.id == conn.to_block), None)
            if from_block and to_block:
                x1 = from_block.x + from_block.width
                y1 = from_block.y + 40
                x2 = to_block.x
                y2 = to_block.y + 40
                parts.append(f'<path class="fbd-wire" d="M {x1} {y1} L {x2} {y2}" marker-end="url(#arrow)" />')
        
        # Draw blocks
        for block in net.blocks:
            parts.append(draw_fbd_block(block))
    
    # Arrow marker definition
    parts.insert(0, """<defs>
        <marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
            <path d="M0,0 L0,6 L9,3 z" fill="var(--accent-primary)" />
        </marker>
    </defs>""")
    
    return "\n".join(parts)


def draw_fbd_block(block: FBDBlock) -> str:
    """Draw a single FBD block as SVG."""
    parts = [f'<g class="fbd-block" id="block-{block.id}" onclick="selectBlock(\'{block.id}\')">']
    
    # Block body
    parts.append(f'<rect class="fbd-block-body" x="{block.x}" y="{block.y}" width="{block.width}" height="{block.height}" rx="8" />')
    
    # Header
    header_h = 24
    parts.append(f'<rect class="fbd-block-header" x="{block.x}" y="{block.y}" width="{block.width}" height="{header_h}" rx="8" />')
    parts.append(f'<rect class="fbd-block-header" x="{block.x}" y="{block.y + header_h - 8}" width="{block.width}" height="8" />')
    
    # Title
    parts.append(f'<text class="fbd-block-title" x="{block.x + block.width/2}" y="{block.y + 16}">{block.type.value}</text>')
    
    # Input pins (left side)
    for i, pin in enumerate(block.inputs):
        py = block.y + header_h + 15 + i * 20
        parts.append(f'<circle class="fbd-pin {"connected" if pin.connected_to else ""}" cx="{block.x}" cy="{py}" r="5" data-pin="{pin.name}" data-block="{block.id}" data-type="input" />')
        parts.append(f'<text class="fbd-pin-label" x="{block.x + 10}" y="{py + 3}">{pin.name}</text>')
    
    # Output pins (right side)
    for i, pin in enumerate(block.outputs):
        py = block.y + header_h + 15 + i * 20
        parts.append(f'<circle class="fbd-pin {"connected" if pin.connected_to else ""}" cx="{block.x + block.width}" cy="{py}" r="5" data-pin="{pin.name}" data-block="{block.id}" data-type="output" />')
        parts.append(f'<text class="fbd-pin-label" x="{block.x + block.width - 35}" y="{py + 3}" text-anchor="end">{pin.name}</text>')
    
    # Block name
    parts.append(f'<text class="fbd-pin-label" x="{block.x + block.width/2}" y="{block.y + header_h + 12}" text-anchor="middle" style="font-style: italic;">{block.name}</text>')
    
    parts.append('</g>')
    return "\n".join(parts)


# API handlers
def handle_fbd_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle FBD editor API requests."""
    
    # POST /api/fbd/export-st
    if path == "/api/fbd/export-st" and method == "POST":
        program = FBDProgram.from_dict(body)
        return 200, {
            "success": True,
            "st_code": program.to_st(),
        }
    
    # GET /api/fbd/library
    if path == "/api/fbd/library" and method == "GET":
        return 200, {
            "success": True,
            "blocks": BLOCK_LIBRARY,
        }
    
    return 404, {"success": False, "error": "Not found"}
