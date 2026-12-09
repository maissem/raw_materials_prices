"""Importations de l'UE depuis le reste du monde, par produit et par pays d'origine.

Source : Eurostat Comext, jeu de données DS-045409 (« EU trade since 1988 by HS2-4-6 and CN8 »).
Réutilisation libre avec citation de la source (politique de copyright d'Eurostat).
"""

import itertools
import time

import pandas as pd
import requests

API = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
SINCE = "2002-01"
REPORTER = "EU27_2020"  # les 27 pays de l'UE (composition actuelle) comme un seul bloc
EXTRA_EU = "EXT_EU27_2020"  # total des pays hors UE
PARTNER_LABELS: dict[str, str] = {}
EU27 = {"AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IT",
        "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"}


def _jsonstat_to_frame(d: dict) -> pd.DataFrame:
    """Transforme une réponse JSON-stat en tableau long (une ligne par valeur)."""
    ids = d["id"]
    cats = []
    for dim in ids:
        index = d["dimension"][dim]["category"]["index"]
        cats.append(sorted(index, key=index.get))
    rows = []
    values = d.get("value", {})
    for flat, combo in enumerate(itertools.product(*cats)):
        v = values.get(str(flat))
        if v is not None:
            rows.append((*combo, v))
    return pd.DataFrame(rows, columns=[*ids, "value"])


def fetch_code(code: str, retries: int = 3, reporter: str = REPORTER) -> pd.DataFrame:
    """Valeur (EUR) et quantité (kg) importées par l'UE (ou un pays membre) pour un code, tous pays d'origine, par mois."""
    params = [
        ("reporter", reporter),
        ("product", code),
        ("flow", "1"),  # 1 = importations
        ("indicators", "VALUE_IN_EUROS"),
        ("indicators", "QUANTITY_IN_100KG"),
        ("freq", "M"),
        ("sinceTimePeriod", SINCE),
        ("lang", "fr"),
    ]
    for attempt in range(retries):
        r = requests.get(API, params=params, timeout=180)
        if r.status_code == 200:
            break
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()
    d = r.json()
    if "error" in d or "dimension" not in d:
        return pd.DataFrame(columns=["partner", "month", "value_eur", "qty_kg"])
    for k, label in d["dimension"]["partner"]["category"]["label"].items():
        # « Etats-Unis (incl. Ile Navassa …) » -> « Etats-Unis »
        PARTNER_LABELS[k] = label.split(" (")[0]
    df = _jsonstat_to_frame(d)
    wide = df.pivot_table(index=["partner", "time"], columns="indicators", values="value", aggfunc="sum")
    wide = wide.reset_index().rename(columns={"time": "month"})
    wide["value_eur"] = wide.get("VALUE_IN_EUROS", 0)
    wide["qty_kg"] = wide.get("QUANTITY_IN_100KG", 0) * 100
    return wide[["partner", "month", "value_eur", "qty_kg"]].fillna(0)


def fetch_material(codes: list[str], reporter: str = REPORTER) -> pd.DataFrame:
    frames = [fetch_code(c, reporter=reporter) for c in codes]
    df = pd.concat(frames, ignore_index=True)
    return df.groupby(["partner", "month"], as_index=False)[["value_eur", "qty_kg"]].sum()
