"""Prix de gros quotidiens publiés par le Spices Board India (« Current Market Price of Key Spices »).

Page : https://indianspices.com/marketing/price/domestic/current-market-price.html
Le Spices Board reprend les cours relevés sur les marchés indiens (souvent dans la presse
du jour, marché de Cochin pour le clou de girofle, la noix de muscade et le macis).
L'historique disponible commence en octobre 2024 ; il est complété à chaque collecte.
"""

import datetime as dt
import io

import pandas as pd
import requests

URL = "https://indianspices.com/marketing/price/domestic/current-market-price.html"
HEADERS = {"User-Agent": "parfum-prix/0.1 (collecte de prix publics, faible fréquence)"}
COLUMNS = ["date", "spice", "market", "state", "grade", "source", "min_inr_kg", "max_inr_kg", "avg_inr_kg"]


def fetch(spice: str, since: str = "2000-01-01") -> pd.DataFrame:
    params = {"filterState": "", "filterSpice": spice, "dateFrom": since, "dateTo": dt.date.today().isoformat()}
    r = requests.get(URL, params=params, headers=HEADERS, timeout=180)
    r.raise_for_status()
    for t in pd.read_html(io.StringIO(r.text)):
        if t.shape[1] == 9 and len(t):
            t.columns = COLUMNS
            t = t[t["date"].astype(str).str.match(r"\d{2}-[A-Za-z]{3}-\d{4}")].copy()
            t["date"] = pd.to_datetime(t["date"], format="%d-%b-%Y").dt.strftime("%Y-%m-%d")
            for c in COLUMNS[6:]:
                t[c] = pd.to_numeric(t[c], errors="coerce")
            t["grade"] = t["grade"].fillna("-").astype(str)
            return t.dropna(subset=["avg_inr_kg"])
    return pd.DataFrame(columns=COLUMNS)
