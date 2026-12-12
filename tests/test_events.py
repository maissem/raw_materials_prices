"""Tests du catalogue d'événements et des séries de contexte.  python -m unittest discover tests"""

import datetime as dt
import sys
import unittest
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "collect"))

import build_events  # noqa: E402
import context  # noqa: E402
import impacts  # noqa: E402
import numpy as np  # noqa: E402
from check_events import validate  # noqa: E402
from events import EVENTS  # noqa: E402

IDS = ["vanille", "vanilline", "us-vanille", "us-vanilline", "miroir-vanille-madagascar", "export-vanille-madagascar",
       "cardamome", "cardamome-encheres", "us-cardamome", "orange", "us-orange", "us-vetiver", "miroir-vetiver-haiti",
       "girofle", "us-clou-girofle", "miroir-girofle-madagascar", "muscade", "macis", "us-noix-muscade", "us-macis"]


class Catalogue(unittest.TestCase):
    def test_catalogue_valide(self):
        self.assertEqual(validate(EVENTS, IDS), [])

    def test_detecte_les_erreurs(self):
        bad = [{**EVENTS[0], "id": "x-1", "date": "2031-02-30", "sources": [{"nom": "", "url": "http://a", "date": "?"}]},
               {**EVENTS[0], "id": "x-1", "regle": None, "portee": "matiere",
                "impacts": [{"matieres": ["inconnue"], "canal": "récolte", "sens": "monte", "sens_source": "source",
                             "delai": [6, 2], "pourquoi": "une explication assez longue"}]}]
        problems = " | ".join(validate(bad, IDS, today=dt.date(2026, 12, 8)))
        for txt in ("n'est pas une date réelle", "lien non sécurisé", "source sans nom", "sans date",
                    "en double", "aucune série", "sens doit être", "délai invalide"):
            self.assertIn(txt, problems)

    def test_vanille_ne_designe_pas_la_vanilline(self):
        e = {"impacts": [{"matieres": ["vanille"]}]}
        got = build_events.series_for(e, IDS)
        self.assertIn("miroir-vanille-madagascar", got)
        self.assertNotIn("vanilline", got)
        self.assertNotIn("us-vanilline", got)

    def test_zone_us(self):
        e = {"impacts": [{"matieres": ["vanille", "girofle"]}], "zone": "us"}
        self.assertEqual(build_events.series_for(e, IDS), ["us-vanille", "us-clou-girofle"])


def _serie(sid, origins=None, months=60):
    m = list(pd.period_range("2020-01", periods=months, freq="M").astype(str))
    return {"id": sid, "name": sid, "frequency": "mensuelle", "months": m,
            "total": {"eur_kg": [10.0] * months, "usd_kg": [11.0] * months, "qty_kg": [100.0] * months},
            "origins": [{"code": c, "label": c, "share": s} for c, s in (origins or [])]}


class Liens(unittest.TestCase):
    def test_un_cyclone_a_madagascar_ne_touche_que_les_series_malgaches(self):
        series = {"vanille": _serie("vanille", [("MG", 0.84), ("UG", 0.06)]),
                  "us-vanille": _serie("us-vanille", [("7880", 0.73), ("7780", 0.12)]),
                  "cardamome": _serie("cardamome", [("GT", 0.75)]),
                  "miroir-vanille-madagascar": _serie("miroir-vanille-madagascar"),
                  "us-vanille-ouganda": _serie("us-vanille-ouganda", [("7780", 1.0)])}
        e = next(x for x in EVENTS if x["id"] == "cyclone-enawo-2017")
        got = {l["serie"]: l for l in build_events.links_for(e, series, {})}
        self.assertEqual(set(got), {"vanille", "us-vanille", "miroir-vanille-madagascar"})
        self.assertEqual(got["us-vanille"]["exposition"], 0.73)  # code Census 7880 = Madagascar

    def test_mer_rouge_selon_les_origines(self):
        series = {"vanille": _serie("vanille", [("MG", 0.84)]), "orange": _serie("orange", [("BR", 0.64), ("US", 0.19)]),
                  "us-vanille": _serie("us-vanille", [("7880", 0.73)])}
        got = [l["serie"] for l in impacts.rule_links("mer-rouge", series, {})]
        self.assertEqual(got, ["vanille"])  # pas l'orange (Brésil), pas les importations américaines

    def test_el_nino_selon_les_pays(self):
        series = {"muscade": _serie("muscade", [("ID", 0.78), ("GD", 0.13)]), "vanille": _serie("vanille", [("MG", 0.84)])}
        got = impacts.rule_links("el-nino", series, {})
        self.assertEqual([l["serie"] for l in got], ["muscade"])
        self.assertIn("Indonésie", got[0]["pourquoi"])

    def test_sensibilite_petrole(self):
        months = pd.period_range("2005-01", periods=200, freq="M").astype(str)
        rng = np.random.default_rng(0)
        brent = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.08, 200))) * 60, index=months)
        lie = pd.Series(brent.shift(2).values * 0.5 + 20, index=months)   # suit le Brent avec 2 mois de retard
        libre = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.05, 200))) * 30, index=months)
        s1 = impacts.oil_sensitivity(lie, brent)
        self.assertEqual((s1["lien"], s1["decalage"]), ("net", 2))
        self.assertEqual(impacts.oil_sensitivity(libre, brent)["lien"], "non détecté")
        links = impacts.rule_links("petrole", {"a": _serie("a"), "b": _serie("b")}, {"a": s1, "b": {"lien": "non détecté"}})
        self.assertEqual([l["serie"] for l in links], ["a"])


class Contexte(unittest.TestCase):
    def test_oni(self):
        oni = context.parse_oni((HERE / "fixtures" / "oni_extrait.txt").read_text())
        self.assertEqual(oni["2015-12"], 2.59)  # NDJ 2015 → décembre 2015
        ep = context.enso_episodes(oni)
        nino = [e for e in ep if e["type"] == "el-nino"]
        self.assertEqual(len(nino), 1)
        self.assertEqual((nino[0]["debut"], nino[0]["fin"]), ("2014-10", "2016-05"))
        self.assertEqual(nino[0]["intensite"], "très fort")
        self.assertEqual([e for e in ep if e["type"] == "la-nina"], [])  # 2016 : trop court pour un épisode

    def test_brent(self):
        b = context.parse_brent((HERE / "fixtures" / "brent_extrait.csv").read_text())
        self.assertEqual(b["2026-10"], 123.93)
        self.assertNotIn("2026-12", b.index)  # valeur manquante « . »


class Mesure(unittest.TestCase):
    def test_variation_observee(self):
        months = pd.period_range("2015-01", "2020-12", freq="M").astype(str)
        s = pd.Series(100.0, index=months)
        s[s.index >= "2018-03"] = 150.0  # saut de 50 % en mars 2018
        s += pd.Series(range(len(s)), index=months) % 3  # petit bruit
        o = build_events.observed(s, "2018-03", (1, 6))
        self.assertEqual(o["statut"], "ok")
        self.assertAlmostEqual(o["variation"], 0.49, delta=0.03)
        self.assertTrue(o["inhabituel"])
        self.assertEqual(build_events.verdict("hausse", o), "confirme")
        self.assertEqual(build_events.verdict("baisse", o), "contraire")

    def test_trop_recent(self):
        s = pd.Series([1.0] * 30, index=pd.period_range("2024-07", periods=30, freq="M").astype(str))
        o = build_events.observed(s, s.index[-1])
        self.assertEqual(o["statut"], "indisponible")
        self.assertIn("trop récent", o["raison"])


if __name__ == "__main__":
    unittest.main()


def test_brent_reessaie_apres_delai_depasse(monkeypatch):
    import requests
    import context
    calls = []

    class Rep:
        text = (HERE / "fixtures" / "brent_extrait.csv").read_text()

        def raise_for_status(self):
            pass

    def fake_get(*a, **k):
        calls.append(1)
        if len(calls) < 2:
            raise requests.Timeout("délai dépassé")
        return Rep()

    monkeypatch.setattr(context.requests, "get", fake_get)
    monkeypatch.setattr(context.time, "sleep", lambda s: None)
    assert len(context.fetch_brent()) > 0 and len(calls) == 2


def test_ligne_base_pour_chaque_evenement():
    """La collecte du 2026-12-12 a échoué : la copie vers la base lisait un champ retiré du catalogue."""
    import store
    for e in EVENTS:
        row = store.event_row(e)
        assert row["id"] == e["id"] and isinstance(row["matieres"], str)
        assert row["zone"] in (None, "us")
    vanille = store.event_row(next(e for e in EVENTS if e["id"] == "cyclone-enawo-2017"))
    assert vanille["matieres"] == "vanille"


def test_brent_copie_eia_si_fred_ne_repond_pas(monkeypatch):
    import requests
    urls = []

    class Rep:
        text = "Date,Price\n2026-10-15,123.93\n2026-11-15,95.66\n"

        def raise_for_status(self):
            pass

    def fake_get(url, *a, **k):
        urls.append(url)
        if "fred" in url:
            raise requests.Timeout("délai dépassé")
        return Rep()

    monkeypatch.setattr(context.requests, "get", fake_get)
    monkeypatch.setattr(context.time, "sleep", lambda s: None)
    b = context.fetch_brent()
    assert list(b.index) == ["2026-10", "2026-11"] and urls[-1] == context.BRENT_MIRROR_URL
