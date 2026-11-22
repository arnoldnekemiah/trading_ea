"""Build the package customers receive: dist/NeketraderEA-<version>/ and dist/NeketraderEA-<version>.zip
(PRD 7.1 EA-FR-4, 7.12).

    .venv/bin/python -m tools.package                # compile the EA, check it, assemble the package
    .venv/bin/python -m tools.package --no-compile   # use build/ex5/NeketraderEA.ex5 as it is

The package holds the direct-sale EA (`NeketraderEA.ex5`, licence key and address compiled in), the broker presets,
the install guide and the risk disclosure (as HTML when pandoc is installed, as text otherwise), a short
"READ ME FIRST.txt" and the SHA-256 of every file. No source code, no Market build, no test script.

It refuses to build when:
  - LicenceKey.mqh is the placeholder, or its address is not https (tools/licence/gen_mqh.py makes it);
  - the compiled EA is older than any of its sources;
  - a shipped preset switches an engine on (no preset ships switched on unless it passed the gate, CLAUDE.md), or
    carries a licence key line (a preset saved from MetaTrader holds the owner's key), or an input of the owner
    build's engine E6;
  - the EA to package is not NeketraderEA.ex5 (the owner build, NeketraderEA_Owner.ex5, never ships: PRD 16 B34).
It warns, and still builds, when a customer document still has TODO notes, placeholders or missing screenshots.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from tools.presets import NOT_IN_PRESETS
from tools.presets import PURPOSE as PRESET_PURPOSE
from tools.tester.run import read_set

ROOT = Path(__file__).resolve().parents[1]
EA_SOURCE = ROOT / "mql5" / "Experts" / "Neke" / "NeketraderEA.mq5"
EA_BUILT = ROOT / "build" / "ex5" / "NeketraderEA.ex5"
OWNER_PREFIX = "E6_"  # the inputs of the owner build's engine (mql5/Include/Neke/EngineInputsOwner.mqh)
INCLUDE = ROOT / "mql5" / "Include" / "Neke"
PRESETS = ROOT / "mql5" / "Presets" / "Neke"
DIST = ROOT / "dist"
# (source in docs/, name in the package, title)
DOCUMENTS = [
    ("install-guide.md", "Install guide", "Neketrader EA: install guide"),
    ("risk-disclosure.md", "Risk disclosure", "Neketrader EA: risk disclosure"),
]
DOC_PURPOSE = {
    "Install guide": "every step, the panel, the settings, what to do when something is wrong",
    "Risk disclosure": "read this first",
}
# what in a customer document still needs the owner
UNFINISHED = re.compile(r"TODO|\[screenshot\]|[Pp]laceholder|Draft \d")
STYLE = """<style>
body{font:16px/1.55 -apple-system,"Segoe UI",Roboto,Arial,sans-serif;max-width:52rem;margin:2rem auto;
  padding:0 1rem;color:#1d1d1f}
h1,h2,h3{line-height:1.25}code{background:#f2f2f2;padding:0 .25em;border-radius:3px}
table{border-collapse:collapse;margin:1rem 0}
th,td{border:1px solid #ccc;padding:.35rem .6rem;text-align:left;vertical-align:top}
blockquote{border-left:4px solid #c0392b;margin:1rem 0;padding:.2rem 1rem;background:#fdf2f0}
</style>
"""


class PackageError(Exception):
    """A reason the package must not be built."""


@dataclass
class Licence:
    key_id: str
    url: str


def version(types_mqh: Path = INCLUDE / "Types.mqh") -> str:
    m = re.search(r'#define\s+NK_VERSION\s+"([^"]+)"', types_mqh.read_text())
    if not m:
        raise PackageError(f"NK_VERSION not found in {types_mqh}")
    return m.group(1)


def licence(key_mqh: Path = INCLUDE / "LicenceKey.mqh") -> Licence:
    """The licence key id and address compiled into the EA; a placeholder or a non-https address is refused."""
    text = key_mqh.read_text()
    present = re.search(r"#define\s+NK_LIC_KEY_PRESENT\s+(\d)", text)
    key_id = re.search(r'#define\s+NK_LIC_KEY_ID\s+"([^"]*)"', text)
    url = re.search(r'#define\s+NK_LIC_DEFAULT_URL\s+"([^"]*)"', text)
    if not present or present.group(1) != "1" or not key_id or not key_id.group(1):
        raise PackageError(
            "the EA carries no licence key (LicenceKey.mqh is the placeholder): run "
            "`python -m tools.licence.gen_mqh public.pem --url https://<licence domain>` first"
        )
    if not url or not url.group(1).startswith("https://"):
        raise PackageError("the licence address compiled into the EA must start with https:// (LicenceKey.mqh)")
    return Licence(key_id.group(1), url.group(1))


# compiled into the owner build only (behind NEKE_OWNER_BUILD): a change to them does not make the customer EA stale
OWNER_ONLY_SOURCES = ("EngineInputsOwner.mqh", "OverlapScalper.mqh")


def sources() -> list[Path]:
    return [EA_SOURCE, *sorted(p for p in INCLUDE.rglob("*.mqh") if p.name not in OWNER_ONLY_SOURCES)]


def shown(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def check_fresh(built: Path, inputs: list[Path]) -> None:
    if not built.exists():
        raise PackageError(f"{shown(built)} not found: compile first (scripts/compile.sh)")
    newest = max(inputs, key=lambda p: p.stat().st_mtime)
    if newest.stat().st_mtime > built.stat().st_mtime:
        raise PackageError(f"{built.name} is older than {shown(newest)}: compile again")


def check_presets(presets: list[Path]) -> None:
    if not presets:
        raise PackageError(f"no preset in {PRESETS.relative_to(ROOT)}: run `python -m tools.presets`")
    for preset in presets:
        values = read_set(preset)
        on = sorted(k for k, v in values.items() if k.endswith("_Enable") and v.strip().lower() == "true")
        if on:
            raise PackageError(f"{preset.name} switches {', '.join(on)} on: a shipped preset keeps every engine off")
        # a preset saved from MetaTrader holds the owner's licence key: it must never reach a customer
        licence_lines = sorted(set(values) & set(NOT_IN_PRESETS))
        if licence_lines:
            raise PackageError(f"{preset.name} carries {', '.join(licence_lines)}: a shipped preset holds no licence")
        owner = sorted(k for k in values if k.startswith(OWNER_PREFIX))
        if owner:
            raise PackageError(f"{preset.name} carries {owner[0]}: engine E6 is in the owner build only")


def check_not_owner_build(ex5: Path) -> None:
    """Only the customer EA ships; the owner build (engine E6, PRD 16 B34) never does."""
    if ex5.name != EA_BUILT.name:
        raise PackageError(f"{ex5.name} is not {EA_BUILT.name}: only the customer EA is packaged")


def unfinished(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if UNFINISHED.search(line)]


def customer_text(source: str, text: str) -> str:
    """The document as a customer reads it in the package: file references point at the package's own files."""
    for name, packaged, _ in DOCUMENTS:
        text = text.replace(f"`{name}`", f'"{packaged}"').replace(name, packaged)
    return text


def write_document(text: str, target_stem: Path, title: str) -> Path:
    """HTML through pandoc when it is installed, plain text otherwise."""
    pandoc = shutil.which("pandoc")
    if pandoc is None:
        target = target_stem.with_suffix(".txt")
        target.write_text(text.replace("\n", "\r\n"), encoding="utf-8")
        return target
    target = target_stem.with_suffix(".html")
    with tempfile.TemporaryDirectory() as tmp:
        style = Path(tmp) / "style.html"
        style.write_text(STYLE)
        source = Path(tmp) / "doc.md"
        source.write_text(text)
        subprocess.run(
            [
                pandoc,
                "-s",
                "-f",
                "gfm",
                "-t",
                "html5",
                "--metadata",
                f"pagetitle={title}",
                "-H",
                str(style),
                "-o",
                str(target),
                str(source),
            ],
            check=True,
        )
    return target


def read_me(ver: str, lic: Licence, presets: list[str], docs: list[str]) -> str:
    names = ["NeketraderEA.ex5", *["Presets/" + p for p in presets], *docs, "SHA256SUMS.txt"]
    w = max(30, max(len(n) for n in names) + 2)
    lines = [
        f"Neketrader EA {ver} for MetaTrader 5",
        "",
        "Trading can lose all the money in your account. The EA does not promise a profit. Its trading engines are",
        "experimental and arrive switched off. Read the risk disclosure first, and start on a demo account.",
        "",
        "In this folder",
        f"  {'NeketraderEA.ex5':<{w}}the Expert Advisor",
        *[
            f"  {'Presets/' + p:<{w}}{PRESET_PURPOSE.get(Path(p).stem, 'settings for that broker and account type')}"
            for p in presets
        ],
        *[f"  {d:<{w}}{DOC_PURPOSE.get(Path(d).stem, '')}" for d in docs],
        f"  {'SHA256SUMS.txt':<{w}}checksums of these files",
        "",
        "Install (the install guide has every step, and what to do when something is wrong)",
        "  1. MetaTrader 5: File > Open Data Folder. Copy NeketraderEA.ex5 into MQL5/Experts and the .set file into",
        "     MQL5/Presets. Copy the files, not this folder.",
        "  2. Navigator > Expert Advisors > right-click > Refresh.",
        "  3. Tools > Options > Expert Advisors: tick 'Allow algorithmic trading'.",
        "     Real accounts: also tick 'Allow WebRequest for listed URL' and add exactly",
        f"     {lic.url}",
        "  4. Drag NeketraderEA onto ONE chart. Common tab: tick 'Allow Algo Trading'. Inputs tab: Load the preset",
        "     for your account (see the list above); real accounts type the licence key into LicenceKey. OK.",
        "  5. The panel appears in Off. Choose Watch to see what it would do without trading.",
        "",
        "A demo account needs no licence key. On a real account without a valid key the EA runs in Watch only.",
        "",
        "Remove: right-click the chart > Expert List > select NeketraderEA > Remove. Open trades stay open with",
        "their stop loss and take profit; close them yourself if you want them closed. To uninstall, delete",
        "MQL5/Experts/NeketraderEA.ex5 and the preset, then refresh the Navigator.",
        "",
        f"Licence server: {lic.url}   (key id {lic.key_id})",
    ]
    return "\r\n".join(lines) + "\r\n"


def assemble(
    ex5: Path, presets: list[Path], docs_dir: Path, lic: Licence, ver: str, dist: Path
) -> tuple[Path, list[str]]:
    """Write dist/NeketraderEA-<ver>/ and its zip; return the zip and the warnings."""
    check_not_owner_build(ex5)
    name = f"NeketraderEA-{ver}"
    folder = dist / name
    if folder.exists():
        shutil.rmtree(folder)
    (folder / "Presets").mkdir(parents=True)
    shutil.copy2(ex5, folder / "NeketraderEA.ex5")
    for preset in presets:
        shutil.copy2(preset, folder / "Presets" / preset.name)
    warnings: list[str] = []
    written: list[str] = []
    for source, packaged, title in DOCUMENTS:
        text = (docs_dir / source).read_text()
        warnings += [f"{source}: {line}" for line in unfinished(text)]
        written.append(write_document(customer_text(source, text), folder / packaged, title).name)
    (folder / "READ ME FIRST.txt").write_text(read_me(ver, lic, [p.name for p in presets], written), encoding="utf-8")
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder).as_posix()}" for p in files]
    # the format of sha256sum / shasum -c, with plain line ends so those tools read it
    (folder / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    archive = dist / f"{name}.zip"
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(q for q in folder.rglob("*") if q.is_file()):
            z.write(p, f"{name}/{p.relative_to(folder).as_posix()}")
    return archive, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-compile", action="store_true", help="package build/ex5/NeketraderEA.ex5 as it is")
    args = parser.parse_args(argv)
    try:
        ver = version()
        lic = licence()
        if not args.no_compile:
            compile_sh = str(ROOT / "scripts" / "compile.sh")
            done = subprocess.run([compile_sh, str(EA_SOURCE)], capture_output=True, text=True)
            if done.returncode != 0:
                raise PackageError("the EA did not compile without warnings:\n" + done.stdout + done.stderr)
        check_fresh(EA_BUILT, sources())
        presets = sorted(PRESETS.glob("*.set"))
        check_presets(presets)
        archive, warnings = assemble(EA_BUILT, presets, ROOT / "docs", lic, ver, DIST)
    except PackageError as e:
        print(f"NOT PACKAGED: {e}", file=sys.stderr)
        return 1
    print(f"{archive.relative_to(ROOT)}  ({archive.stat().st_size // 1024} KB)")
    print(f"  EA {ver}, licence server {lic.url}, key id {lic.key_id}")
    for p in sorted((DIST / archive.stem).rglob("*")):
        if p.is_file():
            print(f"  {p.relative_to(DIST / archive.stem).as_posix()}")
    if warnings:
        print(f"\n{len(warnings)} unfinished line(s) in the customer documents (they ship as written):")
        for w in warnings:
            print(f"  {w[:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
