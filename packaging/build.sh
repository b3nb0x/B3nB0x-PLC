#!/usr/bin/env bash
# Build packages: RPM (via rpmbuild), DEB/Pacman (via fpm if available)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(grep -m1 __version__ src/core/plcbridge/__init__.py | cut -d'"' -f2)"
OUT="$ROOT/dist"
STAGE="$ROOT/dist/stage"
mkdir -p "$OUT" "$STAGE"

echo "== Building plcbridge v$VERSION =="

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
    install -D -m 755 src/core/plcbridge/cli.py        "$STAGE/usr/lib/plcbridge/plcbridge/cli.py"
    cp -r src/core/plcbridge/*.py                     "$STAGE/usr/lib/plcbridge/plcbridge/"
    install -D -m 644 packaging/plcbridge.example.yaml "$STAGE/etc/plcbridge/plcbridge.yaml.example"
    install -D -m 644 packaging/plcbridge.service     "$STAGE/usr/lib/systemd/system/plcbridge.service"
    install -d "$STAGE/var/lib/plcbridge"
    install -d "$STAGE/usr/bin"
    cat > "$STAGE/usr/bin/plcbridge" <<'EOF'
#!/usr/bin/env bash
exec python3 -m plcbridge.cli "$@"
EOF
    chmod 755 "$STAGE/usr/bin/plcbridge"

    # node-red
    install -d "$STAGE/usr/share/node-red/plcbridge"
    cp src/nodered/package.json "$STAGE/usr/share/node-red/plcbridge/"

    # home assistant
    install -d "$STAGE/usr/share/hass-custom-components/plcbridge"
    cp src/hass/custom_components/plcbridge/* "$STAGE/usr/share/hass-custom-components/plcbridge/"

    DEPS="python3,python3-yaml,python3-paho-mqtt,python3-pymodbus,python3-snap7"

    build() {
      local type="$1"; shift
      fpm --input-type dir --output-type "$type" \
          --name plcbridge --version "$VERSION" \
          --maintainer "b3n-secu <65652306+b3n-secu@users.noreply.github.com>" \
          --description "Open S7/Modbus-to-MQTT bridge with Home Assistant & Node-RED integration" \
          --license MIT --url "https://github.com/b3n-secu/plcbridge" \
          --depends "$DEPS" -f "$@" "$STAGE/=/"
    }

    build deb    -p "$OUT/plcbridge_${VERSION}_all.deb"
    build pacman -p "$OUT/plcbridge-$VERSION-any.pkg.tar.zst"
else
    echo ""
    echo "--- fpm not found, skipping DEB/Pacman build ---"
    echo "    Install with: gem install fpm  (or apt/dnf/pacman package 'fpm')"
fi

echo ""
echo "== Build complete =="
echo "Output directory: $OUT"
ls -la "$OUT"/*.rpm "$OUT"/*.deb "$OUT"/*.zst 2>/dev/null || true
