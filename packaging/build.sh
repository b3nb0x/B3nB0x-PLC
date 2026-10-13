#!/usr/bin/env bash
# Build .deb / .pkg.tar.zst / .rpm packages with fpm.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(grep -m1 __version__ src/core/plcbridge/__init__.py | cut -d'"' -f2)"
OUT="$ROOT/dist"
STAGE="$ROOT/dist/stage"
mkdir -p "$OUT" "$STAGE"

# --- stage core package layout (distro-agnostic) ---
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
cat > "$STAGE/usr/lib/plcbridge/plcbridge/__main__.py" <<'EOF'
from plcbridge.cli import main
main()
EOF
cat > "$STAGE/usr/lib/plcbridge/plcbridge/__init__.py" <<'EOF'
__version__ = "0.1.0"
EOF
ln -sf /usr/lib/plcbridge/plcbridge "$STAGE/usr/lib/plcbridge/plcbridge_pkg"
PYTHONPATH="$(dirname "$STAGE/usr/lib/plcbridge/plcbridge")"

# --- stage node-red package ---
install -d "$STAGE/usr/share/node-red/plcbridge"
cp src/nodered/package.json "$STAGE/usr/share/node-red/plcbridge/"

# --- stage home assistant integration ---
install -d "$STAGE/usr/share/hass-custom-components/plcbridge"
cp src/hass/custom_components/plcbridge/* "$STAGE/usr/share/hass-custom-components/plcbridge/"

# --- stage sim tool ---
install -m 755 /dev/stdin "$STAGE/usr/bin/plcbridge-sim" <<EOF
#!/usr/bin/env bash
exec python3 "$STAGE/usr/lib/plcbridge/plcbridge/sim.py" "\$@"
EOF
sed -i "s|\$STAGE|$STAGE|g" "$STAGE/usr/bin/plcbridge-sim"

DEPS="python3,python3-yaml,python3-paho-mqtt,python3-pymodbus,python3-snap7"

build() {
  local type="$1"; shift
  fpm --input-type dir --output-type "$type" \
      --name plcbridge --version "$VERSION" \
      --maintainer "PLC-Bridge Project <dev@plcbridge.local>" \
      --description "Open S7/Modbus-to-MQTT bridge with Home Assistant & Node-RED integration (Siemens TIA/Step7 alternative)" \
      --license MIT --url "https://github.com/plcbridge/plcbridge" \
      --depends "$DEPS" -f "$@" "$STAGE/=/"
}

if command -v fpm >/dev/null; then
  echo "== building packages (v$VERSION) =="
  build deb  -p "$OUT/plcbridge_${VERSION}_all.deb"
  build rpm  -p "$OUT/plcbridge-$VERSION-1.noarch.rpm"
  build pacman -p "$OUT/plcbridge-$VERSION-any.pkg.tar.zst"
  echo "== done: $OUT =="
else
  echo "fpm not found. Install with: gem install fpm  (or apt/dnf/pacman package 'fpm')"
  echo "Staged tree is ready in $STAGE — usable directly."
fi
