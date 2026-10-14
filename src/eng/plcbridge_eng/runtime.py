"""Soft-PLC runtime: executes the ST AST with a cycle timer and a
process image (%I, %Q, %M variables)."""
from __future__ import annotations

import threading
import time
from typing import Any

from .st_parser import Node, parse_st, STSyntaxError


class TON:
    """On-delay timer in runtime units (cycles)."""

    def __init__(self):
        self.elapsed = 0.0
        self.running = False

    def step(self, run: bool, preset: float, dt: float) -> bool:
        if not run:
            self.elapsed = 0.0
            self.running = False
            return False
        self.elapsed += dt
        return self.elapsed >= preset


class SoftRuntime:
    """Executes a parsed ST program once per cycle against the image."""

    def __init__(self, cycle_ms: int = 100):
        self.cycle_ms = cycle_ms
        self.image: dict[str, Any] = {}
        self.ast: list[Node] = []
        self._stop = threading.Event()
        self._thread = None
        self.lock = threading.Lock()
        self.status = "stopped"

    def load(self, source: str):
        with self.lock:
            self.ast = parse_st(source)
            self.status = "loaded"

    def set(self, name: str, value: Any):
        with self.lock:
            self.image[name.upper()] = value

    def get_all(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.image)

    def step(self, dt: float):
        with self.lock:
            for node in self.ast:
                self._exec(node)
            return dict(self.image)

    def _exec(self, node: Node):
        if node.kind == "assign":
            self.image[node.value.upper()] = self._eval(node.children[0])
            return
        if node.kind == "if":
            for branch in node.children[0].children:
                if self._eval(branch.children[0]):
                    for stmt in branch.children[1:]:
                        self._exec(stmt)
                    return
            for stmt in node.children[1].children:
                self._exec(stmt)
            return
        raise STSyntaxError(f"cannot execute node {node.kind}")

    def _eval(self, node: Node) -> Any:
        if node.kind == "const":
            return node.value
        if node.kind == "var":
            return self.image.get(node.value.upper(), False)
        if node.kind == "neg":
            return -self._eval(node.children[0])
        if node.kind == "not":
            return not self._eval(node.children[0])
        if node.kind == "logic":
            a, b = (self._eval(c) for c in node.children)
            op = node.value
            if op == "AND":
                return bool(a) and bool(b)
            if op == "OR":
                return bool(a) or bool(b)
            if op == "XOR":
                return bool(a) != bool(b)
        if node.kind == "cmp":
            a, b = (self._eval(c) for c in node.children)
            return {"=": a == b, "<>": a != b, "<": a < b,
                    "<=": a <= b, ">": a > b, ">=": a >= b}[node.value]
        if node.kind == "arith":
            a, b = (self._eval(c) for c in node.children)
            op = node.value
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                return a / b if b != 0 else 0
            if op == "MOD":
                return int(a) % int(b) if b else 0
        raise STSyntaxError(f"cannot evaluate node {node.kind}")

    def start(self):
        if self._thread:
            return
        self._stop.clear()
        self.status = "running"

        def loop():
            dt = self.cycle_ms / 1000.0
            while not self._stop.is_set():
                t0 = time.monotonic()
                try:
                    self.step(dt)
                except Exception as exc:
                    self.status = f"error: {exc}"
                    self._stop.set()
                    return
                elapsed = time.monotonic() - t0
                time.sleep(max(0.0, dt - elapsed))

        self._thread = threading.Thread(target=loop, daemon=True,
                                       name="soft-runtime")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        self.status = "stopped"
