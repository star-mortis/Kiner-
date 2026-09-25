#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT_DIR"

if [ "$(uname -s)" != "Darwin" ]; then
    echo "This script must be run on macOS." >&2
    exit 1
fi

./scripts/build_macos_app.sh

ARCH=$(uname -m)
VERSION=${KINER_VERSION:-1.0.0}
ZIP_PATH="$ROOT_DIR/dist/Kiner-macOS-${ARCH}-${VERSION}.zip"

rm -f "$ZIP_PATH"
ditto -c -k --sequesterRsrc --keepParent \
    "$ROOT_DIR/dist/Kiner.app" "$ZIP_PATH"

echo "Created: $ZIP_PATH"
echo "Unzip it, then drag Kiner.app to Applications."

if command -v hdiutil >/dev/null 2>&1; then
    DMG_PATH="$ROOT_DIR/dist/Kiner-macOS-${ARCH}-${VERSION}.dmg"
    rm -f "$DMG_PATH"
    STAGING_DIR=$(mktemp -d "${TMPDIR:-/tmp}/kiner-dmg.XXXXXX")
    trap 'rm -rf "$STAGING_DIR"' EXIT
    cp -R "$ROOT_DIR/dist/Kiner.app" "$STAGING_DIR/"
    ln -s /Applications "$STAGING_DIR/Applications"
    hdiutil create -volname "Kiner" -srcfolder "$STAGING_DIR" \
        -ov -format UDZO "$DMG_PATH" >/dev/null
    echo "Created: $DMG_PATH"
fi
