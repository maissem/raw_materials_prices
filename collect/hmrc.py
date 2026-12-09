"""Importations du Royaume-Uni par produit et par pays d'origine.

Source : HM Revenue & Customs, Overseas Trade Statistics, API OData https://api.uktradeinfo.com
(sans clé ; données sous Open Government Licence v3.0, réutilisation libre avec mention de la source).
Les codes produits sont ceux de la nomenclature combinée à 8 chiffres, comme dans l'UE.
Les valeurs sont en livres sterling, les poids nets en kilos. Depuis 2021, les importations
depuis l'UE (flux 1) et depuis le reste du monde (flux 3) sont additionnées.
"""

import time

import pandas as pd
import requests

API = "https://api.uktradeinfo.com"
SINCE = 201001
TOTAL = "-"
COLUMNS = ["partner", "label", "month", "value_gbp", "qty_kg"]
_COUNTRIES: dict[int, tuple[str, str]] = {}


def _get(url: str, params: dict | None = None, retries: int = 3) -> dict:
    for attempt in range(retries):
        r = requests.get(url, params=params, timeout=180)
        if r.status_code == 200:
            return r.json()
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()
    return {}


def countries() -> dict[int, tuple[str, str]]:
    """Identifiant HMRC → (code ISO à 2 lettres, nom anglais)."""
    if not _COUNTRIES:
        d = _get(f"{API}/Country", {"$select": "CountryId,CountryCodeAlpha,CountryName"})
        for c in d["value"]:
            _COUNTRIES[c["CountryId"]] = ((c.get("CountryCodeAlpha") or "").strip() or f"X{c['CountryId']}",
                                          (c.get("CountryName") or "").strip())
    return _COUNTRIES


def _range(code: str) -> str:
    """Filtre OData sur un code à 6 ou 8 chiffres (les identifiants HMRC sont les codes NC8 en nombre)."""
    if len(code) == 8:
        return f"CommodityId eq {int(code)}"
    lo = int(code.ljust(8, "0"))
    hi = int(code.ljust(8, "9"))
    return f"(CommodityId ge {lo} and CommodityId le {hi})"


def fetch_code(code: str) -> pd.DataFrame:
    flt = f"MonthId ge {SINCE} and {_range(code)} and (FlowTypeId eq 1 or FlowTypeId eq 3)"
    url = f"{API}/OTS"
    params = {"$apply": f"filter({flt})/groupby((MonthId,CountryId),aggregate(Value with sum as V,NetMass with sum as M))"}
    rows = []
    while url:
        d = _get(url, params)
        rows += d.get("value", [])
        url, params = d.get("@odata.nextLink"), None
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    ref = countries()
    df = pd.DataFrame(rows)
    df["partner"] = df["CountryId"].map(lambda i: ref.get(i, (f"X{i}", str(i)))[0])
    df["label"] = df["CountryId"].map(lambda i: ref.get(i, ("", str(i)))[1])
    df["month"] = df["MonthId"].astype(str).str[:4] + "-" + df["MonthId"].astype(str).str[4:]
    df = df.rename(columns={"V": "value_gbp", "M": "qty_kg"})
    return df[COLUMNS]


def fetch_material(codes: list[str]) -> pd.DataFrame:
    """Valeur (GBP) et poids (kg) importés par mois et par pays, plus une ligne « total » (partenaire « - »)."""
    frames = [fetch_code(c) for c in codes]
    df = pd.concat(frames, ignore_index=True)
    if df.empty:
        return df
    df = df.groupby(["partner", "label", "month"], as_index=False)[["value_gbp", "qty_kg"]].sum()
    total = df.groupby("month", as_index=False)[["value_gbp", "qty_kg"]].sum().assign(partner=TOTAL, label="Total")
    return pd.concat([df, total[COLUMNS]], ignore_index=True)
