"""examples/false_alpha.py gives the results that the web page and its tests use."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "examples"), str(ROOT / "scripts")]
import false_alpha  # noqa: E402
import false_alpha_reference as reference  # noqa: E402

PARITY = json.loads((reference.PAGE / "parity.json").read_text())


def test_single_markets_match_the_browser_fixture():
    for row in PARITY:
        got = reference.market(row["seed"], row["market"], row["trials"], row["edge"], row["search"])
        assert got["passed"] == row["passed"]
        for key in ("t", "truth", "early_truth"):
            assert got[key] == pytest.approx(row[key], abs=1e-9)


def test_run_uses_the_same_markets_as_the_reference_script():
    result = false_alpha.run(seed=1, histories=5, trials=40)
    for name, row in result.items():
        rows = [reference.market(1, i, 40, 0.0, name) for i in range(5)]
        assert row["true"] == pytest.approx(sum(r["truth"] for r in rows) / 5)
        for check, share in zip(reference.CHECKS, row["accepted"].values()):
            assert share == pytest.approx(sum(r["passed"][check] for r in rows) / 5)


def test_default_run_prints_its_documented_result():
    result = false_alpha.run()
    assert result["adaptive"]["accepted"]["count the trials (Bonferroni)"] == pytest.approx(0.675)
    assert result["random"]["accepted"]["count the trials (Bonferroni)"] == 0
    assert result["adaptive"]["true"] == pytest.approx(-0.0364, abs=1e-4)


@pytest.mark.parametrize("bad", [{"trials": 50}, {"trials": 20}, {"histories": 0}, {"edge": 3}])
def test_run_rejects_settings_out_of_range(bad):
    with pytest.raises(ValueError):
        false_alpha.run(**bad)
