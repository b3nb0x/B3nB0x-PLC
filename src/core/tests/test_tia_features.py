"""Tests for TIA Portal alternative features (Steps 1-4).

Tests for:
- Step 1: Project Management (already tested in test_project.py)
- Step 2: Hardware Configurator
- Step 3: LAD Editor
- Step 4: Online Diagnostics
"""
import unittest


class TestHardwareConfig(unittest.TestCase):
    """Test hardware configurator (Step 2)."""
    
    def test_import(self):
        """Test that hardware_config can be imported."""
        from b3nb0x_plc.hardware_config import (
            DEVICE_LIBRARY, DeviceTemplate, Rack, RackSlot,
            get_hardware_config_html, handle_hardware_api
        )
        self.assertIsNotNone(DEVICE_LIBRARY)
        self.assertGreater(len(DEVICE_LIBRARY), 0)
    
    def test_device_library(self):
        """Test device library contents."""
        from b3nb0x_plc.hardware_config import DEVICE_LIBRARY
        
        # Check we have various device types
        types = set(d.type for d in DEVICE_LIBRARY)
        self.assertIn("plc", types)
        self.assertIn("gateway", types)
        
        # Check we have different protocols
        protocols = set(d.protocol for d in DEVICE_LIBRARY)
        self.assertIn("s7", protocols)
        self.assertIn("modbus", protocols)
        
        # Check we have S7-1500 family
        s7_1500 = [d for d in DEVICE_LIBRARY if d.family == "S7-1500"]
        self.assertGreater(len(s7_1500), 0)
        
        # Check we have LOGO!
        logo = [d for d in DEVICE_LIBRARY if "LOGO" in d.family]
        self.assertGreater(len(logo), 0)
    
    def test_rack(self):
        """Test rack configuration."""
        from b3nb0x_plc.hardware_config import Rack, RackSlot, DeviceTemplate
        
        rack = Rack(rack_number=0, name="Test Rack", max_slots=4)
        self.assertEqual(len(rack.slots), 4)
        
        # Add device
        device = DeviceTemplate(
            id="test", name="Test", manufacturer="Test",
            type="plc", family="Test", description="Test",
            icon="🔷", protocol="s7", default_port=102,
            rack_slots=1,
        )
        success = rack.add_device(1, device, "inst-1")
        self.assertTrue(success)
        self.assertIsNotNone(rack.slots[0].device)
        
        # Try to add to occupied slot
        success = rack.add_device(1, device, "inst-2")
        self.assertFalse(success)
        
        # Remove device
        success = rack.remove_device("inst-1")
        self.assertTrue(success)
        self.assertIsNone(rack.slots[0].device)
    
    def test_api_library(self):
        """Test hardware API library endpoint."""
        from b3nb0x_plc.hardware_config import handle_hardware_api
        
        status, data = handle_hardware_api("/api/hardware/library", "GET", {})
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertGreater(len(data["devices"]), 0)


class TestLadEditor(unittest.TestCase):
    """Test LAD editor (Step 3)."""
    
    def test_import(self):
        """Test that lad_editor can be imported."""
        from b3nb0x_plc.lad_editor import (
            LadProgram, LadRung, LadElement, ElementType,
            ELEMENT_LIBRARY, get_lad_editor_html, handle_lad_api,
            generate_lad_svg
        )
        self.assertIsNotNone(LadProgram)
        self.assertGreater(len(ELEMENT_LIBRARY), 0)
    
    def test_lad_program(self):
        """Test LAD program creation."""
        from b3nb0x_plc.lad_editor import LadProgram, LadRung, LadElement, ElementType
        
        prog = LadProgram(name="Test Program")
        rung = prog.add_rung()
        self.assertEqual(len(prog.rungs), 1)
        
        # Add elements
        rung.elements.append(LadElement(
            type=ElementType.CONTACT_NO,
            rung=0, position=0,
            name="Start", address="I0.0"
        ))
        rung.elements.append(LadElement(
            type=ElementType.COIL,
            rung=0, position=1,
            name="Motor", address="Q0.0"
        ))
        
        self.assertEqual(len(rung.elements), 2)
    
    def test_st_export(self):
        """Test ST export from LAD."""
        from b3nb0x_plc.lad_editor import LadProgram, LadElement, ElementType
        
        prog = LadProgram(name="TestExport")
        prog.variables = {"Motor": {"type": "BOOL"}}
        rung = prog.add_rung()
        rung.elements = [
            LadElement(type=ElementType.CONTACT_NO, rung=0, position=0, name="Start", address="I0.0"),
            LadElement(type=ElementType.COIL, rung=0, position=1, name="Motor", address="Q0.0"),
        ]
        
        st = prog.to_st()
        self.assertIn("PROGRAM TestExport", st)
        self.assertIn("Motor := Start;", st)
        self.assertIn("END_PROGRAM", st)
    
    def test_svg_generation(self):
        """Test SVG generation."""
        from b3nb0x_plc.lad_editor import LadProgram, LadElement, ElementType, generate_lad_svg
        
        prog = LadProgram(name="SVG Test")
        rung = prog.add_rung()
        rung.elements = [
            LadElement(type=ElementType.CONTACT_NO, rung=0, position=0, name="I1", address="I0.0", x=100, y=50),
            LadElement(type=ElementType.COIL, rung=0, position=1, name="Q1", address="Q0.0", x=200, y=50),
        ]
        
        svg = generate_lad_svg(prog)
        self.assertIn("<line", svg)
        self.assertIn("lad-rail", svg)
        self.assertIn("lad-element", svg)
    
    def test_api_export_st(self):
        """Test ST export API."""
        from b3nb0x_plc.lad_editor import handle_lad_api, LadProgram
        
        prog = LadProgram(name="API Test")
        status, data = handle_lad_api("/api/lad/export-st", "POST", prog.to_dict())
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertIn("st_code", data)


class TestOnlineDiagnostics(unittest.TestCase):
    """Test online diagnostics (Step 4)."""
    
    def test_import(self):
        """Test that online_diag can be imported."""
        from b3nb0x_plc.online_diag import (
            OnlineDiagnostics, WatchTable, WatchVariable,
            DeviceStatus, ConnectionState, VariableState,
            get_online_diag_html, handle_online_api, get_diagnostics
        )
        self.assertIsNotNone(OnlineDiagnostics)
    
    def test_watch_table(self):
        """Test watch table operations."""
        from b3nb0x_plc.online_diag import WatchTable, WatchVariable, VariableState
        
        wt = WatchTable()
        
        # Add variable
        var = WatchVariable(
            name="Temp",
            address="DB1.DBD0",
            data_type="REAL",
            device_id="plc-1",
        )
        wt.add_variable(var)
        self.assertEqual(len(wt.variables), 1)
        
        # Update value
        wt.update_variable(var.id, 23.5)
        self.assertEqual(var.value, 23.5)
        
        # Force variable
        wt.force_variable(var.id, 100.0)
        self.assertEqual(var.state, VariableState.FORCED)
        self.assertEqual(var.forced_value, 100.0)
        
        # Unforce
        wt.unforce_variable(var.id)
        self.assertEqual(var.state, VariableState.NORMAL)
        
        # Remove
        wt.remove_variable(var.id)
        self.assertEqual(len(wt.variables), 0)
    
    def test_device_status(self):
        """Test device status management."""
        from b3nb0x_plc.online_diag import OnlineDiagnostics, DeviceStatus, ConnectionState
        
        diag = OnlineDiagnostics()
        
        dev = DeviceStatus(
            device_id="test-1",
            device_name="Test PLC",
            host="192.168.1.1",
            port=102,
            protocol="s7",
        )
        diag.add_device(dev)
        
        # Connect
        diag.connect_device("test-1")
        self.assertEqual(dev.state, ConnectionState.ONLINE)
        
        # Get status
        status = diag.get_device_status("test-1")
        self.assertIsNotNone(status)
        self.assertEqual(status["state"], "online")
        
        # Disconnect
        diag.disconnect_device("test-1")
        self.assertEqual(dev.state, ConnectionState.OFFLINE)
    
    def test_monitoring(self):
        """Test monitoring start/stop."""
        from b3nb0x_plc.online_diag import OnlineDiagnostics, DeviceStatus, ConnectionState, WatchVariable
        
        diag = OnlineDiagnostics()
        
        dev = DeviceStatus(
            device_id="mon-1",
            device_name="Monitor Test",
            host="127.0.0.1",
            port=5020,
            protocol="modbus",
            state=ConnectionState.ONLINE,
        )
        diag.add_device(dev)
        
        var = WatchVariable(
            name="Test",
            address="40001",
            data_type="INT",
            device_id="mon-1",
        )
        diag.watch_table.add_variable(var)
        dev.variables.append(var.id)
        
        # Start monitoring
        diag.start_monitoring(0.1)
        self.assertTrue(diag._running)
        
        # Let it run briefly
        import time
        time.sleep(0.3)
        
        # Stop
        diag.stop_monitoring()
        self.assertFalse(diag._running)
    
    def test_summary(self):
        """Test diagnostics summary."""
        from b3nb0x_plc.online_diag import OnlineDiagnostics, DeviceStatus, ConnectionState
        
        diag = OnlineDiagnostics()
        diag.add_device(DeviceStatus(
            device_id="s1", device_name="S1", host="1.1.1.1",
            port=102, protocol="s7", state=ConnectionState.ONLINE
        ))
        diag.add_device(DeviceStatus(
            device_id="s2", device_name="S2", host="2.2.2.2",
            port=102, protocol="s7", state=ConnectionState.OFFLINE
        ))
        
        summary = diag.get_summary()
        self.assertEqual(summary["devices"]["total"], 2)
        self.assertEqual(summary["devices"]["online"], 1)
        self.assertEqual(summary["devices"]["offline"], 1)
    
    def test_api(self):
        """Test online diagnostics API."""
        from b3nb0x_plc.online_diag import handle_online_api, get_diagnostics
        
        from b3nb0x_plc.online_diag import DeviceStatus, ConnectionState
        diag = get_diagnostics()
        # the singleton's network scan finds nothing in CI/containers: register a device ourselves
        diag.add_device(DeviceStatus(
            device_id="api-test", device_name="API", host="1.1.1.1",
            port=102, protocol="s7", state=ConnectionState.ONLINE))
        
        # Get watch table
        status, data = handle_online_api("/api/online/watch", "GET", {}, diag)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        
        # Get devices
        status, data = handle_online_api("/api/online/devices", "GET", {}, diag)
        self.assertEqual(status, 200)
        self.assertGreater(len(data["devices"]), 0)
        
        # Get summary
        status, data = handle_online_api("/api/online/summary", "GET", {}, diag)
        self.assertEqual(status, 200)
        self.assertIn("summary", data)


class TestIntegration(unittest.TestCase):
    """Integration tests for all TIA features."""
    
    def test_web_ui_routes(self):
        """Test that web_ui has all new routes."""
        from b3nb0x_plc import web_ui
        # Check the handler has the methods
        self.assertTrue(hasattr(web_ui.WebUIHandler, 'do_GET'))
        self.assertTrue(hasattr(web_ui.WebUIHandler, 'do_POST'))
    
    def test_all_modules_importable(self):
        """Test that all new modules can be imported."""
        from b3nb0x_plc import project
        from b3nb0x_plc import project_ui
        from b3nb0x_plc import hardware_config
        from b3nb0x_plc import lad_editor
        from b3nb0x_plc import online_diag
        
        self.assertIsNotNone(project)
        self.assertIsNotNone(project_ui)
        self.assertIsNotNone(hardware_config)
        self.assertIsNotNone(lad_editor)
        self.assertIsNotNone(online_diag)


if __name__ == "__main__":
    unittest.main()
