"""The customer package (tools/package.py): what it refuses, and what it puts in the zip."""

from __future__ import annotations

import hashlib
import os
import zipfile

import pytest

from tools import package as pk
from tools.licence.gen_mqh import placeholder, render
from tools.tester.plan import write_set_file

N = (1 << 2047) + 12345  # any 2048-bit modulus: the packager reads only the defines


def test_a_placeholder_licence_key_is_refused(tmp_path):
    key = tmp_path / "LicenceKey.mqh"
    key.write_text(placeholder())
    with pytest.raises(pk.PackageError, match="no licence key"):
        pk.licence(key)


def test_the_compiled_address_must_be_https(tmp_path):
    key = tmp_path / "LicenceKey.mqh"
    key.write_text(render(N, "https://trader.neke-test.net").replace("https://", "http://"))
    with pytest.raises(pk.PackageError, match="https"):
        pk.licence(key)
    key.write_text(render(N, "https://trader.neke-test.net"))
    assert pk.licence(key).url == "https://trader.neke-test.net"


def test_a_preset_that_switches_an_engine_on_is_refused(tmp_path):
    preset = tmp_path / "broker.set"
    write_set_file(preset, {"E1U_Enable": "true", "E2_Enable": "false"})
    with pytest.raises(pk.PackageError, match="E1U_Enable"):
        pk.check_presets([preset])
    write_set_file(preset, {"E1U_Enable": "false", "E2_Enable": "false"})
    pk.check_presets([preset])


def test_a_preset_that_carries_a_licence_key_is_refused(tmp_path):
    """MetaTrader's Save writes the key into the .set file; such a file must never be packaged."""
    preset = tmp_path / "saved-in-metatrader.set"
    write_set_file(preset, {"E1U_Enable": "false", "InpLicenceKey": "NK-AAAA-BBBB-CCCC-DDDD"})
    with pytest.raises(pk.PackageError, match="InpLicenceKey"):
        pk.check_presets([preset])
    write_set_file(preset, {"E1U_Enable": "false", "InpLicenceKey": ""})  # even an empty one would wipe the key
    with pytest.raises(pk.PackageError, match="InpLicenceKey"):
        pk.check_presets([preset])


def test_the_shipped_presets_pass():
    pk.check_presets(sorted(pk.PRESETS.glob("*.set")))


def test_an_ea_older_than_its_sources_is_refused(tmp_path):
    built, source = tmp_path / "NeketraderEA.ex5", tmp_path / "Risk.mqh"
    built.write_bytes(b"ex5")
    source.write_text("//")
    os.utime(built, (1_000, 1_000))
    with pytest.raises(pk.PackageError, match="older than"):
        pk.check_fresh(built, [source])
    os.utime(built, None)
    os.utime(source, (1_000, 1_000))
    pk.check_fresh(built, [source])


def test_the_package_holds_the_ea_presets_documents_and_checksums(tmp_path):
    ex5 = tmp_path / "NeketraderEA.ex5"
    ex5.write_bytes(b"compiled")
    preset = tmp_path / "exness-standard.set"
    write_set_file(preset, {"E1U_Enable": "false"})
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "install-guide.md").write_text("# Guide\n\nRead `risk-disclosure.md` first. *[screenshot]*\n")
    (docs / "risk-disclosure.md").write_text("# Risks\n\nYou can lose all your money.\n\nTODO: vendor's name.\n")
    lic = pk.Licence("abcd", "https://trader.neke-test.net")

    archive, warnings = pk.assemble(ex5, [preset], docs, lic, "1.2.3", tmp_path / "dist")

    assert archive.name == "NeketraderEA-1.2.3.zip"
    with zipfile.ZipFile(archive) as z:
        names = sorted(z.namelist())
        folder = "NeketraderEA-1.2.3/"
        assert all(n.startswith(folder) for n in names)
        inside = {n[len(folder) :] for n in names}
        assert {"NeketraderEA.ex5", "Presets/exness-standard.set", "READ ME FIRST.txt", "SHA256SUMS.txt"} <= inside
        assert not any(n.endswith((".mq5", ".mqh", ".md", ".pem")) for n in inside)
        sums = z.read(folder + "SHA256SUMS.txt").decode()
        for line in sums.splitlines():
            digest, name = line.split("  ", 1)
            assert hashlib.sha256(z.read(folder + name)).hexdigest() == digest
        read_me = z.read(folder + "READ ME FIRST.txt").decode()
        assert "https://trader.neke-test.net" in read_me and "Remove" in read_me
        guide = next(n for n in inside if n.startswith("Install guide"))
        assert "risk-disclosure.md" not in z.read(folder + guide).decode()
    assert any("[screenshot]" in w for w in warnings)
    assert any("TODO" in w for w in warnings)
