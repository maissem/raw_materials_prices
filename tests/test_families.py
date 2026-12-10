"""Tests du classement du site en familles et matières.  python -m unittest discover tests"""

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "collect"))

import families  # noqa: E402
from materials import BRAZIL, COMPARISONS, COMTRADE, INDIA_MARKETS, MATERIALS, ORIGINS, PORTS, US_MATERIALS  # noqa: E402


def all_series_ids() -> list[str]:
    """Toutes les séries que la collecte peut publier, d'après materials.py."""
    ids = [m["id"] for m in MATERIALS + US_MATERIALS + INDIA_MARKETS + COMTRADE + BRAZIL]
    ids += ["cardamome-encheres"]
    ids += [f"{p['id']}-{m['id']}" for p in PORTS for m in MATERIALS]
    for o in ORIGINS:
        ids += [f"miroir-{o['id']}"] + ([f"ue-{o['id']}"] if o["eu"] else []) + ([f"us-{o['id']}"] if o["us"] else [])
    return ids


class Familles(unittest.TestCase):
    def test_chaque_serie_a_une_matiere(self):
        rows = [{"id": i, "category": "x"} for i in all_series_ids()]
        self.assertEqual(families.unassigned(rows), [])

    def test_index_publie_entierement_classe(self):
        index = json.loads((HERE.parent / "site" / "data" / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(families.unassigned(index["materials"]), [])

    def test_identifiants_et_familles(self):
        fam = {f["id"] for f in families.FAMILIES}
        ids = [m["id"] for m in families.MATIERES]
        self.assertEqual(len(ids), len(set(ids)), "identifiant de matière en double")
        for m in families.MATIERES:
            self.assertIn(m["family"], fam, m["id"])
            self.assertRegex(m["id"], r"^[a-z0-9-]{1,60}$")

    def test_catalogue(self):
        avail = ["vanille", "us-vanille", "nl-vanille", "uk-vanille", "us-iris", "brent"]
        cmp = [{"id": "vanille", "series": ["vanille", "us-vanille"]}, {"id": "orange", "series": ["orange"]}]
        cat = families.catalog(avail, cmp)
        self.assertEqual([f["id"] for f in cat], ["fleurs", "vanille-resines"])
        van = cat[1]["matieres"][0]
        self.assertEqual(van["series"], ["vanille", "us-vanille", "nl-vanille", "uk-vanille"])
        self.assertEqual(van["comparisons"], ["vanille"])
        self.assertEqual(families.unassigned([{"id": "brent", "category": "Contexte"}, {"id": "inconnue"}]), ["inconnue"])


if __name__ == "__main__":
    unittest.main()
