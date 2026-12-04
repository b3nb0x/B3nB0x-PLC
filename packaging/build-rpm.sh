#!/usr/bin/env bash
# Build RPM package using rpmbuild (not fpm or custom Python script)
# Usage: ./packaging/build-rpm.sh
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="$(grep -m1 __version__ src/core/plcbridge/__init__.py | cut -d'"' -f2)"
NAME="plcbridge"
OUT="$ROOT/dist"

# RPM build directories
RPMBUILD="$HOME/rpmbuild"
mkdir -p "$RPMBUILD"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

echo "== Building $NAME v$VERSION RPM =="

# Create source tarball
TARBALL="$NAME-$VERSION.tar.gz"
echo "Creating source tarball: $TARBALL"
tar czf "$RPMBUILD/SOURCES/$TARBALL" \
  --transform "s,^$NAME,$NAME-$VERSION," \
  $NAME/src/core/plcbridge \
  $NAME/src/eng/plcbridge_eng \
  $NAME/src/hmi \
  $NAME/src/nodered \
  $NAME/custom_components \
  $NAME/packaging/plcbridge.example.yaml \
  $NAME/packaging/plcbridge.service \
  $NAME/README.md \
  $NAME/LICENSE

# Copy spec file
cp packaging/plcbridge.spec "$RPMBUILD/SPECS/"

# Build RPM
echo "Running rpmbuild..."
rpmbuild -ba "$RPMBUILD/SPECS/plcbridge.spec"

# Copy results to dist/
mkdir -p "$OUT"
cp "$RPMBUILD/RPMS/noarch/$NAME-$VERSION-"*.noarch.rpm "$OUT/"
cp "$RPMBUILD/SRPMS/$NAME-$VERSION-"*.src.rpm "$OUT/" 2>/dev/null || true

echo ""
echo "== Build complete =="
echo "RPM: $OUT/$NAME-$VERSION-2.noarch.rpm"
echo "SRPM: $OUT/$NAME-$VERSION-2.src.rpm"
echo ""
echo "Install with:"
echo "  sudo rpm -ivh $OUT/$NAME-$VERSION-2.noarch.rpm"
echo "  # or on Fedora/RHEL with dependency resolution:"
echo "  sudo dnf install $OUT/$NAME-$VERSION-2.noarch.rpm"
