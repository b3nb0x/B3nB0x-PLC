#!/bin/sh
# deb/pacman post-install (the RPM spec does the same in %post)
set -e
id b3nb0x-plc >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/b3nb0x-plc \
    --shell /usr/sbin/nologin --comment "B3nB0x-PLC daemon" b3nb0x-plc
[ -f /etc/b3nb0x-plc/b3nb0x-plc.yaml ] || cp /etc/b3nb0x-plc/b3nb0x-plc.yaml.example /etc/b3nb0x-plc/b3nb0x-plc.yaml
chown -R b3nb0x-plc:b3nb0x-plc /var/lib/b3nb0x-plc /etc/b3nb0x-plc
if command -v systemctl >/dev/null 2>&1; then systemctl daemon-reload || true; fi
