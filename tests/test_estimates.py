"""Tests des prix estimés par les rendements (collect/yields.py et collect/estimates.py)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collect"))

import estimates  # noqa: E402
from families import MATIERES  # noqa: E402
from references import SERIES  # noqa: E402
from yields import DEFAULT_SHARE, TRANSFORMATIONS  # noqa: E402


def test_both_directions():
    raw, product = {"lo": 2.0, "hi": 3.0}, {"lo": 100.0, "hi": 200.0}
    assert estimates.product_range(raw, [10, 20], [0.4, 0.8]) == {"lo": 25.0, "hi": 150.0, "material_cost": 20.0}
    assert estimates.raw_range(product, [10, 20], [0.4, 0.8]) == {"lo": 2.0, "hi": 16.0}


@pytest.mark.parametrize("lo, hi, status", [
    (15, 15, "sous le coût matière"), (22, 22, "en dessous"), (20, 30, "cohérent"),
    (60, 60, "cohérent"), (151, 160, "au-dessus")])
def test_compare(lo, hi, status):
    assert estimates.compare({"lo": 25.0, "hi": 150.0, "material_cost": 20.0}, {"lo": lo, "hi": hi}) == status


def test_dollar_quote_is_converted_and_missing_series_ignored():
    quote = {"label": "x", "lo": 110, "hi": 220, "cur": "USD", "date": "2026-10", "source": {}}
    assert (estimates.observed(quote, 1.1)["lo"], estimates.observed(quote, 1.1)["hi"]) == (100.0, 200.0)
    assert estimates.observed({"series": "serie-absente"}, 1.1) is None


def test_series_average_is_weighted_over_last_twelve_months(monkeypatch):
    prices = {f"2025-{m:02d}": (1000.0, 1.0) for m in range(1, 13)}
    prices |= {f"2026-{m:02d}": (10.0, 1.0) for m in range(1, 12)}
    prices["2026-12"] = (20.0, 9.0)
    monkeypatch.setattr(estimates.verify, "monthly", lambda sid, partner: prices)
    monkeypatch.setattr(estimates.verify, "load", lambda sid: {"name": sid})
    p = estimates.observed({"series": "x"}, 1.1)
    assert p["lo"] == p["hi"] == pytest.approx((11 * 10 + 9 * 20) / 20)
    assert (p["from"], p["to"]) == ("2026-01", "2026-12")


def test_catalogue_is_sourced_and_linked():
    ids = [t["id"] for t in TRANSFORMATIONS]
    assert len(ids) == len(set(ids))
    for t in TRANSFORMATIONS:
        share = t.get("share", DEFAULT_SHARE)
        assert 0 < t["kg"][0] <= t["kg"][1], t["id"]
        assert 0 < share[0] < share[1] <= 1, t["id"]
        assert ("share" in t) == ("share_why" in t), t["id"]
        assert t["matiere"] in {m["id"] for m in MATIERES}, t["id"]
        assert t["raw_prices"] or t["product_prices"], t["id"]
        assert all(s["url"] and s["reliability"] for s in t["sources"]) and t["sources"], t["id"]
        for p in t["raw_prices"] + t["product_prices"]:
            assert p["series"] in SERIES if "series" in p else p["lo"] <= p["hi"] and p["source"]["url"], t["id"]
