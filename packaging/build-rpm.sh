#!/usr/bin/env bash
# Build RPM package using rpmbuild (not fpm or custom Python script)
# Usage: ./packaging/build-rpm.sh
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(grep -m1 __version__ src/core/b3nb0x_plc/__init__.py | cut -d'"' -f2)"
NAME="b3nb0x-plc"
OUT="$ROOT/dist"

# RPM build directories
RPMBUILD="$HOME/rpmbuild"
mkdir -p "$RPMBUILD"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

echo "== Building $NAME v$VERSION RPM =="

# Create source tarball
TARBALL="$NAME-$VERSION.tar.gz"
echo "Creating source tarball: $TARBALL"
# paths relative to the repo root, so the clone's folder name doesn't matter
tar czf "$RPMBUILD/SOURCES/$TARBALL" -C "$ROOT" \
  --transform "s,^,$NAME-$VERSION/," \
  src/core/b3nb0x_plc \
  src/eng/b3nb0x_plc_eng \
  src/hmi \
  src/nodered \
  custom_components \
  packaging \
  README.md \
  LICENSE

# Copy spec file
cp packaging/b3nb0x-plc.spec "$RPMBUILD/SPECS/"

# Build RPM
echo "Running rpmbuild..."
rpmbuild -ba "$RPMBUILD/SPECS/b3nb0x-plc.spec"

# Copy results to dist/
mkdir -p "$OUT"
cp "$RPMBUILD/RPMS/noarch/$NAME-$VERSION-"*.noarch.rpm "$OUT/"
cp "$RPMBUILD/SRPMS/$NAME-$VERSION-"*.src.rpm "$OUT/" 2>/dev/null || true

echo ""
echo "== Build complete =="
ls -1 "$OUT/$NAME-$VERSION-"*.rpm
