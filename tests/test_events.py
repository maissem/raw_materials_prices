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
               {**EVENTS[0], "id": "x-1", "matieres": ["inconnue"]}]
        problems = " | ".join(validate(bad, IDS, today=dt.date(2026, 12, 8)))
        for txt in ("n'est pas une date réelle", "lien non sécurisé", "source sans nom", "sans date",
                    "en double", "aucune série"):
            self.assertIn(txt, problems)

    def test_vanille_ne_designe_pas_la_vanilline(self):
        e = {"matieres": ["vanille"]}
        got = build_events.series_for(e, IDS)
        self.assertIn("miroir-vanille-madagascar", got)
        self.assertNotIn("vanilline", got)
        self.assertNotIn("us-vanilline", got)

    def test_zone_us(self):
        e = {"matieres": ["vanille", "girofle"], "zone": "us"}
        self.assertEqual(build_events.series_for(e, IDS), ["us-vanille", "us-clou-girofle"])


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
        o = build_events.observed(s, "2018-03")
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
