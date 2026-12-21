"""Organisation du site : familles de matières, puis matières, puis séries de prix.

Une « matière » (la vanille, le clou de girofle…) réunit toutes les séries qui la mesurent,
quelle que soit leur source : importations de l'UE et des États-Unis, pays-ports, exportations
des pays producteurs, prix par pays d'origine, enchères et marchés. Une « famille » regroupe
les matières comme le fait un parfumeur (agrumes, fleurs, épices, bois…).

La première série de chaque matière est sa série « vedette » : celle dont le prix s'affiche
sur la page d'accueil (si elle a un prix publié, sinon la suivante).

Chaque série publiée doit appartenir à au moins une matière : tests/test_families.py le vérifie.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

FAMILIES = [
    {"id": "agrumes", "name": "Agrumes",
     "description": "Huiles pressées à froid des zestes, et petit-grain tiré des feuilles de bigaradier : les notes de tête fraîches."},
    {"id": "fleurs", "name": "Fleurs",
     "description": "Huiles, concrètes et absolues de fleurs, et iris : les matières les plus chères de la parfumerie."},
    {"id": "epices", "name": "Épices",
     "description": "Épices entières et leurs huiles essentielles, cotées sur les marchés indiens et dans les douanes."},
    {"id": "bois", "name": "Bois et racines",
     "description": "Santal, cèdre, vétiver, patchouli : les notes de fond boisées."},
    {"id": "vanille-resines", "name": "Vanille, résines et baumes",
     "description": "Gousses de vanille et résinoïdes (benjoin, labdanum, oliban) : les notes ambrées et gourmandes."},
    {"id": "aromatiques", "name": "Herbes et menthes",
     "description": "Menthes, lavande, romarin, citronnelle, eucalyptus : les notes aromatiques."},
    {"id": "synthese", "name": "Molécules de synthèse",
     "description": "Molécules produites par l'industrie chimique, souvent moins chères que leur équivalent naturel."},
]

# Séries des pays-ports (« nl-vanille », « uk-citron »…) : elles rejoignent la matière de la série Eurostat de même nom.
PORT_PREFIXES = ("nl-", "es-", "uk-")

MATIERES = [
    # Agrumes
    {"id": "orange", "name": "Orange", "family": "agrumes", "form": "huile essentielle",
     "series": ["orange", "us-orange", "export-orange-bresil", "bresil-orange"]},
    {"id": "citron", "name": "Citron", "family": "agrumes", "form": "huile essentielle",
     "series": ["citron", "us-citron", "export-citron-argentine", "miroir-citron-argentine",
                "ue-citron-argentine", "us-citron-argentine"]},
    {"id": "bergamote", "name": "Bergamote", "family": "agrumes", "form": "huile essentielle",
     "series": ["us-bergamote"]},
    {"id": "lime", "name": "Lime (citron vert)", "family": "agrumes", "form": "huile essentielle",
     "series": ["bresil-lime"]},
    {"id": "petitgrain", "name": "Petit-grain", "family": "agrumes", "form": "huile essentielle",
     "series": ["us-petitgrain"]},
    # Fleurs
    {"id": "rose", "name": "Rose", "family": "fleurs", "form": "huile, concrète, absolue", "ref": "rose",
     "series": ["rose", "us-rose", "export-huiles-bulgarie"]},
    {"id": "jasmin", "name": "Jasmin", "family": "fleurs", "form": "huile, absolue", "ref": "jasmin",
     "series": ["us-jasmin"]},
    {"id": "iris", "name": "Iris", "family": "fleurs", "form": "beurre, absolue", "ref": "iris",
     "series": ["us-iris"]},
    {"id": "ylang", "name": "Ylang-ylang", "family": "fleurs", "form": "huile essentielle", "ref": "ylang",
     "series": ["us-ylang", "miroir-ylang-comores", "ue-ylang-comores", "us-ylang-comores",
                "export-huiles-comores", "girofle-ylang"]},
    {"id": "geranium", "name": "Géranium", "family": "fleurs", "form": "huile essentielle",
     "series": ["us-geranium"]},
    # Épices
    {"id": "cardamome", "name": "Cardamome", "family": "epices", "form": "graines",
     "series": ["cardamome-encheres", "cardamome", "us-cardamome", "export-cardamome-guatemala", "export-cardamome-inde"]},
    {"id": "girofle", "name": "Clou de girofle", "family": "epices", "form": "clous et huile",
     "series": ["girofle", "us-clou-girofle", "girofle-cochin", "export-girofle-indonesie", "export-girofle-madagascar",
                "miroir-girofle-madagascar", "ue-girofle-madagascar", "us-girofle-madagascar", "us-girofle", "girofle-ylang"]},
    {"id": "muscade", "name": "Noix de muscade", "family": "epices", "form": "noix et huile",
     "series": ["muscade", "us-noix-muscade", "muscade-cochin", "export-muscade-indonesie", "us-muscade"]},
    {"id": "macis", "name": "Macis", "family": "epices", "form": "fleur de muscade",
     "series": ["macis", "us-macis", "macis-cochin", "export-macis-indonesie"]},
    {"id": "safran", "name": "Safran", "family": "epices", "form": "stigmates", "ref": "safran",
     "series": ["safran", "us-safran", "export-safran-iran", "miroir-safran-iran", "ue-safran-iran", "export-safran-espagne"]},
    # Bois et racines
    {"id": "santal", "name": "Santal", "family": "bois", "form": "huile essentielle", "ref": "santal",
     "series": ["us-santal"]},
    {"id": "cedre", "name": "Cèdre", "family": "bois", "form": "huile essentielle",
     "series": ["us-cedre"]},
    {"id": "vetiver", "name": "Vétiver", "family": "bois", "form": "huile essentielle", "ref": "vetiver",
     "series": ["us-vetiver", "miroir-vetiver-haiti", "us-vetiver-haiti"]},
    {"id": "patchouli", "name": "Patchouli", "family": "bois", "form": "huile essentielle", "ref": "patchouli",
     "series": ["us-patchouli", "export-huiles-indonesie", "miroir-patchouli-indonesie", "us-patchouli-indonesie"]},
    {"id": "bois-de-rose", "name": "Bois de rose", "family": "bois", "form": "huile essentielle",
     "series": ["bresil-bois-de-rose"]},
    # Vanille, résines et baumes
    {"id": "vanille", "name": "Vanille", "family": "vanille-resines", "form": "gousses", "ref": "vanille",
     "series": ["vanille", "us-vanille", "export-vanille-madagascar", "export-vanille-indonesie",
                "miroir-vanille-madagascar", "ue-vanille-madagascar", "us-vanille-madagascar"]},
    {"id": "resinoides", "name": "Résinoïdes", "family": "vanille-resines", "form": "benjoin, labdanum, oliban…",
     "series": ["resinoides", "us-resinoides"]},
    # Herbes et menthes
    {"id": "menthe-poivree", "name": "Menthe poivrée", "family": "aromatiques", "form": "huile essentielle",
     "series": ["menthe-poivree", "us-menthe-poivree", "export-menthe-poivree-inde"]},
    {"id": "menthe-champs", "name": "Menthe des champs", "family": "aromatiques", "form": "huile (et autres menthes)",
     "series": ["menthes", "us-menthe-champs", "export-menthes-inde"]},
    {"id": "lavande", "name": "Lavande et lavandin", "family": "aromatiques", "form": "huile essentielle",
     "series": ["us-lavande"]},
    {"id": "romarin", "name": "Romarin", "family": "aromatiques", "form": "huile essentielle",
     "series": ["us-romarin"]},
    {"id": "citronnelle", "name": "Citronnelle", "family": "aromatiques", "form": "huile essentielle",
     "series": ["us-citronnelle"]},
    {"id": "eucalyptus", "name": "Eucalyptus", "family": "aromatiques", "form": "huile essentielle",
     "series": ["bresil-eucalyptus"]},
    {"id": "huiles-chine", "name": "Huiles de Chine (litsée, eucalyptus, badiane…)", "family": "aromatiques",
     "form": "huiles essentielles", "series": ["export-huiles-chine"]},
    # Molécules de synthèse
    {"id": "vanilline", "name": "Vanilline", "family": "synthese", "form": "molécule de synthèse",
     "series": ["vanilline", "us-vanilline", "export-vanilline-chine", "miroir-vanilline-chine",
                "ue-vanilline-chine", "us-vanilline-chine"]},
    {"id": "menthol", "name": "Menthol", "family": "synthese", "form": "cristaux",
     "series": ["menthol", "us-menthol", "export-menthol-inde", "export-menthol-chine"]},
]

# Catégories qui ne sont pas des matières de parfumerie (séries de contexte : Brent, El Niño).
NOT_MATERIALS = {"Contexte"}


def series_of(m: dict, available: list[str]) -> list[str]:
    """Séries publiées d'une matière, dans l'ordre de préférence, pays-ports compris."""
    out = [s for s in m["series"] if s in available]
    for base in m["series"]:
        out += [s for s in available if s.startswith(PORT_PREFIXES) and s[3:] == base and s not in out]
    return out


def catalog(available: list[str], comparisons: list[dict]) -> list[dict]:
    """Familles → matières → séries, limité aux séries publiées. Les comparaisons de sources sont rattachées
    à la matière dont elles partagent au moins une série."""
    families = []
    for f in FAMILIES:
        items = []
        for m in (x for x in MATIERES if x["family"] == f["id"]):
            series = series_of(m, available)
            if not series:
                continue
            cmp = [c["id"] for c in comparisons if set(c["series"]) & set(series)]
            items.append({k: v for k, v in {"id": m["id"], "name": m["name"], "form": m.get("form"),
                                             "ref": m.get("ref"), "series": series, "comparisons": cmp}.items() if v})
        if items:
            families.append({**f, "matieres": items})
    return families


def unassigned(index_rows: list[dict]) -> list[str]:
    """Séries publiées qui n'appartiennent à aucune matière."""
    ids = [r["id"] for r in index_rows if r.get("category") not in NOT_MATERIALS]
    placed = {s for m in MATIERES for s in series_of(m, ids)}
    return [i for i in ids if i not in placed]


def add_to_index(index_path: Path) -> list[str]:
    """Ajoute le classement par familles à index.json. Renvoie les séries non classées."""
    doc = json.loads(index_path.read_text(encoding="utf-8"))
    rows = doc["materials"]
    doc["families"] = catalog([r["id"] for r in rows], doc.get("comparisons", []))
    index_path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return unassigned(rows)


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "site" / "data" / "index.json"
    missing = add_to_index(path)
    print("Séries sans matière :", ", ".join(missing) if missing else "aucune")
