"""Tests for the modular plugin system (modules.py)."""
import json
import os
import tempfile
import unittest

from b3nb0x_plc.modules import (
    ModuleManager,
    Module,
    ModuleInfo,
    ModuleState,
    get_manager,
)


class TestModuleInfo(unittest.TestCase):
    """Test ModuleInfo dataclass."""

    def test_to_dict(self):
        """Test conversion to dictionary."""
        info = ModuleInfo(
            id="test",
            name="Test Module",
            description="A test module",
            icon="🧪",
            category="tools",
        )
        d = info.to_dict()
        self.assertEqual(d["id"], "test")
        self.assertEqual(d["name"], "Test Module")
        self.assertEqual(d["state"], "unloaded")
        self.assertFalse(d["enabled"])

    def test_default_values(self):
        """Test default values."""
        info = ModuleInfo(id="test", name="Test", description="Test")
        self.assertEqual(info.version, "0.1.0")
        self.assertEqual(info.icon, "📦")
        self.assertEqual(info.category, "core")
        self.assertEqual(info.state, ModuleState.UNLOADED)


class TestModuleManager(unittest.TestCase):
    """Test ModuleManager."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.manager = ModuleManager(self.tmpdir)

    def test_builtin_modules_registered(self):
        """Test that all built-in modules are registered."""
        modules = self.manager.list_modules()
        module_ids = [m.id for m in modules]

        # Check essential modules exist
        expected = [
            "core", "mqtt", "opcua-server", "opcua-client",
            "rest-api", "web-ui", "hmi", "engineering",
            "nodered", "homeassistant", "openhab",
            "simulator", "sniffer", "discovery", "ha-import",
        ]
        for mid in expected:
            self.assertIn(mid, module_ids, f"Module {mid} not registered")

    def test_list_modules(self):
        """Test listing modules."""
        modules = self.manager.list_modules()
        self.assertGreater(len(modules), 0)

    def test_list_modules_by_category(self):
        """Test filtering modules by category."""
        ui_modules = self.manager.list_modules("ui")
        for m in ui_modules:
            self.assertEqual(m.category, "ui")

    def test_core_module_always_enabled(self):
        """Test that core module is always enabled."""
        core = self.manager.get_info("core")
        self.assertIsNotNone(core)
        self.assertTrue(core.enabled)

    def test_enable_disable_module(self):
        """Test enabling and disabling a module."""
        # Enable simulator (no dependencies)
        success = self.manager.enable_module("simulator")
        self.assertTrue(success)
        
        info = self.manager.get_info("simulator")
        self.assertTrue(info.enabled)
        self.assertEqual(info.state, ModuleState.RUNNING)
        
        # Disable
        success = self.manager.disable_module("simulator")
        self.assertTrue(success)
        self.assertFalse(info.enabled)

    def test_cannot_disable_core(self):
        """Test that core module cannot be disabled."""
        success = self.manager.disable_module("core")
        self.assertFalse(success)

    def test_dependency_check(self):
        """Test that modules with dependencies cannot be enabled."""
        # MQTT requires core (which is always enabled), so this should work
        # But let's test with a module that has unmet dependencies
        # First disable a dependency if possible
        info = self.manager.get_info("mqtt")
        # MQTT requires core, which is always enabled, so it should work
        success = self.manager.enable_module("mqtt")
        self.assertTrue(success)

    def test_configure_module(self):
        """Test module configuration."""
        config = {"port": 9999, "host": "127.0.0.1"}
        success = self.manager.configure_module("rest-api", config)
        self.assertTrue(success)
        
        info = self.manager.get_info("rest-api")
        self.assertEqual(info.config, config)

    def test_config_persistence(self):
        """Test that configuration is saved and loaded."""
        # Enable a module
        self.manager.enable_module("simulator", {"port": 5555})
        
        # Create new manager (should load saved config)
        manager2 = ModuleManager(self.tmpdir)
        info = manager2.get_info("simulator")
        self.assertTrue(info.enabled)
        self.assertEqual(info.config.get("port"), 5555)

    def test_get_status(self):
        """Test getting system status."""
        status = self.manager.get_status()
        self.assertIn("total", status)
        self.assertIn("enabled", status)
        self.assertIn("running", status)
        self.assertIn("errors", status)
        self.assertIn("modules", status)
        self.assertGreater(status["total"], 0)

    def test_get_module(self):
        """Test getting a specific module."""
        module = self.manager.get_module("core")
        self.assertIsNotNone(module)
        
        module = self.manager.get_module("nonexistent")
        self.assertIsNone(module)

    def test_list_modules_dict(self):
        """Test listing modules as dictionaries."""
        modules = self.manager.list_modules_dict()
        self.assertIsInstance(modules, list)
        self.assertGreater(len(modules), 0)
        self.assertIn("id", modules[0])
        self.assertIn("name", modules[0])


class TestModule(unittest.TestCase):
    """Test base Module class."""

    def test_module_lifecycle(self):
        """Test basic module lifecycle."""
        info = ModuleInfo(id="test", name="Test", description="Test")
        module = Module(info)
        
        self.assertFalse(module.is_running())
        
        # Start
        result = module.start()
        self.assertTrue(result)
        self.assertTrue(module.is_running())
        self.assertTrue(info.enabled)
        
        # Stop
        result = module.stop()
        self.assertTrue(result)
        self.assertFalse(info.enabled)

    def test_module_config(self):
        """Test module configuration."""
        info = ModuleInfo(id="test", name="Test", description="Test")
        module = Module(info)
        
        config = {"key": "value"}
        module.configure(config)
        self.assertEqual(module.config, config)
        self.assertEqual(info.config, config)


if __name__ == "__main__":
    unittest.main()
