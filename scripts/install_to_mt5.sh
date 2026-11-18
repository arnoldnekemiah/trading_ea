#!/usr/bin/env bash
# OWNER STEP (PRD section 0 and Phase 0): put the compiled EA, the scripts, the preset and the test fixtures into
# the MetaTrader 5 data folder, so they appear in the Navigator. Run it yourself: it writes into your MetaTrader
# installation. It never starts MetaTrader, attaches nothing to a chart and places no order.
#
#   scripts/compile.sh && scripts/install_to_mt5.sh
#
# Copies (it does not link, so MetaTrader never writes into this repository):
#   build/ex5/NeketraderEA*.ex5          -> MQL5/Experts/Neke/
#   build/ex5/{Test_*,ExportBars,DecisionDump}.ex5 -> MQL5/Scripts/Neke/
#   mql5/Presets/Neke/*.set              -> MQL5/Presets/Neke/
#   build/tester-sets/neke-tester-*.set  -> MQL5/Profiles/Tester/   (Strategy Tester: Inputs -> Load)
#   mql5/Files/NekeTest/                 -> MQL5/Files/NekeTest/   (recorded bars for Test_Parity)
# Then, in MetaTrader 5: right-click the Navigator -> Refresh.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MT5_PREFIX="${MT5_PREFIX:-$HOME/Library/Application Support/net.metaquotes.wine.metatrader5}"
MT5_DIR="${MT5_DIR:-$MT5_PREFIX/drive_c/Program Files/MetaTrader 5}"
DATA="$MT5_DIR/MQL5"
if [ ! -d "$DATA" ]; then
  echo "MetaTrader 5 data folder not found: $DATA (set MT5_DIR; in MetaTrader: File -> Open Data Folder)" >&2
  exit 1
fi
if [ ! -f "$ROOT/build/ex5/NeketraderEA.ex5" ]; then
  echo "build/ex5/NeketraderEA.ex5 not found: run scripts/compile.sh first" >&2
  exit 1
fi
mkdir -p "$DATA/Experts/Neke" "$DATA/Scripts/Neke" "$DATA/Presets/Neke" "$DATA/Files/NekeTest"
cp "$ROOT"/build/ex5/NeketraderEA*.ex5 "$DATA/Experts/Neke/"
for f in "$ROOT"/build/ex5/Test_*.ex5 "$ROOT/build/ex5/ExportBars.ex5" "$ROOT/build/ex5/DecisionDump.ex5"; do
  [ -f "$f" ] && cp "$f" "$DATA/Scripts/Neke/"
done
cp "$ROOT"/mql5/Presets/Neke/*.set "$DATA/Presets/Neke/"
# input sets for the Strategy Tester (one engine switched on each; never shipped to customers)
if ls "$ROOT"/build/tester-sets/*.set >/dev/null 2>&1; then
  mkdir -p "$DATA/Profiles/Tester"
  cp "$ROOT"/build/tester-sets/*.set "$DATA/Profiles/Tester/"
fi
if [ -d "$ROOT/mql5/Files/NekeTest" ]; then
  cp -R "$ROOT/mql5/Files/NekeTest/." "$DATA/Files/NekeTest/"
else
  echo "note: no test fixtures yet; run: .venv/bin/python -m tools.fixtures mql5"
fi
echo "installed into $DATA"
echo "In MetaTrader 5: Navigator -> right-click -> Refresh. The EA is under Expert Advisors/Neke, the scripts under Scripts/Neke."
