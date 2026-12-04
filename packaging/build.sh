#!/usr/bin/env bash
# Build packages: RPM (via rpmbuild), DEB/Pacman (via fpm if available)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(grep -m1 __version__ src/core/b3nb0x_plc/__init__.py | cut -d'"' -f2)"
OUT="$ROOT/dist"
STAGE="$ROOT/dist/stage"
mkdir -p "$OUT" "$STAGE"

echo "== Building b3nb0x-plc v$VERSION =="

# --- Build RPM with rpmbuild (recommended) ---
if command -v rpmbuild >/dev/null 2>&1; then
    echo ""
    echo "--- Building RPM (rpmbuild) ---"
    ./packaging/build-rpm.sh
else
    echo ""
    echo "--- rpmbuild not found, skipping RPM build ---"
    echo "    Install with: sudo apt install rpm rpm-build  (Ubuntu/Debian)"
    echo "                  sudo dnf install rpm-build       (Fedora/RHEL)"
fi

# --- Build DEB/Pacman with fpm (optional) ---
if command -v fpm >/dev/null 2>&1; then
    echo ""
    echo "--- Building DEB/Pacman (fpm) ---"

    # --- stage package layout (distro-agnostic) ---
    install -D -m 755 src/core/b3nb0x_plc/cli.py        "$STAGE/usr/lib/b3nb0x-plc/b3nb0x_plc/cli.py"
    cp -r src/core/b3nb0x_plc/*.py                     "$STAGE/usr/lib/b3nb0x-plc/b3nb0x_plc/"
    install -D -m 644 packaging/b3nb0x-plc.example.yaml "$STAGE/etc/b3nb0x-plc/b3nb0x-plc.yaml.example"
    install -D -m 644 packaging/b3nb0x-plc.service     "$STAGE/usr/lib/systemd/system/b3nb0x-plc.service"
    install -d "$STAGE/var/lib/b3nb0x-plc"
    install -d "$STAGE/usr/bin"
    cat > "$STAGE/usr/bin/b3nb0x-plc" <<'EOF'
#!/usr/bin/env bash
PYTHONPATH=/usr/lib/b3nb0x-plc${PYTHONPATH:+:$PYTHONPATH} exec python3 -m b3nb0x_plc.cli "$@"
EOF
    chmod 755 "$STAGE/usr/bin/b3nb0x-plc"

    # node-red
    install -d "$STAGE/usr/share/node-red/b3nb0x-plc"
    cp src/nodered/package.json "$STAGE/usr/share/node-red/b3nb0x-plc/"

    # home assistant
    install -d "$STAGE/usr/share/hass-custom-components/b3nb0x_plc"
    cp -r custom_components/b3nb0x_plc/. "$STAGE/usr/share/hass-custom-components/b3nb0x_plc/"

    # snap7 is not packaged by Debian/Arch; S7 needs `pip install python-snap7` (Modbus works without)
    DEB_DEPS=(--depends python3 --depends python3-yaml --depends python3-paho-mqtt --depends python3-pymodbus
              --deb-recommends python3-snap7 --deb-recommends mosquitto)
    # pymodbus/snap7 are AUR-only on Arch: install them via AUR or pip
    PACMAN_DEPS=(--depends python --depends python-yaml --depends python-paho-mqtt)

    build() {
      local type="$1"; shift
      fpm --input-type dir --output-type "$type" \
          --name b3nb0x-plc --version "$VERSION" \
          --maintainer "b3n-secu <65652306+b3n-secu@users.noreply.github.com>" \
          --description "Open S7/Modbus-to-MQTT bridge with Home Assistant & Node-RED integration" \
          --license MIT --url "https://github.com/b3nb0x/B3nB0x-PLC" \
          --after-install packaging/after-install.sh \
          -f "$@" "$STAGE/=/"
    }

    build deb    -p "$OUT/b3nb0x-plc_${VERSION}_all.deb" "${DEB_DEPS[@]}"
    build pacman -p "$OUT/b3nb0x-plc-$VERSION-any.pkg.tar.zst" "${PACMAN_DEPS[@]}"
else
    echo ""
    echo "--- fpm not found, skipping DEB/Pacman build ---"
    echo "    Install with: gem install fpm  (or apt/dnf/pacman package 'fpm')"
fi

echo ""
echo "== Build complete =="
echo "Output directory: $OUT"
ls -la "$OUT"/*.rpm "$OUT"/*.deb "$OUT"/*.zst 2>/dev/null || true
