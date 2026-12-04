"""Tests for ST parser + soft runtime."""
import unittest

from b3nb0x_plc_eng.runtime import SoftRuntime
from b3nb0x_plc_eng.st_parser import parse_st, STSyntaxError


class TestParser(unittest.TestCase):
    def test_simple_assign(self):
        ast = parse_st("x := 1 + 2 * 3;")
        self.assertEqual(ast[0].kind, "assign")

    def test_if_syntax(self):
        ast = parse_st("IF a > 5 THEN b := 1; ELSE b := 0; END_IF")
        self.assertEqual(ast[0].kind, "if")

    def test_bad_token(self):
        with self.assertRaises(STSyntaxError):
            parse_st("x := @;")


class TestRuntime(unittest.TestCase):
    def test_arithmetic_precedence(self):
        rt = SoftRuntime()
        rt.load("y := 1 + 2 * 3;")
        rt.step(0.1)
        self.assertEqual(rt.image["Y"], 7)

    def test_if_else(self):
        rt = SoftRuntime()
        rt.load("IF temp > 20 THEN heater := FALSE; ELSE heater := TRUE; END_IF")
        rt.set("temp", 25)
        rt.step(0.1)
        self.assertIs(rt.image["HEATER"], False)
        rt.set("temp", 10)
        rt.step(0.1)
        self.assertIs(rt.image["HEATER"], True)

    def test_logic_and_cmp(self):
        rt = SoftRuntime()
        rt.load("pump := start AND NOT fault AND level >= 3;")
        rt.set("start", True)
        rt.set("fault", False)
        rt.set("level", 5)
        rt.step(0.1)
        self.assertIs(rt.image["PUMP"], True)
        rt.set("level", 1)
        rt.step(0.1)
        self.assertIs(rt.image["PUMP"], False)

    def test_mod_and_div(self):
        rt = SoftRuntime()
        rt.load("a := 10 MOD 3; b := 10 / 4;")
        rt.step(0.1)
        self.assertEqual(rt.image["A"], 1)
        self.assertEqual(rt.image["B"], 2.5)

    def test_threaded_cycle(self):
        rt = SoftRuntime(cycle_ms=20)
        rt.load("counter := counter + 1;")
        rt.set("counter", 0)
        rt.start()
        import time
        time.sleep(0.25)
        rt.stop()
        self.assertGreaterEqual(rt.image["COUNTER"], 5)
        self.assertLessEqual(rt.image["COUNTER"], 30)


if __name__ == "__main__":
    unittest.main()
