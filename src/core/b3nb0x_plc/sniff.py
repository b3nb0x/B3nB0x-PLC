"""LOGO! VM sniffer: polls the whole VM area and reports changed bytes.

Purpose: find the VM address behind a LOGO! function block without
documentation. Start the sniffer, toggle the input in LOGO!Soft Comfort
(or physically), and the address + YAML snippet is printed.

Usage:
    python -m b3nb0x_plc.sniff --host 192.168.0.10 [--watch VM 500]
"""
from __future__ import annotations

import argparse
import time

from .config import Device

VM_SIZE = 850


def _connect(host: str):
    import snap7
    client = snap7.client.Client()
    client.connect(host, 0x0100, 0x0200)
    return client


def _read_vm(client, size: int) -> bytearray:
    import snap7
    area = snap7.types.Areas.DB
    return bytearray(client.read_area(area, 1, 0, size))


def yaml_snippet(name: str, addr: int, old: int, new: int) -> str:
    return (f'      - {{ name: "{name}", area: "VM", offset: {addr}, '
            f'kind: "bool", hatype: "binary_sensor" }}'
            f'  # {old} -> {new}')


def sniff(host: str, poll_ms: int = 300, max_report: int = 50,
          report_cb=print):
    """Poll VM and report changed bytes as register candidates."""
    client = _connect(host)
    try:
        prev = _read_vm(client, VM_SIZE)
        report_cb(f"baseline read: {VM_SIZE} bytes from {host}")
        found = 0
        while found < max_report:
            time.sleep(poll_ms / 1000.0)
            cur = _read_vm(client, VM_SIZE)
            for addr in range(VM_SIZE):
                if cur[addr] != prev[addr]:
                    old, new = prev[addr], cur[addr]
                    prev[addr] = new
                    found += 1
                    cand = f"VM{addr}"
                    report_cb(f"CHANGE {cand}: {old} -> {new}")
                    report_cb(yaml_snippet(cand, addr, old, new))
                    if found >= max_report:
                        break
    except KeyboardInterrupt:
        report_cb("stopped")
    finally:
        client.disconnect()


def main():
    ap = argparse.ArgumentParser(
        prog="b3nb0x-plc-sniff", description="LOGO! VM address sniffer")
    ap.add_argument("--host", required=True, help="LOGO! IP address")
    ap.add_argument("--poll-ms", type=int, default=300)
    ap.add_argument("--max", type=int, default=50,
                    help="stop after N reported changes")
    args = ap.parse_args()
    sniff(args.host, args.poll_ms, args.max)


if __name__ == "__main__":
    main()
