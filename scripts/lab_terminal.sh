#!/usr/bin/env bash
# A separate, portable MetaTrader 5 terminal for automated tests, under build/lab/ (never committed: build/ is in
# .gitignore). It leaves your own MetaTrader 5 and its charts alone, and both can run at the same time.
#
#   scripts/lab_terminal.sh setup                  build or refresh build/lab and install the compiled files
#   scripts/lab_terminal.sh script <Name> [set]    run Scripts\Neke\<Name> once, then close (set: a file in Presets)
#   scripts/lab_terminal.sh tester <tester.ini>    run one Strategy Tester test, then close
#   scripts/lab_terminal.sh open                   open it with its window (to allow a WebRequest address once)
#   scripts/lab_terminal.sh remove                 delete build/lab (including the copied account file)
#
# The Strategy Tester and scripts need a logged-in account, so `setup` copies the saved account of your
# MetaTrader 5 (config/accounts.dat, common.ini) into build/lab/config. That is your login, on this machine only;
# `remove` deletes it. Algorithmic trading is switched OFF in the lab (AllowLiveTrading=0) and no chart profile is
# copied, so no EA runs on a live chart there: the lab only runs scripts and the Strategy Tester.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MT5_PREFIX="${MT5_PREFIX:-$HOME/Library/Application Support/net.metaquotes.wine.metatrader5}"
MT5_DIR="${MT5_DIR:-$MT5_PREFIX/drive_c/Program Files/MetaTrader 5}"
WINE="${WINE:-/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine}"
LAB="$ROOT/build/lab"
WLAB="Z:$(printf '%s' "$LAB" | tr '/' '\\')"
export WINEPREFIX="$MT5_PREFIX" WINEDEBUG=-all

server_name() {
  iconv -f UTF-16LE -t UTF-8 "$MT5_DIR/config/common.ini" 2>/dev/null | tr -d '\r' | grep -m1 '^Server=' | cut -d= -f2
}

# The lab runs on a demo account only (PRD 16 B43). Its own config/common.ini names the server it logs in to;
# `setup` never replaces that file, but the saved accounts it copies follow your own MetaTrader 5, which may be on a
# real account. So before anything is run: the lab's server must be a demo one (its name says Trial or Demo, or
# it is listed in LAB_DEMO_SERVERS, separated by spaces). To fix a refusal: `open`, log in to the demo account, exit.
lab_server() {
  iconv -f UTF-16LE -t UTF-8 "$LAB/config/common.ini" 2>/dev/null | tr -d '\r' | grep -m1 '^Server=' | cut -d= -f2
}

require_demo() {
  local server s
  server="$(lab_server)"
  case "$server" in
    *Trial*|*trial*|*Demo*|*demo*) return 0 ;;
  esac
  for s in ${LAB_DEMO_SERVERS:-}; do
    [ -n "$server" ] && [ "$server" = "$s" ] && return 0
  done
  echo "the lab terminal is set to the server '${server:-none}', which is not a demo server: nothing was run" >&2
  echo "log it in to the demo account once (scripts/lab_terminal.sh open), or name the server in LAB_DEMO_SERVERS" >&2
  exit 1
}

lab_running() {
  pgrep -f "build.lab.terminal64.exe" >/dev/null 2>&1
}

wait_lab() {
  # MetaTrader may update itself and start again with the same configuration: the run is over only when no lab
  # terminal has been running for 20 seconds in a row
  local limit="$1" waited=0 quiet=0
  sleep 5
  while [ "$quiet" -lt 20 ]; do
    if lab_running; then quiet=0; else quiet=$((quiet + 5)); fi
    sleep 5
    waited=$((waited + 5))
    if [ "$waited" -ge "$limit" ]; then
      echo "the lab terminal is still running after ${limit}s; stopping it" >&2
      pkill -f "build.lab.terminal64.exe" || true
      return 1
    fi
  done
}

start_lab() {
  # $1: a start configuration (Windows path)
  "$WINE" "$WLAB\\terminal64.exe" /portable "/config:$1" >/dev/null 2>&1 &
}

setup() {
  local server
  server="$(server_name)"
  if [ -z "$server" ]; then
    echo "no saved account in $MT5_DIR/config/common.ini: log in once in MetaTrader 5" >&2
    exit 1
  fi
  if lab_running; then
    echo "the lab terminal is running; wait for it to finish" >&2
    exit 1
  fi
  mkdir -p "$LAB/config" "$LAB/Bases/$server/history" "$LAB/Bases/$server/ticks" "$LAB/MQL5/Experts/Neke" \
    "$LAB/MQL5/Scripts/Neke" "$LAB/MQL5/Presets/Neke" "$LAB/MQL5/Profiles/Tester" "$LAB/MQL5/Files"
  for f in terminal64.exe metatester64.exe; do
    [ -f "$LAB/$f" ] && [ ! "$MT5_DIR/$f" -nt "$LAB/$f" ] || cp -c "$MT5_DIR/$f" "$LAB/$f" 2>/dev/null || cp "$MT5_DIR/$f" "$LAB/$f"
  done
  for f in accounts.dat servers.dat; do
    cp "$MT5_DIR/config/$f" "$LAB/config/$f"
  done
  # the lab keeps its own settings once it has them: they hold the WebRequest allow-list you set in `open`
  [ -f "$LAB/config/common.ini" ] || cp "$MT5_DIR/config/common.ini" "$LAB/config/common.ini"
  chmod 600 "$LAB/config/accounts.dat"
  # symbol specifications and the cached gold history (APFS clones: no extra disk space)
  rm -rf "$LAB/Bases/$server/symbols"
  cp -cR "$MT5_DIR/Bases/$server/symbols" "$LAB/Bases/$server/" 2>/dev/null || cp -R "$MT5_DIR/Bases/$server/symbols" "$LAB/Bases/$server/"
  for sym in XAUUSDm EURUSDm GBPUSDm USDJPYm BTCUSDm; do
    for part in history ticks; do
      if [ -d "$MT5_DIR/Bases/$server/$part/$sym" ] && [ ! -d "$LAB/Bases/$server/$part/$sym" ]; then
        cp -cR "$MT5_DIR/Bases/$server/$part/$sym" "$LAB/Bases/$server/$part/" 2>/dev/null \
          || cp -R "$MT5_DIR/Bases/$server/$part/$sym" "$LAB/Bases/$server/$part/"
      fi
    done
  done
  # our files
  cp "$ROOT"/build/ex5/NeketraderEA*.ex5 "$LAB/MQL5/Experts/Neke/"
  for f in "$ROOT"/build/ex5/Test_*.ex5 "$ROOT/build/ex5/ExportBars.ex5" "$ROOT/build/ex5/DecisionDump.ex5" \
    "$ROOT/build/ex5/PanelPreview.ex5" "$ROOT/build/ex5/ClockCheck.ex5"; do
    [ -f "$f" ] && cp "$f" "$LAB/MQL5/Scripts/Neke/"
  done
  cp "$ROOT"/mql5/Presets/Neke/*.set "$LAB/MQL5/Presets/Neke/"
  if ls "$ROOT"/build/tester-sets/*.set >/dev/null 2>&1; then
    cp "$ROOT"/build/tester-sets/*.set "$LAB/MQL5/Profiles/Tester/"
  fi
  if [ -d "$ROOT/mql5/Files/NekeTest" ]; then
    rm -rf "$LAB/MQL5/Files/NekeTest"
    cp -R "$ROOT/mql5/Files/NekeTest" "$LAB/MQL5/Files/NekeTest"
  fi
  # what the lab logs in to is its own config's server, not the one of your MetaTrader 5 that the files came from
  echo "lab terminal ready in $LAB (logs in to $(lab_server); algorithmic trading off)"
}

run_script() {
  local name="$1" params="${2:-}" ini="$LAB/start-script.ini"
  [ -n "${LAB_NO_SETUP:-}" ] || setup >/dev/null
  require_demo
  {
    printf '[Experts]\r\nAllowLiveTrading=0\r\nAllowDllImport=0\r\nEnabled=1\r\nAccount=0\r\nProfile=0\r\n'
    printf '[StartUp]\r\nScript=Neke\\%s\r\nSymbol=XAUUSDm\r\nPeriod=M15\r\nShutdownTerminal=1\r\n' "$name"
    [ -n "$params" ] && printf 'ScriptParameters=%s\r\n' "$params"
  } > "$ini"
  start_lab "$WLAB\\start-script.ini"
  wait_lab "${LAB_TIMEOUT:-900}"
  echo "script $name finished"
}

run_tester() {
  local ini="$1"
  [ -n "${LAB_NO_SETUP:-}" ] || setup >/dev/null
  require_demo
  cp "$ini" "$LAB/start-tester.ini"
  start_lab "$WLAB\\start-tester.ini"
  wait_lab "${LAB_TIMEOUT:-3600}"
  echo "tester run finished"
}

open_lab() {
  # the lab terminal with its window, for the one setting MetaTrader takes only from its options window:
  # Tools -> Options -> Expert Advisors -> Allow WebRequest for listed URL -> add the address -> OK, then close it
  setup >/dev/null
  start_lab "$WLAB\\start-open.ini"
  echo "the lab terminal is opening; set what you need, then close it (File -> Exit)"
}

case "${1:-}" in
  setup) setup ;;
  open) printf '[Experts]\r\nAllowLiveTrading=0\r\nEnabled=1\r\n' > "$LAB/start-open.ini"; open_lab ;;
  script) run_script "${2:?script name}" "${3:-}" ;;
  tester) run_tester "${2:?tester ini}" ;;
  remove)
    if lab_running; then echo "the lab terminal is running" >&2; exit 1; fi
    rm -rf "$LAB"
    echo "removed $LAB"
    ;;
  *) sed -n '2,13p' "$0"; exit 2 ;;
esac
