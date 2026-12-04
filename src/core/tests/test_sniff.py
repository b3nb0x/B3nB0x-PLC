"""Tests for the VM sniffer (logic only, no hardware)."""
import unittest

from b3nb0x_plc.sniff import yaml_snippet, VM_SIZE


class TestSniffer(unittest.TestCase):
    def test_yaml_snippet_format(self):
        s = yaml_snippet("VM42", 42, 0, 1)
        self.assertIn('name: "VM42"', s)
        self.assertIn('offset: 42', s)
        self.assertIn('area: "VM"', s)
        self.assertIn("# 0 -> 1", s)

    def test_vm_size_covers_logo8(self):
        # LOGO! 8 VM: 850 bytes (0..849)
        self.assertEqual(VM_SIZE, 850)


if __name__ == "__main__":
    unittest.main()
