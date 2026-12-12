"""Séries de contexte : prix du pétrole (Brent) et indice El Niño / La Niña (ONI).

- Brent : prix spot mensuel du Brent en $/baril publié par l'EIA américaine (domaine public),
  téléchargé via FRED (Federal Reserve Bank of St. Louis), série MCOILBRENTEU, sans clé ; à défaut, copie
  des mêmes données EIA sur GitHub (datasets/oil-prices, licence PDDL).
- ONI (Oceanic Niño Index) : anomalie de température de surface de l'océan Pacifique équatorial
  (zone Niño 3.4), moyenne glissante sur 3 mois, publiée par le Climate Prediction Center de la NOAA
  (domaine public).
"""

import io
import time

import pandas as pd
import requests

BRENT_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MCOILBRENTEU"
BRENT_PAGE = "https://fred.stlouisfed.org/series/MCOILBRENTEU"
# Copie des mêmes moyennes mensuelles EIA (licence PDDL), utilisée quand FRED ne répond pas à temps
# (délai dépassé depuis GitHub Actions les 11 et 12 décembre 2026). Dates au 15 du mois, colonnes Date,Price.
BRENT_MIRROR_URL = "https://raw.githubusercontent.com/datasets/oil-prices/main/data/brent-monthly.csv"
ONI_URL = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
ONI_PAGE = "https://origin.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php"
HEADERS = {"User-Agent": "parfum-prix (collecte de donnees publiques)"}

# Saison de 3 mois → mois central (DJF = décembre-janvier-février → janvier)
SEASON_MONTH = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
                "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}


def parse_brent(text: str) -> pd.Series:
    df = pd.read_csv(io.StringIO(text))
    df.columns = ["date", "value"]
    df["value"] = pd.to_numeric(df["value"], errors="coerce")  # FRED note « . » les valeurs manquantes
    df = df.dropna()
    return pd.Series(df["value"].values, index=df["date"].str[:7], name="brent_usd_bbl")


def _get(url: str, tries: int = 3) -> str:
    """Télécharge avec plusieurs essais : FRED répond parfois trop lentement (délai dépassé le 2026-12-11)."""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=(15, 120))
            r.raise_for_status()
            return r.text
        except requests.RequestException as exc:
            last = exc
            if i < tries - 1:
                time.sleep(20 * (i + 1))
    raise last


def fetch_brent() -> pd.Series:
    try:
        return parse_brent(_get(BRENT_URL, tries=1))
    except requests.RequestException as exc:
        print(f"  brent : FRED indisponible ({exc}), copie EIA de datasets/oil-prices")
        return parse_brent(_get(BRENT_MIRROR_URL))


def parse_oni(text: str) -> pd.Series:
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] in SEASON_MONTH:
            rows.append((f"{int(parts[1]):04d}-{SEASON_MONTH[parts[0]]:02d}", float(parts[3])))
    if not rows:
        raise ValueError("format ONI inattendu : aucune ligne lue")
    s = pd.Series(dict(rows), name="oni").sort_index()
    return s


def fetch_oni() -> pd.Series:
    return parse_oni(_get(ONI_URL))


def strength(peak: float) -> str:
    a = abs(peak)
    return "très fort" if a >= 2.0 else "fort" if a >= 1.5 else "modéré" if a >= 1.0 else "faible"


def enso_episodes(oni: pd.Series) -> list[dict]:
    """Épisodes selon la définition de la NOAA : au moins 5 saisons consécutives qui se chevauchent
    avec un ONI (arrondi au dixième) ≥ +0,5 °C (El Niño) ou ≤ −0,5 °C (La Niña)."""
    episodes = []
    vals = oni.round(1)
    for kind, test in (("el-nino", lambda v: v >= 0.5), ("la-nina", lambda v: v <= -0.5)):
        run: list[str] = []
        for period, v in list(vals.items()) + [("fin", 0.0)]:
            if period != "fin" and test(v):
                run.append(period)
                continue
            if len(run) >= 5:
                part = oni.loc[run[0]:run[-1]]
                peak = float(part.max() if kind == "el-nino" else part.min())
                episodes.append({"type": kind, "debut": run[0], "fin": run[-1], "pic": round(peak, 2),
                                 "pic_mois": str(part.idxmax() if kind == "el-nino" else part.idxmin()),
                                 "intensite": strength(peak), "en_cours": run[-1] == vals.index[-1]})
            run = []
    return sorted(episodes, key=lambda e: e["debut"])
