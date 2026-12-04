"""Soft-SPS simulator: a Modbus TCP server holding configured registers,
plus an in-memory S7 VM image for offline development.

Usage: python -m b3nb0x_plc.sim [--modbus-port 1502]
"""
from __future__ import annotations

import argparse
import asyncio
import random
import threading
import time


class SimMemory:
    def __init__(self):
        self.holding: dict[int, int] = {100: 1234, 101: 2300}
        self.coils: dict[int, bool] = {}
        self.vm: bytearray = bytearray(850)  # LOGO! VM image
        self.lock = threading.Lock()

    def tick(self):
        while True:
            time.sleep(1.0)
            with self.lock:
                for addr in list(self.holding):
                    self.holding[addr] = (self.holding[addr]
                                          + random.randint(-2, 2)) & 0xFFFF
                self.vm[0] = random.randint(0, 1)


def run_modbus_server(memory: SimMemory, port: int):
    """Start a Modbus TCP server on a dedicated asyncio loop (blocking)."""
    from pymodbus.server import ModbusTcpServer
    from pymodbus.datastore import (ModbusServerContext, ModbusDeviceContext,
                                    ModbusSparseDataBlock)

    def build_block() -> ModbusSparseDataBlock:
        with memory.lock:
            values = dict(memory.holding)
            for addr, on in memory.coils.items():
                values[addr] = 1 if on else 0
        return ModbusSparseDataBlock(values)

    block = build_block()
    device = ModbusDeviceContext(hr=block, co=block)
    context = ModbusServerContext(devices=device, single=True)

    loop = asyncio.new_event_loop()

    def resync():
        """Periodically push simulated values into the server datastore."""
        while True:
            time.sleep(1.0)
            block.simdata.clear()
            with memory.lock:
                for addr, val in memory.holding.items():
                    block.simdata.append(_simdata(addr, val))

    threading.Thread(target=resync, daemon=True).start()
    threading.Thread(target=memory.tick, daemon=True).start()

    print(f"sim: modbus tcp on 127.0.0.1:{port}")
    loop.run_until_complete(_serve(context, port))


def _simdata(addr: int, val: int):
    from pymodbus.simulator.simdata import SimData, DataType
    return SimData(addr, values=[val], datatype=DataType.REGISTERS)


async def _serve(context, port: int):
    from pymodbus.server import ModbusTcpServer
    srv = ModbusTcpServer(context=context, address=("127.0.0.1", port))
    await srv.serve_forever()


def main():
    ap = argparse.ArgumentParser(prog="b3nb0x-plc-sim",
                                 description="Soft-SPS simulator")
    ap.add_argument("--modbus-port", type=int, default=1502)
    ap.add_argument("--s7-vm-file",
                    help="optional file backing the S7 VM image")
    args = ap.parse_args()
    mem = SimMemory()
    run_modbus_server(mem, args.modbus_port)


if __name__ == "__main__":
    main()
