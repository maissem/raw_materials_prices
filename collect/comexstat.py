"""Commerce extérieur du Brésil (exportations et importations), par produit et par pays partenaire.

Source : Comex Stat, ministère brésilien du Développement, de l'Industrie et du Commerce (MDIC),
API https://api-comexstat.mdic.gov.br (sans clé ; données publiques, réutilisation avec mention de la source).
Les codes sont ceux de la nomenclature du Mercosur (NCM, 8 chiffres) ; Comex Stat recode l'historique
dans la nomenclature en vigueur. Les valeurs sont en dollars FOB, les poids nets en kilos.
"""

import datetime as dt
import time

import pandas as pd
import requests

API = "https://api-comexstat.mdic.gov.br/general"
SINCE = 2010
TOTAL = "-"
COLUMNS = ["partner", "label", "month", "value_usd", "qty_kg"]

# Nom anglais renvoyé par Comex Stat → (code ISO, nom français), pour les principaux partenaires.
COUNTRIES = {
    "United States": ("US", "États-Unis"), "Netherlands": ("NL", "Pays-Bas"), "Germany": ("DE", "Allemagne"),
    "France": ("FR", "France"), "United Kingdom": ("GB", "Royaume-Uni"), "Spain": ("ES", "Espagne"),
    "Italy": ("IT", "Italie"), "Belgium": ("BE", "Belgique"), "Ireland": ("IE", "Irlande"), "Switzerland": ("CH", "Suisse"),
    "China": ("CN", "Chine"), "Japan": ("JP", "Japon"), "India": ("IN", "Inde"), "Indonesia": ("ID", "Indonésie"),
    "Mexico": ("MX", "Mexique"), "Canada": ("CA", "Canada"), "Argentina": ("AR", "Argentine"), "Chile": ("CL", "Chili"),
    "Singapore": ("SG", "Singapour"), "South Korea": ("KR", "Corée du Sud"), "Taiwan": ("TW", "Taïwan"),
    "Hong Kong": ("HK", "Hong Kong"), "Thailand": ("TH", "Thaïlande"), "Vietnam": ("VN", "Viêt Nam"),
    "Malaysia": ("MY", "Malaisie"), "Philippines": ("PH", "Philippines"), "Australia": ("AU", "Australie"),
    "South Africa": ("ZA", "Afrique du Sud"), "Turkey": ("TR", "Turquie"), "Russia": ("RU", "Russie"),
    "United Arab Emirates": ("AE", "Émirats arabes unis"), "Israel": ("IL", "Israël"), "Egypt": ("EG", "Égypte"),
    "Portugal": ("PT", "Portugal"), "Denmark": ("DK", "Danemark"), "Austria": ("AT", "Autriche"),
    "Poland": ("PL", "Pologne"), "Sweden": ("SE", "Suède"), "Finland": ("FI", "Finlande"),
    "Colombia": ("CO", "Colombie"), "Peru": ("PE", "Pérou"), "Uruguay": ("UY", "Uruguay"), "Paraguay": ("PY", "Paraguay"),
    "Madagascar": ("MG", "Madagascar"), "Comoros": ("KM", "Comores"), "Sri Lanka": ("LK", "Sri Lanka"),
}


def _post(body: dict, retries: int = 3) -> list[dict]:
    for attempt in range(retries):
        time.sleep(1)  # l'API est publique et partagée : un appel à la fois
        r = requests.post(API, params={"language": "en"}, json=body, timeout=300)
        if r.status_code == 200:
            return (r.json().get("data") or {}).get("list") or []
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()
    return []


def _partner(name: str) -> tuple[str, str]:
    if name in COUNTRIES:
        return COUNTRIES[name]
    return name.upper().replace(" ", "")[:20], name


def fetch(flow: str, codes: list[str]) -> pd.DataFrame:
    """flow = « export » ou « import » ; codes NCM à 8 chiffres ou SH à 6 chiffres.

    Rend valeur (USD) et poids (kg) par mois et par pays, plus une ligne « total » (partenaire « - »).
    """
    filters = []
    for level, n in (("ncm", 8), ("subHeading", 6), ("heading", 4)):
        vals = [c for c in codes if len(c) == n]
        if vals:
            filters.append({"filter": level, "values": vals})
    if len(filters) != 1:
        raise ValueError("Comex Stat : un seul niveau de code par série")
    this_year = dt.date.today().year
    rows = []
    for start in range(SINCE, this_year + 1, 5):  # paquets de 5 ans
        end = min(start + 4, this_year)
        rows += _post({"flow": flow, "monthDetail": True, "period": {"from": f"{start}-01", "to": f"{end}-12"},
                       "filters": filters, "details": ["country"], "metrics": ["metricFOB", "metricKG"]})
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(rows)
    df["month"] = df["year"].astype(str) + "-" + df["monthNumber"].astype(str).str.zfill(2)
    df["value_usd"] = pd.to_numeric(df["metricFOB"], errors="coerce")
    df["qty_kg"] = pd.to_numeric(df["metricKG"], errors="coerce")
    names = df["country"].map(_partner)
    df["partner"], df["label"] = names.str[0], names.str[1]
    df = df.groupby(["partner", "label", "month"], as_index=False)[["value_usd", "qty_kg"]].sum()
    total = df.groupby("month", as_index=False)[["value_usd", "qty_kg"]].sum().assign(partner=TOTAL, label="Total")
    return pd.concat([df[COLUMNS], total[COLUMNS]], ignore_index=True)
