"""Tests for project management (project.py)."""
import json
import os
import tempfile
import unittest

from b3nb0x_plc.project import (
    Project,
    ProjectDevice,
    ProgramBlock,
    Variable,
    ProjectManager,
    get_project_manager,
    PROJECT_EXT,
)


class TestProjectDevice(unittest.TestCase):
    """Test ProjectDevice."""

    def test_create_device(self):
        dev = ProjectDevice(
            name="PLC_1",
            type="s7",
            host="192.168.1.1",
            port=102,
        )
        self.assertEqual(dev.name, "PLC_1")
        self.assertEqual(dev.type, "s7")
        self.assertEqual(dev.host, "192.168.1.1")
        self.assertTrue(dev.id)

    def test_to_b3nb0x_plc_config_s7(self):
        dev = ProjectDevice(
            name="PLC_1",
            type="s7",
            host="192.168.1.1",
            rack=0,
            slot=1,
        )
        cfg = dev.to_b3nb0x_plc_config()
        self.assertEqual(cfg["name"], "PLC_1")
        self.assertEqual(cfg["type"], "s7")
        self.assertEqual(cfg["rack"], 0)
        self.assertEqual(cfg["slot"], 1)

    def test_to_b3nb0x_plc_config_logo(self):
        dev = ProjectDevice(
            name="LOGO_1",
            type="s7",
            host="192.168.1.10",
            logo_mode=True,
        )
        cfg = dev.to_b3nb0x_plc_config()
        self.assertTrue(cfg["logo_mode"])

    def test_to_b3nb0x_plc_config_modbus(self):
        dev = ProjectDevice(
            name="Modbus_1",
            type="modbus",
            host="192.168.1.100",
            port=502,
            unit_id=5,
        )
        cfg = dev.to_b3nb0x_plc_config()
        self.assertEqual(cfg["unit_id"], 5)

    def test_serialization(self):
        dev = ProjectDevice(name="Test", type="s7", host="1.2.3.4")
        d = dev.to_dict()
        dev2 = ProjectDevice.from_dict(d)
        self.assertEqual(dev.id, dev2.id)
        self.assertEqual(dev.name, dev2.name)


class TestProgramBlock(unittest.TestCase):
    """Test ProgramBlock."""

    def test_create_block(self):
        block = ProgramBlock(
            name="Main",
            type="OB",
            number=1,
            language="ST",
            code="// Test code",
        )
        self.assertEqual(block.name, "Main")
        self.assertEqual(block.type, "OB")
        self.assertEqual(block.language, "ST")

    def test_update_modified(self):
        block = ProgramBlock(name="Test", type="FC", number=1)
        old_modified = block.modified
        block.update_modified()
        self.assertNotEqual(block.modified, old_modified)


class TestVariable(unittest.TestCase):
    """Test Variable/Tag."""

    def test_create_variable(self):
        var = Variable(
            name="Temperature",
            data_type="REAL",
            address="DB1.DBD0",
            device="dev1",
        )
        self.assertEqual(var.name, "Temperature")
        self.assertEqual(var.data_type, "REAL")

    def test_to_b3nb0x_plc_register(self):
        var = Variable(
            name="Temp",
            data_type="REAL",
            address="DB1.DBD4",
            hatype="sensor",
            unit="°C",
        )
        reg = var.to_b3nb0x_plc_register()
        self.assertEqual(reg["name"], "Temp")
        self.assertEqual(reg["kind"], "real")
        self.assertEqual(reg["unit"], "°C")
        self.assertEqual(reg["hatype"], "sensor")

    def test_address_parsing_db(self):
        var = Variable(name="Test", data_type="BOOL", address="DB1.DBX0.0")
        self.assertEqual(var._parse_address(), 0)
        
        var2 = Variable(name="Test", data_type="INT", address="DB1.DBW10")
        self.assertEqual(var2._parse_address(), 10)

    def test_address_parsing_io(self):
        var = Variable(name="Test", data_type="BOOL", address="%I0.0")
        self.assertEqual(var._parse_address(), 0)
        
        var2 = Variable(name="Test", data_type="INT", address="%IW4")
        self.assertEqual(var2._parse_address(), 4)


class TestProject(unittest.TestCase):
    """Test Project."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.project = Project(name="Test Project", author="Test Author")

    def test_create_project(self):
        self.assertEqual(self.project.name, "Test Project")
        self.assertEqual(self.project.author, "Test Author")
        self.assertTrue(self.project.id)
        self.assertEqual(len(self.project.devices), 0)

    def test_add_device(self):
        dev = ProjectDevice(name="PLC_1", type="s7", host="192.168.1.1")
        self.project.add_device(dev)
        self.assertEqual(len(self.project.devices), 1)
        self.assertEqual(self.project.get_device(dev.id), dev)

    def test_remove_device(self):
        dev = ProjectDevice(name="PLC_1", type="s7", host="192.168.1.1")
        self.project.add_device(dev)
        self.project.remove_device(dev.id)
        self.assertEqual(len(self.project.devices), 0)

    def test_add_block(self):
        block = ProgramBlock(name="Main", type="OB", number=0)
        self.project.add_block(block)
        self.assertEqual(len(self.project.blocks), 1)
        self.assertEqual(block.number, 1)  # Auto-assigned

    def test_add_variable(self):
        var = Variable(name="Temp", data_type="REAL", address="DB1.DBD0")
        self.project.add_variable(var)
        self.assertEqual(len(self.project.variables), 1)

    def test_save_load(self):
        # Add some content
        dev = ProjectDevice(name="PLC_1", type="s7", host="192.168.1.1")
        self.project.add_device(dev)
        
        block = ProgramBlock(name="Main", type="OB", number=1, code="// Test")
        self.project.add_block(block)
        
        var = Variable(name="Temp", data_type="REAL", address="DB1.DBD0", device=dev.id)
        self.project.add_variable(var)
        
        # Save
        path = os.path.join(self.tmpdir, f"test{PROJECT_EXT}")
        self.project.save(path)
        self.assertTrue(os.path.exists(path))
        
        # Load
        loaded = Project.load(path)
        self.assertEqual(loaded.name, self.project.name)
        self.assertEqual(len(loaded.devices), 1)
        self.assertEqual(len(loaded.blocks), 1)
        self.assertEqual(len(loaded.variables), 1)

    def test_to_b3nb0x_plc_config(self):
        dev = ProjectDevice(name="PLC_1", type="s7", host="192.168.1.1")
        self.project.add_device(dev)
        
        var = Variable(
            name="Temp",
            data_type="REAL",
            address="DB1.DBD0",
            device=dev.id,
            hatype="sensor",
        )
        self.project.add_variable(var)
        
        config = self.project.to_b3nb0x_plc_config()
        self.assertIn("mqtt", config)
        self.assertIn("devices", config)
        self.assertEqual(len(config["devices"]), 1)
        self.assertEqual(len(config["devices"][0]["registers"]), 1)

    def test_get_summary(self):
        self.project.add_device(ProjectDevice(name="Dev1", type="s7", host="1.1.1.1"))
        summary = self.project.get_summary()
        self.assertEqual(summary["name"], "Test Project")
        self.assertEqual(summary["stats"]["devices"], 1)


class TestProjectManager(unittest.TestCase):
    """Test ProjectManager."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.pm = ProjectManager(self.tmpdir)

    def test_create_project_empty(self):
        proj = self.pm.create_project("Test", template="empty")
        self.assertEqual(proj.name, "Test")
        self.assertEqual(len(proj.devices), 0)

    def test_create_project_s7_1500(self):
        proj = self.pm.create_project("S7 Project", template="s7_1500")
        self.assertGreater(len(proj.devices), 0)
        self.assertGreater(len(proj.blocks), 0)
        self.assertGreater(len(proj.variables), 0)
        
        # Check device
        dev = proj.devices[0]
        self.assertEqual(dev.type, "s7")
        self.assertEqual(dev.name, "PLC_1")

    def test_create_project_logo(self):
        proj = self.pm.create_project("LOGO Project", template="logo")
        self.assertGreater(len(proj.devices), 0)
        dev = proj.devices[0]
        self.assertTrue(dev.logo_mode)

    def test_create_project_modbus(self):
        proj = self.pm.create_project("Modbus Project", template="modbus")
        self.assertGreater(len(proj.devices), 0)
        dev = proj.devices[0]
        self.assertEqual(dev.type, "modbus")

    def test_save_and_open(self):
        proj = self.pm.create_project("Test", template="s7_1500")
        path = os.path.join(self.tmpdir, f"test{PROJECT_EXT}")
        proj.save(path)
        
        # Open with new manager
        pm2 = ProjectManager(self.tmpdir)
        loaded = pm2.open_project(path)
        self.assertEqual(loaded.name, "Test")

    def test_recent_projects(self):
        # Create and save projects via manager
        proj = self.pm.create_project("Test1")
        path = os.path.join(self.tmpdir, "test1.plcproj")
        self.pm._current_project = proj
        self.pm.save_current(path)
        
        proj2 = self.pm.create_project("Test2")
        path2 = os.path.join(self.tmpdir, "test2.plcproj")
        self.pm._current_project = proj2
        self.pm.save_current(path2)
        
        recent = self.pm.list_recent()
        self.assertEqual(len(recent), 2)
        self.assertEqual(recent[0]["name"], "Test2")  # Most recent first

    def test_list_projects(self):
        # Create some projects
        for i in range(3):
            proj = self.pm.create_project(f"Project{i}")
            path = os.path.join(self.tmpdir, f"proj{i}{PROJECT_EXT}")
            proj.save(path)
        
        projects = self.pm.list_projects()
        self.assertEqual(len(projects), 3)

    def test_delete_project(self):
        proj = self.pm.create_project("ToDelete")
        path = os.path.join(self.tmpdir, "delete.plcproj")
        proj.save(path)
        
        self.assertTrue(os.path.exists(path))
        self.pm.delete_project(path)
        self.assertFalse(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
