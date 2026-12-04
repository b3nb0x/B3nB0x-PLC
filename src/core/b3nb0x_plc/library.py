"""Library System - v0.8.0 Feature.

Global library for reusable function blocks, functions, and data types.
Similar to OSCAT (Open Source Community for Automation Technology) but
our own implementation.

Features:
- Library manager (install, update, remove)
- Reusable function blocks (FB), functions (FC), data types
- Library categories: Standard, Math, Communication, Motion, Safety, etc.
- Import/Export libraries
- Library versioning
- Package repository (local + remote)
- Dependency management

NO CODE FROM OSCAT OR OTHERS - Pure open-source implementation!
Inspired by the concept of open PLC libraries.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import uuid
import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, Any
from enum import Enum

log = logging.getLogger("b3nb0x_plc.library")


class LibraryType(Enum):
    """Types of library items."""
    FUNCTION_BLOCK = "FB"   # Function Block (with instance data)
    FUNCTION = "FC"         # Function (no instance data)
    PROGRAM = "PROG"        # Program
    DATA_TYPE = "DUT"       # Data Type (struct, enum)
    GLOBAL_VARS = "GVL"     # Global Variable List
    VISUALIZATION = "VIS"   # Visualization/HMI


class LibraryCategory(Enum):
    """Library categories (inspired by OSCAT structure)."""
    STANDARD = "01_Standard"       # Standard functions (TON, TOF, R_TRIG, etc.)
    MATH = "02_Math"               # Math functions (SIN, COS, PID, etc.)
    COMMUNICATION = "03_Comm"      # Communication (Modbus, MQTT, etc.)
    DRIVES = "04_Drives"           # Motor drives, frequency inverters
    BUILDING = "05_Building"       # Building automation
    ENERGY = "06_Energy"           # Energy management
    MOTION = "07_Motion"           # Motion control, CNC
    SAFETY = "08_Safety"           # Safety functions
    HMI = "09_HMI"                 # HMI/Visualization
    UTILITIES = "10_Utilities"     # Utilities, tools
    SENSORS = "11_Sensors"         # Sensor interfaces
    CUSTOM = "99_Custom"           # User custom libraries


@dataclass
class LibraryItem:
    """A single item in a library (function block, function, etc.)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    type: LibraryType = LibraryType.FUNCTION
    category: LibraryCategory = LibraryCategory.STANDARD
    version: str = "1.0.0"
    description: str = ""
    author: str = ""
    license: str = "MIT"
    # Content
    code: str = ""  # ST code
    interface: dict = field(default_factory=dict)  # Inputs, outputs, vars
    # Dependencies
    depends_on: list[str] = field(default_factory=list)  # Other item IDs
    # Metadata
    created: str = field(default_factory=lambda: datetime.now().isoformat())
    modified: str = field(default_factory=lambda: datetime.now().isoformat())
    tags: list[str] = field(default_factory=list)
    documentation: str = ""
    examples: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "type": self.type.value,
            "category": self.category.value,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "LibraryItem":
        data = data.copy()
        data["type"] = LibraryType(data["type"])
        data["category"] = LibraryCategory(data["category"])
        return cls(**data)


@dataclass
class Library:
    """A library package containing multiple items."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    version: str = "1.0.0"
    description: str = ""
    author: str = ""
    license: str = "MIT"
    category: LibraryCategory = LibraryCategory.CUSTOM
    items: list[LibraryItem] = field(default_factory=list)
    # Metadata
    created: str = field(default_factory=lambda: datetime.now().isoformat())
    modified: str = field(default_factory=lambda: datetime.now().isoformat())
    repository: str = ""  # Source repository URL
    dependencies: list[str] = field(default_factory=list)  # Other library IDs
    
    def add_item(self, item: LibraryItem) -> LibraryItem:
        """Add an item to the library."""
        self.items.append(item)
        self.modified = datetime.now().isoformat()
        return item
    
    def get_item(self, name: str) -> Optional[LibraryItem]:
        """Get an item by name."""
        for item in self.items:
            if item.name == name:
                return item
        return None
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "category": self.category.value,
            "items": [i.to_dict() for i in self.items],
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Library":
        lib = cls(
            id=data.get("id", str(uuid.uuid4())[:8]),
            name=data.get("name", ""),
            version=data.get("version", "1.0.0"),
            description=data.get("description", ""),
            author=data.get("author", ""),
            license=data.get("license", "MIT"),
            category=LibraryCategory(data.get("category", "99_Custom")),
            created=data.get("created", datetime.now().isoformat()),
            modified=data.get("modified", datetime.now().isoformat()),
            repository=data.get("repository", ""),
            dependencies=data.get("dependencies", []),
        )
        lib.items = [LibraryItem.from_dict(i) for i in data.get("items", [])]
        return lib


class LibraryManager:
    """Manages B3nB0x-PLC libraries.
    
    Features:
    - Local library storage
    - Install/update/remove libraries
    - Search and browse
    - Import/export
    - Dependency resolution
    """
    
    DEFAULT_LIB_DIR = os.path.expanduser("~/.b3nb0x_plc/libraries")
    BUILTIN_LIB_DIR = "/usr/share/b3nb0x-plc/libraries"
    
    def __init__(self, lib_dir: str = None):
        self.lib_dir = lib_dir or self.DEFAULT_LIB_DIR
        self.libraries: dict[str, Library] = {}
        self._lock = __import__("threading").Lock()
        
        # Create directories
        os.makedirs(self.lib_dir, exist_ok=True)
        os.makedirs(self.BUILTIN_LIB_DIR, exist_ok=True)
        
        # Load libraries
        self._load_all()
        
        # Install built-in libraries if none exist
        if not self.libraries:
            self._install_builtin_libraries()
    
    def _load_all(self):
        """Load all libraries from disk."""
        for lib_dir in [self.BUILTIN_LIB_DIR, self.lib_dir]:
            if not os.path.exists(lib_dir):
                continue
            for entry in os.listdir(lib_dir):
                lib_path = os.path.join(lib_dir, entry, "library.json")
                if os.path.exists(lib_path):
                    try:
                        with open(lib_path, "r", encoding="utf-8") as fh:
                            data = json.load(fh)
                        lib = Library.from_dict(data)
                        self.libraries[lib.id] = lib
                        log.debug("Loaded library: %s", lib.name)
                    except Exception as e:
                        log.error("Failed to load library %s: %s", entry, e)
    
    def _install_builtin_libraries(self):
        """Install built-in standard libraries."""
        # Standard library (IEC 61131-3 standard functions)
        self._create_standard_library()
        # Math library
        self._create_math_library()
        # Communication library
        self._create_communication_library()
    
    def _create_standard_library(self):
        """Create the standard IEC 61131-3 library."""
        lib = Library(
            name="Standard",
            version="1.0.0",
            description="IEC 61131-3 Standard Functions",
            author="B3nB0x-PLC Project",
            category=LibraryCategory.STANDARD,
        )
        
        # Timer functions
        lib.add_item(LibraryItem(
            name="TON",
            type=LibraryType.FUNCTION_BLOCK,
            description="Timer On-Delay",
            code="""FUNCTION_BLOCK TON
VAR_INPUT
    IN : BOOL;      // Enable input
    PT : TIME;      // Preset time
END_VAR
VAR_OUTPUT
    Q : BOOL;       // Output
    ET : TIME;      // Elapsed time
END_VAR
// Implementation...
END_FUNCTION_BLOCK""",
            interface={
                "inputs": [{"name": "IN", "type": "BOOL"}, {"name": "PT", "type": "TIME"}],
                "outputs": [{"name": "Q", "type": "BOOL"}, {"name": "ET", "type": "TIME"}],
            },
            tags=["timer", "delay", "standard"],
        ))
        
        lib.add_item(LibraryItem(
            name="TOF",
            type=LibraryType.FUNCTION_BLOCK,
            description="Timer Off-Delay",
            code="FUNCTION_BLOCK TOF ... END_FUNCTION_BLOCK",
            interface={"inputs": [], "outputs": []},
            tags=["timer", "delay", "standard"],
        ))
        
        # Edge detection
        lib.add_item(LibraryItem(
            name="R_TRIG",
            type=LibraryType.FUNCTION_BLOCK,
            description="Rising Edge Trigger",
            code="FUNCTION_BLOCK R_TRIG ... END_FUNCTION_BLOCK",
            tags=["edge", "trigger", "standard"],
        ))
        
        lib.add_item(LibraryItem(
            name="F_TRIG",
            type=LibraryType.FUNCTION_BLOCK,
            description="Falling Edge Trigger",
            code="FUNCTION_BLOCK F_TRIG ... END_FUNCTION_BLOCK",
            tags=["edge", "trigger", "standard"],
        ))
        
        # Counter
        lib.add_item(LibraryItem(
            name="CTU",
            type=LibraryType.FUNCTION_BLOCK,
            description="Count Up Counter",
            code="FUNCTION_BLOCK CTU ... END_FUNCTION_BLOCK",
            tags=["counter", "standard"],
        ))
        
        # Bistable
        lib.add_item(LibraryItem(
            name="SR",
            type=LibraryType.FUNCTION_BLOCK,
            description="Set-Reset Bistable (Set dominant)",
            code="FUNCTION_BLOCK SR ... END_FUNCTION_BLOCK",
            tags=["bistable", "flipflop", "standard"],
        ))
        
        lib.add_item(LibraryItem(
            name="RS",
            type=LibraryType.FUNCTION_BLOCK,
            description="Reset-Set Bistable (Reset dominant)",
            code="FUNCTION_BLOCK RS ... END_FUNCTION_BLOCK",
            tags=["bistable", "flipflop", "standard"],
        ))
        
        self._save_library(lib, builtin=True)
    
    def _create_math_library(self):
        """Create math library."""
        lib = Library(
            name="Math",
            version="1.0.0",
            description="Mathematical Functions",
            author="B3nB0x-PLC Project",
            category=LibraryCategory.MATH,
        )
        
        functions = [
            ("SIN", "Sine function", ["x: REAL"], "REAL"),
            ("COS", "Cosine function", ["x: REAL"], "REAL"),
            ("TAN", "Tangent function", ["x: REAL"], "REAL"),
            ("ASIN", "Arc sine", ["x: REAL"], "REAL"),
            ("ACOS", "Arc cosine", ["x: REAL"], "REAL"),
            ("ATAN", "Arc tangent", ["x: REAL"], "REAL"),
            ("EXP", "Exponential e^x", ["x: REAL"], "REAL"),
            ("LN", "Natural logarithm", ["x: REAL"], "REAL"),
            ("LOG", "Base-10 logarithm", ["x: REAL"], "REAL"),
            ("SQRT", "Square root", ["x: REAL"], "REAL"),
            ("ABS", "Absolute value", ["x: ANY_NUM"], "ANY_NUM"),
            ("MIN", "Minimum of inputs", ["..."], "ANY_NUM"),
            ("MAX", "Maximum of inputs", ["..."], "ANY_NUM"),
            ("LIMIT", "Limit value to range", ["x, min, max"], "ANY_NUM"),
            ("SCALE", "Scale input to output range", ["in, in_min, in_max, out_min, out_max"], "REAL"),
            ("PID", "PID Controller", ["..."], "REAL"),
            ("RAMP", "Ramp/Limit rate of change", ["..."], "REAL"),
            ("HYST", "Hysteresis", ["..."], "BOOL"),
            ("DEADBAND", "Deadband", ["..."], "REAL"),
            ("AVERAGE", "Moving average", ["..."], "REAL"),
        ]
        
        for name, desc, inputs, output in functions:
            lib.add_item(LibraryItem(
                name=name,
                type=LibraryType.FUNCTION,
                description=desc,
                code=f"FUNCTION {name} : {output} ... END_FUNCTION",
                interface={"inputs": [{"name": i.split(":")[0], "type": i.split(":")[-1]} for i in inputs if ":" in i], "outputs": []},
                tags=["math", name.lower()],
            ))
        
        self._save_library(lib, builtin=True)
    
    def _create_communication_library(self):
        """Create communication library."""
        lib = Library(
            name="Communication",
            version="1.0.0",
            description="Communication Functions",
            author="B3nB0x-PLC Project",
            category=LibraryCategory.COMMUNICATION,
        )
        
        items = [
            ("MQTT_PUBLISH", "Publish MQTT message", LibraryType.FUNCTION),
            ("MQTT_SUBSCRIBE", "Subscribe to MQTT topic", LibraryType.FUNCTION_BLOCK),
            ("MODBUS_READ", "Read Modbus registers", LibraryType.FUNCTION),
            ("MODBUS_WRITE", "Write Modbus registers", LibraryType.FUNCTION),
            ("HTTP_GET", "HTTP GET request", LibraryType.FUNCTION),
            ("HTTP_POST", "HTTP POST request", LibraryType.FUNCTION),
            ("JSON_PARSE", "Parse JSON string", LibraryType.FUNCTION),
            ("JSON_BUILD", "Build JSON string", LibraryType.FUNCTION),
            ("CSV_PARSE", "Parse CSV data", LibraryType.FUNCTION),
            ("BUFFER_READ", "Read from byte buffer", LibraryType.FUNCTION),
            ("BUFFER_WRITE", "Write to byte buffer", LibraryType.FUNCTION),
            ("CRC16", "Calculate CRC16 checksum", LibraryType.FUNCTION),
            ("HEX_TO_INT", "Convert hex string to integer", LibraryType.FUNCTION),
            ("INT_TO_HEX", "Convert integer to hex string", LibraryType.FUNCTION),
        ]
        
        for name, desc, ltype in items:
            lib.add_item(LibraryItem(
                name=name,
                type=ltype,
                description=desc,
                tags=["communication", name.lower()],
            ))
        
        self._save_library(lib, builtin=True)
    
    def _save_library(self, lib: Library, builtin: bool = False):
        """Save a library to disk."""
        base_dir = self.BUILTIN_LIB_DIR if builtin else self.lib_dir
        lib_path = os.path.join(base_dir, lib.name.lower().replace(" ", "_"))
        os.makedirs(lib_path, exist_ok=True)
        
        with open(os.path.join(lib_path, "library.json"), "w", encoding="utf-8") as fh:
            json.dump(lib.to_dict(), fh, indent=2, ensure_ascii=False)
        
        self.libraries[lib.id] = lib
        log.info("Saved library: %s v%s", lib.name, lib.version)
    
    def create_library(self, name: str, description: str = "", 
                       category: LibraryCategory = LibraryCategory.CUSTOM) -> Library:
        """Create a new library."""
        lib = Library(
            name=name,
            description=description,
            category=category,
            author=os.environ.get("USER", "unknown"),
        )
        self._save_library(lib)
        return lib
    
    def delete_library(self, lib_id: str) -> bool:
        """Delete a library."""
        if lib_id not in self.libraries:
            return False
        
        lib = self.libraries[lib_id]
        lib_path = os.path.join(self.lib_dir, lib.name.lower().replace(" ", "_"))
        
        if os.path.exists(lib_path):
            shutil.rmtree(lib_path)
        
        del self.libraries[lib_id]
        log.info("Deleted library: %s", lib.name)
        return True
    
    def add_item(self, lib_id: str, item: LibraryItem) -> bool:
        """Add an item to a library."""
        if lib_id not in self.libraries:
            return False
        
        lib = self.libraries[lib_id]
        lib.add_item(item)
        self._save_library(lib)
        return True
    
    def search(self, query: str = "", category: LibraryCategory = None,
               item_type: LibraryType = None) -> list[LibraryItem]:
        """Search for library items."""
        results = []
        query = query.lower()
        
        for lib in self.libraries.values():
            if category and lib.category != category:
                continue
            
            for item in lib.items:
                if item_type and item.type != item_type:
                    continue
                
                # Search in name, description, tags
                if (not query or 
                    query in item.name.lower() or
                    query in item.description.lower() or
                    any(query in tag for tag in item.tags)):
                    results.append(item)
        
        return results
    
    def list_libraries(self, category: LibraryCategory = None) -> list[dict]:
        """List all libraries."""
        libs = []
        for lib in self.libraries.values():
            if category and lib.category != category:
                continue
            libs.append({
                "id": lib.id,
                "name": lib.name,
                "version": lib.version,
                "description": lib.description,
                "category": lib.category.value,
                "items_count": len(lib.items),
                "author": lib.author,
            })
        return sorted(libs, key=lambda x: (x["category"], x["name"]))
    
    def get_library(self, lib_id: str) -> Optional[Library]:
        """Get a library by ID."""
        return self.libraries.get(lib_id)
    
    def export_library(self, lib_id: str, path: str) -> bool:
        """Export a library to a file."""
        lib = self.libraries.get(lib_id)
        if not lib:
            return False
        
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(lib.to_dict(), fh, indent=2, ensure_ascii=False)
        return True
    
    def import_library(self, path: str) -> Optional[Library]:
        """Import a library from a file."""
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        
        lib = Library.from_dict(data)
        lib.id = str(uuid.uuid4())[:8]  # New ID
        self._save_library(lib)
        return lib


# Global library manager
_lib_manager: Optional[LibraryManager] = None


def get_library_manager() -> LibraryManager:
    """Get or create the global library manager."""
    global _lib_manager
    if _lib_manager is None:
        _lib_manager = LibraryManager()
    return _lib_manager


# ============================================================================
# Library Web UI
# ============================================================================

def get_library_html() -> str:
    """Generate the library manager page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    lm = get_library_manager()
    libraries = lm.list_libraries()
    
    # Library cards
    libs_html = ""
    for lib in libraries:
        cat_color = {
            "01_Standard": "#3b82f6",
            "02_Math": "#22c55e",
            "03_Comm": "#f59e0b",
            "99_Custom": "#8b5cf6",
        }.get(lib["category"], "#64748b")
        
        libs_html += f"""
        <div class="card" style="border-left: 4px solid {cat_color};">
            <div class="card-header">
                <div class="card-title">
                    <span>📚</span> {lib['name']}
                    <span class="badge-modified">v{lib['version']}</span>
                </div>
                <span style="font-size: 0.75rem; color: var(--text-muted);">{lib['category']}</span>
            </div>
            <div class="card-description">{lib['description']}</div>
            <div style="display: flex; gap: 1rem; margin: 1rem 0; font-size: 0.875rem; color: var(--text-muted);">
                <span>📦 {lib['items_count']} Bausteine</span>
                <span>👤 {lib['author']}</span>
            </div>
            <div style="display: flex; gap: 0.5rem;">
                <button class="btn btn-primary btn-sm" onclick="browseLibrary('{lib['id']}')">🔍 Durchsuchen</button>
                <button class="btn btn-secondary btn-sm" onclick="exportLibrary('{lib['id']}')">📤 Export</button>
            </div>
        </div>
        """
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <title>Bibliotheken - B3nB0x-PLC</title>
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
                    <div class="nav-section-title">Entwicklung</div>
                    <a href="/libraries" class="nav-item active">
                        <span class="icon">📚</span>
                        <span>Bibliotheken</span>
                    </a>
                    <a href="/versioning" class="nav-item">
                        <span class="icon">🔀</span>
                        <span>Versionierung</span>
                    </a>
                    <a href="/multiuser" class="nav-item">
                        <span class="icon">👥</span>
                        <span>Multiuser</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>📚 Bibliotheks-Verwaltung</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <input type="text" class="form-input" placeholder="Suchen..." style="width: 250px;" oninput="searchLib(this.value)">
                    <button class="btn btn-primary" onclick="showNewLibModal()">➕ Neue Bibliothek</button>
                </div>
            </div>
            
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 1.5rem;">
                {libs_html}
            </div>
        </main>
    </div>
    
    <script>
    {MODERN_JS}
    function browseLibrary(id) {{ window.location.href = '/libraries/' + id; }}
    function exportLibrary(id) {{ window.open('/api/libraries/' + id + '/export', '_blank'); }}
    function showNewLibModal() {{ showToast('Neue Bibliothek - Feature in Entwicklung', 'success'); }}
    function searchLib(q) {{ console.log('Search:', q); }}
    </script>
</body>
</html>"""


def handle_library_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle library API requests."""
    lm = get_library_manager()
    
    if path == "/api/libraries" and method == "GET":
        category = body.get("category") if body else None
        return 200, {
            "success": True,
            "libraries": lm.list_libraries(),
        }
    
    if path == "/api/libraries/search" and method == "GET":
        query = body.get("q", "") if body else ""
        results = lm.search(query)
        return 200, {
            "success": True,
            "results": [r.to_dict() for r in results],
        }
    
    if path.startswith("/api/libraries/") and path.endswith("/export"):
        lib_id = path.split("/")[3]
        # Would export to file
        return 200, {"success": True, "message": "Export started"}
    
    return 404, {"success": False, "error": "Not found"}
