"""Motion/fieldbus integration skeleton: SimoDrive/SINAMICS-Ersatz über
EtherCAT (IgH Master) und Profinet (p-net).

Dieses Modul definiert die Treiber-Schnittstelle und liefert Referenz-
konfigurationen. Die eigentlichen Stacks (IgH EtherCATMaster, p-net)
sind Kernel- bzw. systemnahe Komponenten und werden vom Systemd-Service
`b3nb0x-plc-motion@<profile>` gebunden — nicht in Python nachgebaut.

Profile liegen in /etc/b3nb0x-plc/motion/<profile>.yaml:
    ethercat:
      master: 0
      cycle_us: 1000
      slaves:
        - { name: drive_axis1, vendor: 0x00000000, product: 0x00000000,
            pdo_out: [control_word, target_velocity], pdo_in: [status_word, actual_velocity] }
    profinet:
      device_name: b3nb0x-plc-pn
      vendor_id: 0x0000
      gsdml: /etc/b3nb0x-plc/motion/device.gsdml
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

log = logging.getLogger("b3nb0x_plc.motion")


@dataclass
class DriveState:
    enabled: bool = False
    fault: bool = False
    actual_velocity: float = 0.0
    actual_position: float = 0.0


@dataclass
class DriveCommand:
    enable: bool = False
    target_velocity: float = 0.0
    relative_move: float | None = None


class MotionDriver(ABC):
    """Gemeinsame Schnittstelle für EtherCAT- und Profinet-Antriebe."""

    @abstractmethod
    def read_state(self) -> DriveState: ...

    @abstractmethod
    def write_command(self, cmd: DriveCommand): ...

    @abstractmethod
    def close(self): ...


class EtherCATDriver(MotionDriver):
    """IgH EtherCAT-Master-Anbindung (requires kernel module ethercat,
    configured via /etc/b3nb0x-plc/motion/<profile>.yaml)."""

    def __init__(self, profile: dict):
        self.profile = profile
        self._ms = None
        try:
            import pyecm  # community python wrapper for IgH master
            self._ms = pyecm.Master(profile["ethercat"]["master"])
            self._ms.open()
        except ImportError:
            log.warning("pyecm not installed — EtherCAT driver in "
                        "monitor-only skeleton mode")

    def read_state(self) -> DriveState:
        if self._ms is None:
            return DriveState()
        return DriveState(enabled=True,
                          actual_velocity=self._ms.read_pd_float(
                              "drive_axis1", "actual_velocity"))

    def write_command(self, cmd: DriveCommand):
        if self._ms is None:
            return
        self._ms.write_pd_float("drive_axis1", "target_velocity",
                                cmd.target_velocity)

    def close(self):
        if self._ms is not None:
            self._ms.close()


class ProfinetDriver(MotionDriver):
    """p-net Profinet-Device-Anbindung (https://github.com/rtlabs-com/p-net)."""

    def __init__(self, profile: dict):
        self.profile = profile
        log.info("profinet device %s (gsdml=%s) — p-net binary required",
                 profile["profinet"]["device_name"],
                 profile["profinet"].get("gsdml"))

    def read_state(self) -> DriveState:
        return DriveState()

    def write_command(self, cmd: DriveCommand):
        pass

    def close(self):
        pass


def make_motion_driver(profile: dict) -> MotionDriver:
    if "ethercat" in profile:
        return EtherCATDriver(profile)
    if "profinet" in profile:
        return ProfinetDriver(profile)
    raise ValueError("profile must contain 'ethercat' or 'profinet' section")
