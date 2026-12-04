"""Project management for B3nB0x-PLC.

Provides project-based workflow similar to TIA Portal:
- Create/open/save projects
- Manage devices in project
- Manage program blocks (ST, later LAD/FBD)
- Variable/Tag table
- Project versioning (Git integration)

Project file format: JSON (.plcproj)
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger("b3nb0x_plc.project")


# Project file extension
PROJECT_EXT = ".plcproj"
PROJECT_VERSION = "1.0"


@dataclass
class ProjectDevice:
    """A device in a B3nB0x-PLC project."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    type: str = "s7"  # s7, modbus, opcua, logo
    host: str = "127.0.0.1"
    port: int = 102
    rack: int = 0
    slot: int = 1
    logo_mode: bool = False
    unit_id: int = 1
    poll_ms: int = 1000
    description: str = ""
    enabled: bool = True
    # Connection settings
    config: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ProjectDevice":
        return cls(**data)

    def to_b3nb0x_plc_config(self) -> dict:
        """Convert to B3nB0x-PLC device config format."""
        cfg = {
            "name": self.name,
            "type": self.type,
            "host": self.host,
            "port": self.port,
            "poll_ms": self.poll_ms,
        }
        if self.type == "s7":
            cfg["rack"] = self.rack
            cfg["slot"] = self.slot
            if self.logo_mode:
                cfg["logo_mode"] = True
        elif self.type == "modbus":
            cfg["unit_id"] = self.unit_id
        elif self.type == "opcua":
            cfg["endpoint"] = f"opc.tcp://{self.host}:{self.port}"
        cfg.update(self.config)
        return cfg


@dataclass
class ProgramBlock:
    """A program block (OB, FB, FC, DB) in the project."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    type: str = "FC"  # OB, FB, FC, DB
    number: int = 0
    language: str = "ST"  # ST, LAD, FBD (later)
    code: str = ""
    description: str = ""
    # For FBs: instance DB
    instance_db: Optional[str] = None
    # For DBs: data
    data: dict = field(default_factory=dict)
    # Timestamps
    created: str = field(default_factory=lambda: datetime.now().isoformat())
    modified: str = field(default_factory=lambda: datetime.now().isoformat())
    # Compiled/simulation state
    compiled: bool = False
    errors: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ProgramBlock":
        return cls(**data)

    def update_modified(self):
        self.modified = datetime.now().isoformat()


@dataclass
class Variable:
    """A variable/tag in the project (Tag Table)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    data_type: str = "BOOL"  # BOOL, INT, DINT, REAL, STRING, etc.
    address: str = ""  # e.g. "DB1.DBX0.0", "%I0.0", "M0.0"
    device: str = ""  # Device ID or name
    description: str = ""
    # HMI/SCADA settings
    hatype: str = "sensor"  # sensor, binary_sensor, switch, number, light
    unit: str = ""
    icon: str = ""
    # Access
    read_only: bool = False
    # Initial value (for simulation)
    initial_value: Any = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Variable":
        return cls(**data)

    def to_b3nb0x_plc_register(self) -> dict:
        """Convert to B3nB0x-PLC register format."""
        kind_map = {
            "BOOL": "bool",
            "BYTE": "byte",
            "INT": "int16",
            "UINT": "uint16",
            "DINT": "int32",
            "REAL": "real",
            "WORD": "word",
        }
        return {
            "name": self.name,
            "offset": self._parse_address(),
            "kind": kind_map.get(self.data_type, "uint16"),
            "hatype": self.hatype,
            "unit": self.unit,
            "icon": self.icon,
            "writeable": not self.read_only,
        }

    def _parse_address(self) -> int:
        """Parse address string to offset."""
        # DB1.DBD0 -> db=1, offset=0
        # %IW0 -> offset=0
        # M0.0 -> offset=0
        addr = self.address.upper()
        if addr.startswith("DB"):
            # DB1.DBX0.0, DB1.DBB1, DB1.DBW2, DB1.DBD4
            parts = addr.split(".")
            if len(parts) >= 2:
                try:
                    offset_part = parts[1]
                    if offset_part.startswith("DBX"):
                        return int(offset_part[3:])
                    elif offset_part.startswith("DBB"):
                        return int(offset_part[3:])
                    elif offset_part.startswith("DBW"):
                        return int(offset_part[3:])
                    elif offset_part.startswith("DBD"):
                        return int(offset_part[3:])
                except ValueError:
                    pass
        elif addr.startswith("%I") or addr.startswith("%Q") or addr.startswith("M"):
            # Extract number
            import re
            match = re.search(r"\d+", addr)
            if match:
                return int(match.group())
        return 0


@dataclass
class Project:
    """A B3nB0x-PLC project (like a TIA Portal project)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "New Project"
    description: str = ""
    version: str = "1.0.0"
    author: str = ""
    created: str = field(default_factory=lambda: datetime.now().isoformat())
    modified: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Project components
    devices: list[ProjectDevice] = field(default_factory=list)
    blocks: list[ProgramBlock] = field(default_factory=list)
    variables: list[Variable] = field(default_factory=list)
    
    # Settings
    settings: dict = field(default_factory=lambda: {
        "mqtt": {
            "host": "localhost",
            "port": 1883,
            "base_topic": "b3nb0x_plc",
        },
        "simulator": {
            "enabled": True,
            "port": 5020,
        },
        "web_ui": {
            "port": 8090,
        },
    })
    
    # File path (when saved)
    file_path: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "format": "b3nb0x-plc-project",
            "format_version": PROJECT_VERSION,
            "project": {
                "id": self.id,
                "name": self.name,
                "description": self.description,
                "version": self.version,
                "author": self.author,
                "created": self.created,
                "modified": self.modified,
            },
            "devices": [d.to_dict() for d in self.devices],
            "blocks": [b.to_dict() for b in self.blocks],
            "variables": [v.to_dict() for v in self.variables],
            "settings": self.settings,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        proj_data = data.get("project", {})
        project = cls(
            id=proj_data.get("id", str(uuid.uuid4())[:8]),
            name=proj_data.get("name", "New Project"),
            description=proj_data.get("description", ""),
            version=proj_data.get("version", "1.0.0"),
            author=proj_data.get("author", ""),
            created=proj_data.get("created", datetime.now().isoformat()),
            modified=proj_data.get("modified", datetime.now().isoformat()),
            settings=data.get("settings", {}),
        )
        project.devices = [ProjectDevice.from_dict(d) for d in data.get("devices", [])]
        project.blocks = [ProgramBlock.from_dict(b) for b in data.get("blocks", [])]
        project.variables = [Variable.from_dict(v) for v in data.get("variables", [])]
        return project

    def save(self, path: str = None):
        """Save project to file."""
        if path is None:
            path = self.file_path
        if path is None:
            raise ValueError("No file path specified")
        
        self.modified = datetime.now().isoformat()
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, ensure_ascii=False)
        
        self.file_path = path
        log.info("Project saved: %s", path)
        
        # Notify manager if available
        return path

    @classmethod
    def load(cls, path: str) -> "Project":
        """Load project from file."""
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        project = cls.from_dict(data)
        project.file_path = path
        log.info("Project loaded: %s", path)
        return project

    def add_device(self, device: ProjectDevice) -> ProjectDevice:
        """Add a device to the project."""
        self.devices.append(device)
        self.modified = datetime.now().isoformat()
        return device

    def remove_device(self, device_id: str) -> bool:
        """Remove a device from the project."""
        self.devices = [d for d in self.devices if d.id != device_id]
        # Also remove variables associated with this device
        self.variables = [v for v in self.variables if v.device != device_id]
        self.modified = datetime.now().isoformat()
        return True

    def get_device(self, device_id: str) -> Optional[ProjectDevice]:
        """Get a device by ID."""
        for d in self.devices:
            if d.id == device_id:
                return d
        return None

    def add_block(self, block: ProgramBlock) -> ProgramBlock:
        """Add a program block."""
        # Auto-assign number if not set
        if block.number == 0:
            block.number = len(self.blocks) + 1
        self.blocks.append(block)
        self.modified = datetime.now().isoformat()
        return block

    def remove_block(self, block_id: str) -> bool:
        """Remove a program block."""
        self.blocks = [b for b in self.blocks if b.id != block_id]
        self.modified = datetime.now().isoformat()
        return True

    def get_block(self, block_id: str) -> Optional[ProgramBlock]:
        """Get a block by ID."""
        for b in self.blocks:
            if b.id == block_id:
                return b
        return None

    def add_variable(self, variable: Variable) -> Variable:
        """Add a variable/tag."""
        self.variables.append(variable)
        self.modified = datetime.now().isoformat()
        return variable

    def remove_variable(self, variable_id: str) -> bool:
        """Remove a variable."""
        self.variables = [v for v in self.variables if v.id != variable_id]
        self.modified = datetime.now().isoformat()
        return True

    def get_variable(self, variable_id: str) -> Optional[Variable]:
        """Get a variable by ID."""
        for v in self.variables:
            if v.id == variable_id:
                return v
        return None

    def to_b3nb0x_plc_config(self) -> dict:
        """Convert project to B3nB0x-PLC runtime config."""
        devices = []
        for dev in self.devices:
            if not dev.enabled:
                continue
            dev_cfg = dev.to_b3nb0x_plc_config()
            
            # Add registers from variables assigned to this device
            registers = []
            for var in self.variables:
                if var.device == dev.id or var.device == dev.name:
                    registers.append(var.to_b3nb0x_plc_register())
            
            dev_cfg["registers"] = registers
            devices.append(dev_cfg)
        
        mqtt = self.settings.get("mqtt", {})
        
        return {
            "mqtt": {
                "host": mqtt.get("host", "localhost"),
                "port": mqtt.get("port", 1883),
                "base_topic": mqtt.get("base_topic", "b3nb0x_plc"),
                "homeassistant_discovery": True,
            },
            "devices": devices,
        }

    def get_summary(self) -> dict:
        """Get project summary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "author": self.author,
            "created": self.created,
            "modified": self.modified,
            "stats": {
                "devices": len(self.devices),
                "blocks": len(self.blocks),
                "variables": len(self.variables),
            },
            "file_path": self.file_path,
        }


class ProjectManager:
    """Manages B3nB0x-PLC projects.

    Similar to TIA Portal's project management:
    - Create new projects
    - Open existing projects
    - Recent projects list
    - Project templates
    """
    
    DEFAULT_PROJECTS_DIR = os.path.expanduser("~/b3nb0x-plc-projects")
    
    def __init__(self, projects_dir: str = None):
        self.projects_dir = projects_dir or self.DEFAULT_PROJECTS_DIR
        self._current_project: Optional[Project] = None
        self._recent_projects: list[dict] = []
        
        # Load recent projects
        self._load_recent()
    
    @property
    def current_project(self) -> Optional[Project]:
        return self._current_project
    
    def create_project(
        self,
        name: str,
        description: str = "",
        author: str = "",
        template: str = "empty",
    ) -> Project:
        """Create a new project."""
        project = Project(
            name=name,
            description=description,
            author=author,
        )
        
        # Apply template
        if template == "s7_1500":
            self._apply_s7_1500_template(project)
        elif template == "logo":
            self._apply_logo_template(project)
        elif template == "modbus":
            self._apply_modbus_template(project)
        
        self._current_project = project
        return project
    
    def open_project(self, path: str) -> Project:
        """Open an existing project."""
        project = Project.load(path)
        self._current_project = project
        self._add_to_recent(project)
        return project
    
    def save_current(self, path: str = None):
        """Save the current project."""
        if not self._current_project:
            raise ValueError("No project open")
        saved_path = self._current_project.save(path)
        self._add_to_recent(self._current_project)
        return saved_path
    
    def close_project(self):
        """Close the current project."""
        if self._current_project:
            self._save_recent()
        self._current_project = None
    
    def list_projects(self) -> list[dict]:
        """List all projects in the projects directory."""
        projects = []
        if os.path.exists(self.projects_dir):
            for root, dirs, files in os.walk(self.projects_dir):
                for f in files:
                    if f.endswith(PROJECT_EXT):
                        path = os.path.join(root, f)
                        try:
                            proj = Project.load(path)
                            projects.append(proj.get_summary())
                        except Exception as e:
                            log.error("Failed to load project %s: %s", path, e)
        return projects
    
    def list_recent(self) -> list[dict]:
        """List recent projects."""
        return self._recent_projects
    
    def delete_project(self, path: str) -> bool:
        """Delete a project file."""
        if os.path.exists(path):
            os.remove(path)
            self._recent_projects = [p for p in self._recent_projects if p.get("path") != path]
            self._save_recent()
            return True
        return False
    
    def _apply_s7_1500_template(self, project: Project):
        """Apply S7-1500 template."""
        project.description = "S7-1500 Projekt mit Standard-Konfiguration"
        
        # Add PLC device
        plc = ProjectDevice(
            name="PLC_1",
            type="s7",
            host="192.168.0.1",
            port=102,
            rack=0,
            slot=1,
            description="S7-1500 CPU",
        )
        project.add_device(plc)
        
        # Add some standard blocks
        main_ob = ProgramBlock(
            name="Main",
            type="OB",
            number=1,
            language="ST",
            code="""// Main Program (OB1)
// Wird zyklisch ausgeführt

// Beispiel: Variablen lesen und verarbeiten
IF "StartButton" THEN
    "Motor" := TRUE;
END_IF;

IF "StopButton" THEN
    "Motor" := FALSE;
END_IF;
""",
            description="Hauptprogramm",
        )
        project.add_block(main_ob)
        
        # Add data block
        db1 = ProgramBlock(
            name="DB_ProcessData",
            type="DB",
            number=1,
            language="ST",
            description="Prozessdaten",
            data={
                "Temperature": {"type": "REAL", "value": 0.0},
                "Pressure": {"type": "REAL", "value": 0.0},
                "MotorRunning": {"type": "BOOL", "value": False},
            },
        )
        project.add_block(db1)
        
        # Add some variables
        project.add_variable(Variable(
            name="StartButton",
            data_type="BOOL",
            address="DB1.DBX0.0",
            device=plc.id,
            description="Start Taster",
            hatype="binary_sensor",
            icon="mdi:play",
        ))
        project.add_variable(Variable(
            name="StopButton",
            data_type="BOOL",
            address="DB1.DBX0.1",
            device=plc.id,
            description="Stop Taster",
            hatype="binary_sensor",
            icon="mdi:stop",
        ))
        project.add_variable(Variable(
            name="Motor",
            data_type="BOOL",
            address="DB1.DBX0.2",
            device=plc.id,
            description="Motor Ausgang",
            hatype="switch",
            icon="mdi:engine",
        ))
        project.add_variable(Variable(
            name="Temperature",
            data_type="REAL",
            address="DB1.DBD4",
            device=plc.id,
            description="Prozesstemperatur",
            hatype="sensor",
            unit="°C",
            icon="mdi:thermometer",
        ))
    
    def _apply_logo_template(self, project: Project):
        """Apply LOGO! template."""
        project.description = "LOGO! Projekt mit Modbus TCP"
        
        logo = ProjectDevice(
            name="LOGO_1",
            type="s7",
            host="192.168.0.10",
            port=102,
            rack=1,
            slot=1,
            logo_mode=True,
            description="Siemens LOGO! 8",
        )
        project.add_device(logo)
        
        # LOGO! typical variables
        project.add_variable(Variable(
            name="I1",
            data_type="BOOL",
            address="VM0",
            device=logo.id,
            description="Eingang I1",
            hatype="binary_sensor",
        ))
        project.add_variable(Variable(
            name="Q1",
            data_type="BOOL",
            address="VM512",
            device=logo.id,
            description="Ausgang Q1",
            hatype="switch",
        ))
    
    def _apply_modbus_template(self, project: Project):
        """Apply Modbus template."""
        project.description = "Modbus TCP Projekt"
        
        device = ProjectDevice(
            name="Modbus_Device",
            type="modbus",
            host="192.168.1.100",
            port=502,
            unit_id=1,
            description="Modbus TCP Gerät",
        )
        project.add_device(device)
        
        project.add_variable(Variable(
            name="Temperature",
            data_type="INT",
            address="40001",
            device=device.id,
            description="Temperatur Sensor",
            hatype="sensor",
            unit="°C",
            icon="mdi:thermometer",
        ))
    
    def _add_to_recent(self, project: Project):
        """Add project to recent list."""
        if not project.file_path:
            return
        
        # Remove if already exists
        self._recent_projects = [
            p for p in self._recent_projects
            if p.get("path") != project.file_path
        ]
        
        # Add to beginning
        self._recent_projects.insert(0, {
            "name": project.name,
            "path": project.file_path,
            "modified": project.modified,
        })
        
        # Keep only last 10
        self._recent_projects = self._recent_projects[:10]
        self._save_recent()
    
    def _load_recent(self):
        """Load recent projects list."""
        recent_file = os.path.join(self.projects_dir, ".recent.json")
        if os.path.exists(recent_file):
            try:
                with open(recent_file, "r") as fh:
                    self._recent_projects = json.load(fh)
            except Exception:
                self._recent_projects = []
    
    def _save_recent(self):
        """Save recent projects list."""
        os.makedirs(self.projects_dir, exist_ok=True)
        recent_file = os.path.join(self.projects_dir, ".recent.json")
        try:
            with open(recent_file, "w") as fh:
                json.dump(self._recent_projects, fh, indent=2)
        except Exception as e:
            log.error("Failed to save recent projects: %s", e)


# Global project manager
_project_manager: Optional[ProjectManager] = None


def get_project_manager(projects_dir: str = None) -> ProjectManager:
    """Get or create the global project manager."""
    global _project_manager
    if _project_manager is None:
        _project_manager = ProjectManager(projects_dir)
    return _project_manager


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python -m b3nb0x_plc.project <command> [args]")
        print("Commands:")
        print("  create <name>     - Create new project")
        print("  list              - List all projects")
        print("  info <file>       - Show project info")
        sys.exit(1)
    
    pm = get_project_manager()
    cmd = sys.argv[1]
    
    if cmd == "create":
        name = sys.argv[2] if len(sys.argv) > 2 else "New Project"
        template = sys.argv[3] if len(sys.argv) > 3 else "empty"
        proj = pm.create_project(name, template=template)
        path = os.path.join(pm.projects_dir, f"{name}{PROJECT_EXT}")
        proj.save(path)
        print(f"✅ Projekt erstellt: {path}")
        print(f"   Name: {proj.name}")
        print(f"   Geräte: {len(proj.devices)}")
        print(f"   Blöcke: {len(proj.blocks)}")
        print(f"   Variablen: {len(proj.variables)}")
    
    elif cmd == "list":
        projects = pm.list_projects()
        print(f"📁 Projekte ({len(projects)}):\n")
        for p in projects:
            print(f"  📄 {p['name']}")
            print(f"     Version: {p['version']}, Geräte: {p['stats']['devices']}")
            print(f"     Pfad: {p['file_path']}")
            print()
    
    elif cmd == "info":
        path = sys.argv[2]
        proj = Project.load(path)
        summary = proj.get_summary()
        print(f"📋 Projekt: {summary['name']}")
        print(f"   ID: {summary['id']}")
        print(f"   Version: {summary['version']}")
        print(f"   Autor: {summary['author']}")
        print(f"   Erstellt: {summary['created']}")
        print(f"   Geändert: {summary['modified']}")
        print(f"\n   Geräte ({summary['stats']['devices']}):")
        for d in proj.devices:
            print(f"     - {d.name} ({d.type} @ {d.host}:{d.port})")
        print(f"\n   Blöcke ({summary['stats']['blocks']}):")
        for b in proj.blocks:
            print(f"     - {b.type}{b.number}: {b.name} ({b.language})")
        print(f"\n   Variablen ({summary['stats']['variables']}):")
        for v in proj.variables:
            print(f"     - {v.name}: {v.data_type} @ {v.address}")
