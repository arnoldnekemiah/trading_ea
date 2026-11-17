"""Start one Strategy Tester run of the EA from the command line and collect its journals (PRD 5, 9.2).

    python -m tools.tester.run --symbol XAUUSDm --period M5 --from 2025-01-01 --to 2025-04-01 \
        --set mql5/Presets/Neke/exness-standard.set --input E1U_Enable=true --out out/tester/e1u-2025q1

It starts `terminal64.exe /config:<file>` with the terminal's own saved account (the tester needs a logged-in
account for its symbols and ticks), waits for it to close, and copies the EA's CSV journals (written to the
terminals' common Files folder, Neke/tester/) and the tester report to --out.

It REFUSES to run while that MetaTrader 5 is already open: starting a second copy of a running terminal does
nothing, and this tool never closes a terminal for you. Close MetaTrader 5 first. Nothing here places an order
on a broker account: the tester trades a simulated account.

On the Mac the terminal runs under the Wine bundled in "MetaTrader 5.app".
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from tools.tester.plan import tester_ini, write_set_file

HOME = Path.home()
MT5_PREFIX = Path(os.environ.get("MT5_PREFIX", HOME / "Library/Application Support/net.metaquotes.wine.metatrader5"))
MT5_DIR = Path(os.environ.get("MT5_DIR", MT5_PREFIX / "drive_c/Program Files/MetaTrader 5"))
WINE = Path(os.environ.get("WINE", "/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine"))
TERMINAL_WIN = "C:\\Program Files\\MetaTrader 5\\terminal64.exe"
ROOT = Path(__file__).resolve().parents[2]


def terminal_running() -> bool:
    out = subprocess.run(["pgrep", "-f", "terminal64.exe"], capture_output=True, text=True)
    return out.returncode == 0 and bool(out.stdout.strip())


def common_files() -> Path | None:
    users = MT5_PREFIX / "drive_c" / "users"
    for user in sorted(users.glob("*")) if users.exists() else []:
        folder = user / "AppData" / "Roaming" / "MetaQuotes" / "Terminal" / "Common" / "Files"
        if folder.exists():
            return folder
    return None


def read_set(path: Path) -> dict:
    """name=value pairs of a .set file (UTF-16 or UTF-8); ranges and comments are dropped."""
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8")
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(";") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        out[name.strip()] = value.split("||")[0].strip()
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--symbol", required=True, help="the broker's symbol of the tester chart, e.g. XAUUSDm")
    parser.add_argument("--period", default="M5")
    parser.add_argument("--from", dest="date_from", required=True, type=date.fromisoformat)
    parser.add_argument("--to", dest="date_to", required=True, type=date.fromisoformat)
    parser.add_argument("--set", dest="set_file", type=Path, help="a .set file with the EA's inputs")
    parser.add_argument("--input", action="append", default=[], metavar="NAME=VALUE", help="override one input")
    parser.add_argument(
        "--model", type=int, default=4, help="4 = every tick based on real ticks (default), 1 = 1 minute OHLC"
    )
    parser.add_argument("--deposit", type=float, default=10_000.0)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timeout-minutes", type=int, default=240)
    parser.add_argument("--dry-run", action="store_true", help="write the files, do not start the terminal")
    args = parser.parse_args(argv)

    inputs = read_set(args.set_file) if args.set_file else {}
    for item in args.input:
        name, _, value = item.partition("=")
        inputs[name.strip()] = value.strip()
    args.out.mkdir(parents=True, exist_ok=True)
    run_name = args.out.name
    set_name = f"neke-{run_name}.set"
    ini = tester_ini(
        args.symbol,
        args.period,
        args.date_from,
        args.date_to,
        set_name,
        f"neke-{run_name}",
        deposit=args.deposit,
        model=args.model,
    )
    (args.out / "tester.ini").write_bytes(ini.encode("utf-8"))
    write_set_file(args.out / set_name, inputs)
    if args.dry_run:
        print(f"dry run: tester.ini and {set_name} written to {args.out}")
        return 0

    if not (MT5_DIR / "terminal64.exe").exists() or not WINE.exists():
        print(f"MetaTrader 5 or its Wine was not found ({MT5_DIR}, {WINE}); set MT5_DIR / WINE", file=sys.stderr)
        return 2
    if terminal_running():
        print(
            "MetaTrader 5 is running. Close it first: a tester run needs to start its own terminal, and this "
            "tool never closes yours.",
            file=sys.stderr,
        )
        return 3
    ex5 = ROOT / "build" / "ex5" / "NeketraderEA.ex5"
    if not ex5.exists():
        print("build/ex5/NeketraderEA.ex5 not found: run scripts/compile.sh first", file=sys.stderr)
        return 2
    expert_dir = MT5_DIR / "MQL5" / "Experts" / "Neke"
    expert_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ex5, expert_dir / "NeketraderEA.ex5")
    profiles = MT5_DIR / "MQL5" / "Profiles" / "Tester"
    profiles.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.out / set_name, profiles / set_name)
    common = common_files()
    if common is not None:
        shutil.rmtree(common / "Neke" / "tester", ignore_errors=True)

    env = dict(os.environ, WINEPREFIX=str(MT5_PREFIX), WINEDEBUG="-all")
    config = "Z:" + str((args.out / "tester.ini").resolve()).replace("/", "\\")
    try:
        subprocess.run(
            [str(WINE), TERMINAL_WIN, f"/config:{config}"],
            env=env,
            timeout=args.timeout_minutes * 60,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        print("the tester run did not finish in time; MetaTrader 5 was left as it is", file=sys.stderr)
        return 4

    copied = 0
    common = common_files()
    if common is not None and (common / "Neke" / "tester").exists():
        for f in (common / "Neke" / "tester").glob("*"):
            shutil.copy2(f, args.out / f.name)
            copied += 1
    for report in MT5_DIR.glob(f"neke-{run_name}*"):
        shutil.copy2(report, args.out / report.name)
        copied += 1
    print(
        f"{copied} file(s) collected in {args.out}"
        if copied
        else "the run wrote no journal: see the terminal's Tester log (Tester/logs) for the reason"
    )
    return 0 if copied else 5


if __name__ == "__main__":
    sys.exit(main())
