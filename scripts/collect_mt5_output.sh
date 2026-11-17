#!/usr/bin/env bash
# Copy what the EA and the test scripts wrote inside MetaTrader 5 into out/mt5/, where the Python tools read it:
#   MQL5/Files/Neke/tests/   -> out/mt5/tests/    (Test_All results, read by pytest)
#   MQL5/Files/Neke/dump/    -> out/mt5/dump/     (DecisionDump, read by `python -m tools.parity.compare out/mt5/dump`)
# Read-only on the MetaTrader side.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MT5_PREFIX="${MT5_PREFIX:-$HOME/Library/Application Support/net.metaquotes.wine.metatrader5}"
MT5_DIR="${MT5_DIR:-$MT5_PREFIX/drive_c/Program Files/MetaTrader 5}"
SRC="$MT5_DIR/MQL5/Files/Neke"
if [ ! -d "$SRC" ]; then
  echo "nothing to collect: $SRC does not exist (run Test_All or DecisionDump in MetaTrader 5 first)" >&2
  exit 1
fi
mkdir -p "$ROOT/out/mt5"
for part in tests dump; do
  if [ -d "$SRC/$part" ]; then
    rm -rf "$ROOT/out/mt5/$part"
    cp -R "$SRC/$part" "$ROOT/out/mt5/$part"
    echo "collected $part: $(ls "$ROOT/out/mt5/$part" | wc -l | tr -d ' ') file(s)"
  fi
done
