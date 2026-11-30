"""PRD 9.4: the MQL5 unit tests run inside a MetaTrader 5 terminal (Scripts/Neke/Test_All.mq5) and write
MQL5/Files/Neke/tests/results.csv. scripts/collect_mt5_output.sh copies it to out/mt5/tests/results.csv, where
this test reads it. Without that file the test is skipped: the MQL5 code has then NOT been run, and the Python
mirror tests are the only evidence of its logic."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

RESULTS = Path(__file__).resolve().parents[1] / "out" / "mt5" / "tests" / "results.csv"
SUITES = {"clock", "indicators", "risk", "manage", "licence", "panel", "parity"}


@pytest.fixture(scope="module")
def rows():
    if not RESULTS.exists():
        pytest.skip(
            "no MQL5 test results: run Scripts/Neke/Test_All in MetaTrader 5, then scripts/collect_mt5_output.sh"
        )
    with RESULTS.open(newline="") as f:
        return list(csv.DictReader(f))


def test_every_suite_ran_and_passed(rows):
    summaries = {r["suite"]: r for r in rows if r["case"] == "summary"}
    assert SUITES <= set(summaries), f"suites that did not run: {sorted(SUITES - set(summaries))}"
    failed = {s: r["detail"] for s, r in summaries.items() if r["result"] != "PASS"}
    failures = [
        f"{r['suite']} / {r['case']}: {r['detail']}" for r in rows if r["result"] == "FAIL" and r["case"] != "summary"
    ]
    assert not failed, f"{failed}\n" + "\n".join(failures[:20])


def test_the_run_checked_what_it_should(rows):
    """A suite that passed by checking nothing is not a pass."""
    counts = {r["suite"]: int(r["detail"].split(" passed")[0]) for r in rows if r["case"] == "summary"}
    assert counts["clock"] > 5000 and counts["indicators"] > 10000 and counts["risk"] > 300
    assert counts["manage"] >= 400 and counts["licence"] >= 15 and counts["parity"] >= 9 + 4 * 15
    assert counts["panel"] >= 40
