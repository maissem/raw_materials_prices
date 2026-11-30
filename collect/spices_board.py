"""Enchères quotidiennes de petite cardamome publiées par le Spices Board India.

Page du jour : https://indianspices.com/marketing/price/domestic/daily-price
Archive paginée (10 enchères par page) : .../daily-price-small.html?page=N
Le Spices Board présente ces prix comme indicatifs. Aucune condition d'utilisation n'est publiée :
à confirmer avec eux avant une mise en ligne publique.
"""

import io
import time

import pandas as pd
import requests

ARCHIVE = "https://indianspices.com/marketing/price/domestic/daily-price-small.html"
HEADERS = {"User-Agent": "parfum-prix/0.1 (collecte de prix publics, faible fréquence)"}
COLUMNS = ["date", "auctioneer", "lots", "qty_arrived_kg", "qty_sold_kg", "max_inr_kg", "min_inr_kg", "avg_inr_kg"]


def _parse(html: str) -> pd.DataFrame:
    for t in pd.read_html(io.StringIO(html)):
        if t.shape[1] == 9 and "Date of Auction" in t.iloc[:, 1].astype(str).values:
            t = t[t.iloc[:, 0].astype(str).str.isdigit()].iloc[:, 1:]
            t.columns = COLUMNS
            t["date"] = pd.to_datetime(t["date"], format="%d-%b-%Y").dt.strftime("%Y-%m-%d")
            for c in COLUMNS[2:]:
                t[c] = pd.to_numeric(t[c], errors="coerce")
            return t
    return pd.DataFrame(columns=COLUMNS)


def fetch_pages(first: int = 1, last: int = 3, pause: float = 1.0) -> pd.DataFrame:
    """Récupère les pages d'archive [first, last]. La page 1 contient les enchères les plus récentes."""
    frames = []
    for page in range(first, last + 1):
        for attempt in range(3):
            try:
                r = requests.get(ARCHIVE, params={"page": page}, headers=HEADERS, timeout=120)
                r.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(10 * (attempt + 1))
        frames.append(_parse(r.text))
        time.sleep(pause)
    return pd.concat(frames, ignore_index=True)


def daily_average(auctions: pd.DataFrame) -> pd.DataFrame:
    """Prix moyen du jour, pondéré par les quantités vendues à chaque enchère."""
    a = auctions.dropna(subset=["avg_inr_kg", "qty_sold_kg"]).copy()
    a["turnover"] = a["avg_inr_kg"] * a["qty_sold_kg"]
    g = a.groupby("date").agg(
        turnover=("turnover", "sum"),
        qty_sold_kg=("qty_sold_kg", "sum"),
        max_inr_kg=("max_inr_kg", "max"),
        min_inr_kg=("min_inr_kg", "min"),
    )
    g["avg_inr_kg"] = g["turnover"] / g["qty_sold_kg"]
    return g.drop(columns="turnover").reset_index()
