#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT_DIR"

if [ "$(uname -s)" != "Darwin" ]; then
    echo "This script must be run on macOS." >&2
    exit 1
fi

PYTHON_BIN=${PYTHON_BIN:-python3}

"$PYTHON_BIN" -m pip install -r requirements.txt
"$PYTHON_BIN" -m pip install "pyinstaller>=6.0"
"$PYTHON_BIN" -m PyInstaller --noconfirm --clean Kiner.spec

echo "Built: $ROOT_DIR/dist/Kiner.app"
echo "API keys are read from ~/Library/Application Support/Kiner/.env"
