"""Tests des contrôles de plausibilité (collect/quality.py) sur des données fabriquées et sur les données publiées."""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "collect"))

import quality  # noqa: E402
from references import PRODUCTS, SERIES  # noqa: E402

MONTHS = [f"{y}-{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13)][:30]
RATE = 1.1


def _block(eur, qty):
    return {"eur_kg": eur, "usd_kg": [None if v is None else round(v * RATE, 2) for v in eur], "qty_kg": qty}


def _monthly(sid, eur, qty, origins=(), level=3):
    return {"id": sid, "name": sid, "category": "Test", "level": level, "frequency": "mensuelle", "codes": [],
            "source": {"name": "Test", "url": "https://example.org"}, "months": MONTHS,
            "total": _block(eur, qty), "origins": list(origins)}


def _origin(label, eur, qty, share):
    return {"code": label[:2], "label": label, "share": share, **_block(eur, qty)}


def _write(tmp, docs, comparisons=()):
    rows = []
    for d in docs:
        (tmp / f"{d['id']}.json").write_text(json.dumps(d), encoding="utf-8")
        m = d.get("total", d)
        rows.append({"id": d["id"], "name": d["name"], "category": "Test", "level": d["level"], "source": "Test",
                     "last_period": (d.get("months") or d.get("days"))[-1], "eur_kg": m["eur_kg"][-1]})
    (tmp / "index.json").write_text(json.dumps({"materials": rows, "comparisons": list(comparisons),
                                                "eur_usd": RATE}), encoding="utf-8")


def _load(tmp, sid):
    return json.loads((tmp / f"{sid}.json").read_text(encoding="utf-8"))


def _iris_case():
    n = len(MONTHS)
    china = _origin("Chine", [2.0] * n, [3000.0] * n, 0.04)
    france = _origin("France", [1500.0] * n, [100.0] * n, 0.9)
    total_qty = [3100.0] * n
    total_eur = [(2.0 * 3000 + 1500.0 * 100) / 3100] * n  # ≈ 50 €/kg : la moyenne brute trompeuse
    return _monthly("us-iris", total_eur, total_qty, [china, france])


def test_iris_average_is_corrected_without_impossible_origins(tmp_path):
    _write(tmp_path, [_iris_case()])
    quality.apply(tmp_path)
    d = _load(tmp_path, "us-iris")
    assert d["total"]["eur_kg"][-1] == pytest.approx(1500, rel=0.01)       # prix de la France retrouvé
    assert d["total"]["brut"]["eur_kg"][-1] == pytest.approx(50.32, rel=0.01)  # la moyenne brute est conservée
    assert d["total"]["usd_kg"][-1] == pytest.approx(1500 * RATE, rel=0.01)
    assert "Chine" in d["correction"]["text"]
    china = next(o for o in d["origins"] if o["label"] == "Chine")
    assert len(china["quality"]["implausible"]) == len(MONTHS)
    assert d["quality"]["product"]["children"][0]["key"] == "iris-rhizome"   # trois formes de produit exposées
    assert {c["key"] for c in d["quality"]["product"]["children"]} == {"iris-rhizome", "iris-beurre", "iris-absolue"}


def test_safran_average_excludes_cheap_declarations(tmp_path):
    """Le safran à 60 €/kg (déchets de fleur, carthame) est écarté de la moyenne ; le safran iranien reste."""
    n = len(MONTHS)
    iran = _origin("Iran", [1000.0] * n, [1000.0] * n, 0.5)
    autre = _origin("Turquie", [60.0] * n, [1000.0] * n, 0.5)
    _write(tmp_path, [_monthly("safran", [530.0] * n, [2000.0] * n, [iran, autre])])
    quality.apply(tmp_path)
    d = _load(tmp_path, "safran")
    assert d["total"]["eur_kg"][-1] == pytest.approx(1000, rel=0.01)
    assert d["total"]["brut"]["eur_kg"][-1] == 530.0
    assert "Turquie" in d["correction"]["text"]


def test_impossible_point_is_hidden_but_kept_and_explained(tmp_path):
    n = len(MONTHS)
    eur = [40.0] * n
    eur[10] = 0.1  # muscade à 10 centimes le kilo : impossible
    _write(tmp_path, [_monthly("muscade", eur, [5000.0] * n)])
    quality.apply(tmp_path)
    d = _load(tmp_path, "muscade")
    assert d["total"]["eur_kg"][10] is None
    assert d["total"]["brut"]["eur_kg"][10] == 0.1
    flag = next(f for f in d["quality"]["flags"] if f["period"] == MONTHS[10])
    assert flag["action"] == "écarté" and flag["code"] == "impossible" and "borne" in flag["text"]


def test_spike_small_volume_is_hidden_normal_volume_is_only_flagged(tmp_path):
    n = len(MONTHS)
    base = [10.0 + (i % 3) * 0.3 for i in range(n)]
    eur, qty = list(base), [5000.0] * n
    eur[8], qty[8] = 28.0, 400.0   # pic sur un tout petit volume
    eur[20] = 28.0                 # pic sur un volume normal
    _write(tmp_path, [_monthly("cardamome", eur, qty)])
    quality.apply(tmp_path)
    flags = {f["period"]: f for f in _load(tmp_path, "cardamome")["quality"]["flags"]}
    assert flags[MONTHS[8]]["action"] == "écarté"
    assert flags[MONTHS[20]]["action"] == "signalé"


def test_rarity_and_concentration_widen_the_thresholds():
    assert quality.tolerance(quality.product_for("vanille")) > 1          # Madagascar > 80 %
    assert quality.tolerance(quality.product_for("us-iris")) == 1         # le code lui-même n'a pas de producteurs
    assert quality.tolerance({"key": "x", "rarity": {"level": "très élevée"},
                              "producers": [{"country": "A", "share": 0.9}]}) == 2


def test_score_ranks_auction_above_mixed_customs_code(tmp_path):
    n = len(MONTHS)
    auction = {"id": "cardamome-encheres", "name": "c", "category": "T", "level": 2, "frequency": "quotidienne",
               "source": {"name": "T", "url": "https://example.org"}, "days": [f"2026-01-{i + 1:02d}" for i in range(28)],
               "eur_kg": [25.0] * 28, "usd_kg": [27.5] * 28, "qty_kg": [9000.0] * 28}
    _write(tmp_path, [auction, _iris_case()])
    quality.apply(tmp_path)
    a, b = _load(tmp_path, "cardamome-encheres")["quality"], _load(tmp_path, "us-iris")["quality"]
    assert a["score"] > b["score"]
    assert a["grade"] == "élevée"
    assert all(r["text"] for r in b["reasons"])


def test_processing_is_idempotent(tmp_path):
    _write(tmp_path, [_iris_case()])
    quality.apply(tmp_path)
    first = (tmp_path / "us-iris.json").read_text(encoding="utf-8")
    quality.apply(tmp_path)
    assert (tmp_path / "us-iris.json").read_text(encoding="utf-8") == first


def test_references_are_consistent_and_sourced():
    for key, p in PRODUCTS.items():
        lo, hi = p["bounds"]
        assert 0 < lo < hi, key
        for rg in p.get("ranges", []):
            assert lo <= rg["lo"] < rg["hi"] <= hi, key
            assert rg["sources"], key
            assert rg["from"] <= rg["to"], key
    for sid, cfg in SERIES.items():
        assert cfg["product"] in PRODUCTS, sid
        for prod in (cfg.get("origins") or {}).values():
            assert prod in PRODUCTS, sid
    # l'iris est bien séparé en trois formes aux prix ordonnés
    r, b, a = (PRODUCTS[k]["ranges"][0] for k in ("iris-rhizome", "iris-beurre", "iris-absolue"))
    assert r["hi"] < b["lo"] and b["hi"] < a["lo"]


def test_published_data_passes_self_checks(tmp_path):
    """Auto-évaluation sur les vraies données publiées (copie : le dépôt n'est pas modifié)."""
    src = ROOT / "site" / "data"
    dst = tmp_path / "data"
    shutil.copytree(src, dst)
    report = quality.apply(dst)
    failed = [c for c in report["checks"] if not c["ok"]]
    assert not failed, failed
    iris = json.loads((dst / "us-iris.json").read_text(encoding="utf-8"))
    last = next(v for v in reversed(iris["total"]["eur_kg"]) if v is not None)
    assert last >= 300
