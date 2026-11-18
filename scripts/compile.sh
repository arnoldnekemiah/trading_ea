#!/usr/bin/env bash
# Compile the MQL5 sources from the command line (PRD section 5, Phase 0).
#
#   scripts/compile.sh                 compile the EA, the scripts and the tests
#   scripts/compile.sh path/to/X.mq5   compile one file
#
# It uses the MetaEditor that ships with MetaTrader 5. On the Mac that is the copy inside the MT5 Wine prefix,
# run with the Wine bundled in "MetaTrader 5.app". Nothing is written into the MT5 installation: the standard
# library and our sources are mirrored into build/MQL5/ and compiled there.
# The .ex5 files are copied to build/ex5/. Any warning fails the build (zero-warnings rule).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MT5_PREFIX="${MT5_PREFIX:-$HOME/Library/Application Support/net.metaquotes.wine.metatrader5}"
MT5_DIR="${MT5_DIR:-$MT5_PREFIX/drive_c/Program Files/MetaTrader 5}"
WINE="${WINE:-/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine}"
EDITOR_WIN='C:\Program Files\MetaTrader 5\metaeditor64.exe'

if [ ! -f "$MT5_DIR/metaeditor64.exe" ]; then
  echo "MetaEditor not found in: $MT5_DIR" >&2
  echo "Install MetaTrader 5, or set MT5_PREFIX / MT5_DIR." >&2
  exit 2
fi
if [ ! -x "$WINE" ]; then
  echo "Wine not found at: $WINE (set WINE=...)" >&2
  exit 2
fi

BUILD="$ROOT/build"
MQLROOT="$BUILD/MQL5"      # must be called MQL5: the compiler finds includes and #resource files from that name
OUT="$BUILD/ex5"
LOGS="$BUILD/logs"
mkdir -p "$MQLROOT/Include" "$MQLROOT/Experts" "$MQLROOT/Scripts" "$OUT" "$LOGS"

# the standard library: a copy, refreshed when MetaTrader updates it
for item in "$MT5_DIR/MQL5/Include"/*; do
  name="$(basename "$item")"
  [ "$name" = "Neke" ] && continue
  if [ ! -e "$MQLROOT/Include/$name" ] || [ "$item" -nt "$MQLROOT/Include/$name" ]; then
    rm -rf "$MQLROOT/Include/$name"
    cp -R "$item" "$MQLROOT/Include/$name"
  fi
done
# our sources: mirrored into the build root on every run
rsync -a --delete --exclude '*.ex5' "$ROOT/mql5/Include/Neke/" "$MQLROOT/Include/Neke/"
rsync -a --delete --exclude '*.ex5' "$ROOT/mql5/Experts/Neke/" "$MQLROOT/Experts/Neke/"
rsync -a --delete --exclude '*.ex5' "$ROOT/mql5/Scripts/Neke/" "$MQLROOT/Scripts/Neke/"

if [ "$#" -gt 0 ]; then
  FILES=("$@")
else
  FILES=()
  while IFS= read -r f; do FILES+=("$f"); done < <(find "$ROOT/mql5/Experts" "$ROOT/mql5/Scripts" -name '*.mq5' | sort)
fi

export WINEPREFIX="$MT5_PREFIX" WINEDEBUG=-all
fail=0
for src in "${FILES[@]}"; do
  case "$src" in /*) abs="$src" ;; *) abs="$PWD/$src" ;; esac
  name="$(basename "$abs" .mq5)"
  log="$LOGS/$name.log"
  # the file the compiler sees: the mirror inside the build root; other files go into build/MQL5/Scripts/_tmp
  case "$abs" in
    "$ROOT/mql5/"*) seen="$MQLROOT/${abs#"$ROOT/mql5/"}" ;;
    *) mkdir -p "$MQLROOT/Scripts/_tmp"; cp "$abs" "$MQLROOT/Scripts/_tmp/"
       # include files next to it come along (a test may bring its own header)
       for h in "$(dirname "$abs")"/*.mqh; do [ -f "$h" ] && cp "$h" "$MQLROOT/Scripts/_tmp/"; done
       seen="$MQLROOT/Scripts/_tmp/$(basename "$abs")" ;;
  esac
  rm -f "${seen%.mq5}.ex5" "$log"
  "$WINE" "$EDITOR_WIN" "/compile:Z:$seen" "/log:Z:$log" >/dev/null 2>&1
  if [ ! -f "$log" ]; then
    echo "FAIL  $name: the compiler wrote no log"
    fail=1
    continue
  fi
  text="$(iconv -f UTF-16LE -t UTF-8 "$log" 2>/dev/null | tr -d '\r')"
  result="$(printf '%s\n' "$text" | grep -E '^Result:' | tail -1)"
  errors="$(printf '%s\n' "$result" | sed -E 's/^Result: ([0-9]+) errors?, ([0-9]+) warnings?.*/\1/')"
  warnings="$(printf '%s\n' "$result" | sed -E 's/^Result: ([0-9]+) errors?, ([0-9]+) warnings?.*/\2/')"
  if [ "$errors" = "0" ] && [ "$warnings" = "0" ] && [ -f "${seen%.mq5}.ex5" ]; then
    mv "${seen%.mq5}.ex5" "$OUT/$name.ex5"
    echo "ok    $name"
  else
    fail=1
    echo "FAIL  $name: ${result:-no result line}"
    printf '%s\n' "$text" | grep -E ' : (error|warning) ' | sed -E 's#^Z:.*[/\\]build[/\\]MQL5[/\\]#mql5/#' | tr '\\' '/' | head -40
    rm -f "${seen%.mq5}.ex5"
  fi
done
exit $fail
