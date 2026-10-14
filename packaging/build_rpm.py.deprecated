#!/usr/bin/env python3
"""Standalone RPM builder for plcbridge — no rpmbuild/fpm required.

Builds a valid RPM v3 package (cpio newc payload, gzip-compressed,
CompressedFileNames) from the repository tree.

Usage: python3 packaging/build_rpm.py [--stage DIR] [--out FILE]
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import os
import pwd
import struct
import sys
import time
from collections import OrderedDict

# ---- tag constants (from rpm/rpmtag.h) ----
T_NAME = 1000
T_VERSION = 1001
T_RELEASE = 1002
T_SUMMARY = 1004
T_DESCRIPTION = 1005
T_BUILDTIME = 1006
T_SIZE = 1009
T_VENDOR = 1011
T_LICENSE = 1014
T_PACKAGER = 1015
T_GROUP = 1016
T_URL = 1020
T_OS = 1021
T_ARCH = 1022
T_POSTIN = 1024
T_PREUN = 1025
T_POSTUN = 1026
T_FILESIZES = 1028
T_FILESTATES = 1029
T_FILEMODES = 1030
T_FILERDEVS = 1033
T_FILEMTIMES = 1034
T_FILEDIGESTS = 1035
T_FILELINKTOS = 1036
T_FILEFLAGS = 1037
T_FILEUSERNAME = 1039
T_FILEGROUPNAME = 1040
T_SOURCERPM = 1044
T_ARCHIVESIZE = 1046
T_PROVIDENAME = 1047
T_REQUIREFLAGS = 1048
T_REQUIRENAME = 1049
T_REQUIREVERSION = 1050
T_PROVIDEFLAGS = 1112
T_PROVIDEVERSION = 1113
T_DIRINDEXES = 1116
T_BASENAMES = 1117
T_DIRNAMES = 1118
T_PAYLOADFORMAT = 1124
T_PAYLOADCOMPRESSOR = 1125
T_PAYLOADFLAGS = 1126

# signature tags
S_SIZE = 1000
S_MD5 = 1004
S_PAYLOADSIZE = 1007
S_SHA1 = 269

RPM_INT8 = 2
RPM_INT16 = 3
RPM_INT32 = 4
RPM_STRING = 6
RPM_BIN = 7
RPM_STRING_ARRAY = 8
RPM_I18NSTRING = 9

# dependency flags
RPMSENSE_LESS = 1 << 1
RPMSENSE_GREATER = 1 << 2
RPMSENSE_EQUAL = 1 << 3


class Header:
    """One RPM header section (index + data)."""

    def __init__(self):
        self.entries: list[tuple[int, int, bytes, int]] = []

    def add(self, tag: int, typ: int, data: bytes, count: int):
        self.entries.append((tag, typ, data, count))

    def add_string(self, tag, s: str):
        self.add(tag, RPM_STRING, s.encode() + b"\x00", 1)

    def add_i18n(self, tag, s: str):
        self.add(tag, RPM_I18NSTRING, s.encode() + b"\x00", 1)

    def add_int32(self, tag, values):
        if isinstance(values, int):
            values = [values]
        self.add(tag, RPM_INT32, b"".join(struct.pack(">I", v) for v in values), len(values))

    def add_int16(self, tag, values):
        if isinstance(values, int):
            values = [values]
        self.add(tag, RPM_INT16, b"".join(struct.pack(">H", v) for v in values), len(values))

    def add_int8(self, tag, values):
        if isinstance(values, int):
            values = [values]
        self.add(tag, RPM_INT8, bytes(values), len(values))

    def add_strings(self, tag, items):
        self.add(tag, RPM_STRING_ARRAY, b"".join(s.encode() + b"\x00" for s in items), len(items))

    def add_bin(self, tag, data: bytes):
        self.add(tag, RPM_BIN, data, len(data))

    def blob(self) -> bytes:
        # sort by tag
        self.entries.sort(key=lambda e: e[0])
        index = bytearray()
        data = bytearray()
        for tag, typ, d, count in self.entries:
            index += struct.pack(">IIiI", tag, typ, len(data), count)
            data += d
        # header: magic(3) + ver(1) + reserved(4) + nindex(4) + hsize(4)
        return (bytes([0x8e, 0xad, 0xe8, 0x01, 0, 0, 0, 0])
                + struct.pack(">II", len(self.entries), len(data))
                + bytes(index) + bytes(data))


def cpio_newc(path: str, content: bytes, ino: int, mode: int = 0) -> bytes:
    """One cpio newc entry; path has no leading slash, dirs end with '/'."""
    mtime = int(time.time())
    if mode == 0:
        mode = 0o040755 if path.endswith("/") else 0o100644
    namesize = len(path) + 1
    filesize = 0 if path.endswith("/") else len(content)
    hdr = (f"070701{ino:08X}{mode:08X}{0:08X}{0:08X}{1:08X}{mtime:08X}"
           f"{filesize:08X}{0:08X}{0:08X}{0:08X}{0:08X}{namesize:08X}{0:08X}").encode()
    out = bytearray(hdr)
    out += path.encode() + b"\x00"
    while len(out) % 4:
        out += b"\x00"
    out += content
    while len(out) % 4:
        out += b"\x00"
    return bytes(out)


def cpio_trailer() -> bytes:
    return cpio_newc("TRAILER!!!", b"", 0) + b"\x00" * (4 - 0)


def collect_files(stage: str):
    """Walk the stage tree, return [(abspath, rpmpath, content, mode, mtime)] sorted for cpio (dirs first)."""
    paths = []
    for root, dirs, files in os.walk(stage):
        dirs.sort()
        rel_root = os.path.relpath(root, stage)
        if rel_root != ".":
            rp = rel_root.replace(os.sep, "/")
            paths.append((os.path.join(root), rp + "/", None))
        for f in sorted(files):
            full = os.path.join(root, f)
            rel = os.path.relpath(full, stage).replace(os.sep, "/")
            with open(full, "rb") as fh:
                paths.append((full, rel, fh.read()))
    # parent directories must precede children; walk already yields that
    return paths


def build_rpm(stage: str, out: str, name: str, version: str, release: str,
              summary: str, description: str, requires: list[tuple[str, str, int]],
              postin: str = "", preun: str = ""):
    files = collect_files(stage)
    if not files:
        sys.exit(f"stage {stage} is empty")

    # ---- cpio payload ----
    cpio = bytearray()
    filemeta = []
    ino = 1
    total_size = 0
    for full, rp, content in files:
        if content is None:
            cpio += cpio_newc(rp, b"", ino)
            continue
        st = os.stat(full)
        digest = hashlib.md5(content).hexdigest()
        fmode = 0o100000 | (st.st_mode & 0o7777)
        cpio += cpio_newc(rp, content, ino, mode=fmode)
        filemeta.append((rp, content, st, digest, fmode))
        total_size += len(content)
        ino += 1
    cpio += cpio_trailer()
    payload = gzip.compress(bytes(cpio), 9, mtime=0)

    # ---- header ----
    h = Header()
    h.add_string(T_NAME, name)
    h.add_string(T_VERSION, version)
    h.add_string(T_RELEASE, release)
    h.add_i18n(T_SUMMARY, summary)
    h.add_i18n(T_DESCRIPTION, description)
    h.add_int32(T_BUILDTIME, int(time.time()))
    h.add_string(T_VENDOR, "PLC-Bridge Project")
    h.add_string(T_LICENSE, "MIT")
    h.add_string(T_PACKAGER, "PLC-Bridge Project <dev@plcbridge.local>")
    h.add_i18n(T_GROUP, "Applications/Engineering")
    h.add_string(T_URL, "https://github.com/plcbridge/plcbridge")
    h.add_string(T_OS, "linux")
    h.add_string(T_ARCH, "noarch")
    h.add_string(T_SOURCERPM, f"{name}-{version}-{release}.src.rpm")
    h.add_int32(T_SIZE, total_size)
    h.add_string(T_PAYLOADFORMAT, "cpio")
    h.add_string(T_PAYLOADCOMPRESSOR, "gzip")
    h.add_string(T_PAYLOADFLAGS, "9")

    # provides
    h.add_strings(T_PROVIDENAME, [name])
    h.add_int32(T_PROVIDEFLAGS, [RPMSENSE_EQUAL])
    h.add_strings(T_PROVIDEVERSION, [f"{version}-{release}"])

    # requires: rpmlib pseudo-deps + explicit
    reqnames, reqversions, reqflags = [], [], []
    for entry in requires:
        rn, fl, rv = entry
        reqnames.append(rn)
        reqflags.append(fl)
        reqversions.append(rv)
    h.add_int32(T_REQUIREFLAGS, reqflags)
    h.add_strings(T_REQUIRENAME, reqnames)
    h.add_strings(T_REQUIREVERSION, reqversions)

    if postin:
        h.add_string(T_POSTIN, postin)
    if preun:
        h.add_string(T_PREUN, preun)

    # file metadata (CompressedFileNames)
    basenames, dirnames_set, dirindexes = [], OrderedDict(), []
    sizes, modes, mtimes, digests, usernames, groupnames = [], [], [], [], [], []
    states, rdevs, flags = [], [], []
    for rp, content, st, digest, fmode in filemeta:
        d, b = rp.rsplit("/", 1)
        d += "/"
        if d not in dirnames_set:
            dirnames_set[d] = len(dirnames_set)
        dirindexes.append(dirnames_set[d])
        basenames.append(b)
        sizes.append(len(content))
        modes.append(fmode & 0xFFFF)
        mtimes.append(int(st.st_mtime))
        digests.append(digest)
        usernames.append("root")
        groupnames.append("root")
        states.append(0)
        rdevs.append(0)
        flags.append(0)
    h.add_int32(T_DIRINDEXES, dirindexes)
    h.add_strings(T_BASENAMES, basenames)
    h.add_strings(T_DIRNAMES, list(dirnames_set.keys()))
    h.add_int32(T_FILESIZES, sizes)
    h.add_int8(T_FILESTATES, states)
    h.add_int16(T_FILEMODES, modes)
    h.add_int16(T_FILERDEVS, rdevs)
    h.add_int32(T_FILEMTIMES, mtimes)
    h.add_strings(T_FILEDIGESTS, digests)
    h.add_strings(T_FILELINKTOS, [""] * len(filemeta))
    h.add_int32(T_FILEFLAGS, flags)
    h.add_strings(T_FILEUSERNAME, usernames)
    h.add_strings(T_FILEGROUPNAME, groupnames)

    header_blob = h.blob()
    header_sha1 = hashlib.sha1(header_blob).hexdigest()

    # ---- signature header ----
    sh = Header()
    sh.add_int32(S_SIZE, os.path.getsize(stage) and len(header_blob) + len(payload))
    sh.add_bin(S_MD5, hashlib.md5(header_blob + payload).digest())
    sh.add_int32(S_PAYLOADSIZE, len(payload))
    sh.add_string(S_SHA1, header_sha1)
    sig_blob = sh.blob()
    sig_padded = sig_blob + b"\x00" * ((8 - len(sig_blob) % 8) % 8)

    # ---- lead ----
    lead = bytearray(96)
    lead[0:4] = bytes([0xed, 0xab, 0xee, 0xdb])
    lead[4] = 3          # major
    lead[5] = 0          # minor
    lead[6] = 0          # binary
    lead[7] = 1          # archnum x86
    nm = f"{name}-{version}-{release}".encode()
    lead[8:8 + min(len(nm), 65)] = nm
    lead[76:78] = struct.pack(">H", 1)   # os linux
    lead[78:80] = struct.pack(">H", 5)   # sigtype headersig
    rpm_bytes = bytes(lead) + sig_padded + header_blob + payload

    with open(out, "wb") as fh:
        fh.write(rpm_bytes)
    print(f"wrote {out} ({len(rpm_bytes)} bytes, {len(filemeta)} files)")


POSTIN = """if [ $1 -eq 1 ]; then
  id -u plcbridge >/dev/null 2>&1 || useradd -r -d /var/lib/plcbridge -s /usr/sbin/nologin plcbridge
  systemctl daemon-reload || true
fi"""

PREUN = """if [ $1 -eq 0 ]; then
  systemctl stop plcbridge 2>/dev/null || true
  systemctl disable plcbridge 2>/dev/null || true
fi"""


def stage_tree(repo: str, stage: str):
    """Build the install tree from the repo (same layout as build.sh)."""
    import shutil
    if os.path.exists(stage):
        shutil.rmtree(stage)
    lib = os.path.join(stage, "usr/lib/plcbridge/plcbridge")
    os.makedirs(lib, exist_ok=True)
    core = os.path.join(repo, "src/core/plcbridge")
    for f in sorted(os.listdir(core)):
        if f.endswith(".py"):
            shutil.copy(os.path.join(core, f), lib)
    os.makedirs(os.path.join(stage, "usr/bin"), exist_ok=True)
    with open(os.path.join(stage, "usr/bin/plcbridge"), "w") as fh:
        fh.write("#!/bin/bash\nexec /usr/bin/python3 -m plcbridge.cli \"$@\"\n")
    os.chmod(os.path.join(stage, "usr/bin/plcbridge"), 0o755)
    with open(os.path.join(stage, "usr/bin/plcbridge-sim"), "w") as fh:
        fh.write("#!/bin/bash\nexec /usr/bin/python3 -m plcbridge.sim \"$@\"\n")
    os.chmod(os.path.join(stage, "usr/bin/plcbridge-sim"), 0o755)
    os.makedirs(os.path.join(stage, "etc/plcbridge"), exist_ok=True)
    shutil.copy(os.path.join(repo, "packaging/plcbridge.example.yaml"),
                os.path.join(stage, "etc/plcbridge/plcbridge.yaml.example"))
    os.makedirs(os.path.join(stage, "usr/lib/systemd/system"), exist_ok=True)
    shutil.copy(os.path.join(repo, "packaging/plcbridge.service"),
                os.path.join(stage, "usr/lib/systemd/system/plcbridge.service"))
    os.makedirs(os.path.join(stage, "usr/share/node-red/plcbridge"), exist_ok=True)
    shutil.copy(os.path.join(repo, "src/nodered/package.json"),
                os.path.join(stage, "usr/share/node-red/plcbridge/package.json"))
    nr = os.path.join(stage, "usr/share/node-red/plcbridge/nodes")
    os.makedirs(nr, exist_ok=True)
    for f in sorted(os.listdir(os.path.join(repo, "src/nodered/nodes"))):
        shutil.copy(os.path.join(repo, "src/nodered/nodes", f), nr)
    hac = os.path.join(stage, "usr/share/hass-custom-components/plcbridge")
    os.makedirs(hac, exist_ok=True)
    for f in sorted(os.listdir(os.path.join(repo, "src/hass/custom_components/plcbridge"))):
        shutil.copy(os.path.join(repo, "src/hass/custom_components/plcbridge", f), hac)
    eng = os.path.join(stage, "usr/lib/plcbridge/plcbridge_eng")
    os.makedirs(eng, exist_ok=True)
    for f in sorted(os.listdir(os.path.join(repo, "src/eng/plcbridge_eng"))):
        if f.endswith(".py"):
            shutil.copy(os.path.join(repo, "src/eng/plcbridge_eng", f), eng)
    os.makedirs(os.path.join(stage, "usr/bin"), exist_ok=True)
    with open(os.path.join(stage, "usr/bin/plcbridge-eng"), "w") as fh:
        fh.write("#!/bin/bash\nexec /usr/bin/python3 -m plcbridge_eng.server \"$@\"\n")
    os.chmod(os.path.join(stage, "usr/bin/plcbridge-eng"), 0o755)
    with open(os.path.join(stage, "usr/bin/plcbridge-hmi"), "w") as fh:
        fh.write("#!/bin/bash\nexec /usr/bin/python3 /usr/share/plcbridge/hmi.py \"$@\"\n")
    os.chmod(os.path.join(stage, "usr/bin/plcbridge-hmi"), 0o755)
    os.makedirs(os.path.join(stage, "usr/share/plcbridge"), exist_ok=True)
    shutil.copy(os.path.join(repo, "src/hmi/plcbridge_hmi.py"),
                os.path.join(stage, "usr/share/plcbridge/hmi.py"))
    os.makedirs(os.path.join(stage, "var/lib/plcbridge"), exist_ok=True)
    doc = os.path.join(stage, "usr/share/doc/plcbridge")
    os.makedirs(doc, exist_ok=True)
    for f in ["README.md", "LICENSE-MIT"]:
        src = os.path.join(repo, f)
        if os.path.exists(src):
            shutil.copy(src, doc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    version = "0.1.0"
    stage = args.stage or os.path.join(repo, "dist/rpm-stage")
    stage_tree(repo, stage)
    out = args.out or os.path.join(repo, "dist",
                                   f"plcbridge-{version}-1.noarch.rpm")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    build_rpm(
        stage, out, "plcbridge", version, "1",
        "Open S7/Modbus-to-MQTT bridge with Home Assistant and Node-RED integration",
        "PLC-Bridge is a Linux-only, open alternative to parts of the Siemens "
        "TIA/Step7 ecosystem: polls S7 (snap7, incl. LOGO! 0BA7/0BA8) and "
        "Modbus TCP devices, publishes values over MQTT, emits Home Assistant "
        "discovery messages. Includes Node-RED nodes, engineering editor "
        "(IEC 61131-3 ST subset) and a soft-SPS simulator.",
        requires=[
            ("python3", RPMSENSE_EQUAL, "0:3.9"),
            ("python3-yaml", 0, ""),
            ("python3-paho-mqtt", 0, ""),
            ("python3-pymodbus", 0, ""),
            ("python3-snap7", 0, ""),
            ("systemd", 0, ""),
        ],
        postin=POSTIN, preun=PREUN,
    )


if __name__ == "__main__":
    main()
