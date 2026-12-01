"""Importations des États-Unis par huile essentielle (codes HTS à 10 chiffres).

Source : US Census Bureau, International Trade API (données du domaine public, licence CC0).
Les douanes américaines détaillent les huiles essentielles bien plus finement que l'UE
(patchouli, rose, santal, vétiver, ylang-ylang…). Une clé gratuite est nécessaire :
variable d'environnement CENSUS_API_KEY (secret GitHub du même nom).
"""

import os
import time

import pandas as pd
import requests

API = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
SINCE = "2013-01"
TOTAL = "-"  # code pays du total toutes origines

# Noms de pays en français pour les principaux fournisseurs ; sinon le nom anglais est repris.
COUNTRY_FR = {
    "INDONESIA": "Indonésie", "INDIA": "Inde", "CHINA": "Chine", "FRANCE": "France",
    "BULGARIA": "Bulgarie", "TURKEY": "Turquie", "TURKIYE": "Turquie", "MOROCCO": "Maroc",
    "EGYPT": "Égypte", "HAITI": "Haïti", "MADAGASCAR": "Madagascar", "COMOROS": "Comores",
    "AUSTRALIA": "Australie", "SRI LANKA": "Sri Lanka", "BRAZIL": "Brésil", "MEXICO": "Mexique",
    "UNITED KINGDOM": "Royaume-Uni", "GERMANY": "Allemagne", "SPAIN": "Espagne", "ITALY": "Italie",
    "NETHERLANDS": "Pays-Bas", "SWITZERLAND": "Suisse", "CANADA": "Canada", "SINGAPORE": "Singapour",
    "TUNISIA": "Tunisie", "IRAN": "Iran", "VIETNAM": "Viêt Nam", "SOUTH AFRICA": "Afrique du Sud",
    "MAYOTTE": "Mayotte", "REUNION": "La Réunion", "JAVA": "Java", "PARAGUAY": "Paraguay",
    "ARGENTINA": "Argentine", "JAPAN": "Japon", "KOREA, SOUTH": "Corée du Sud", "TAIWAN": "Taïwan",
    "BELGIUM": "Belgique", "IRELAND": "Irlande", "PORTUGAL": "Portugal", "GREECE": "Grèce",
    "DOMINICAN REPUBLIC": "République dominicaine", "NEW ZEALAND": "Nouvelle-Zélande", "GUATEMALA": "Guatemala",
    "EL SALVADOR": "Salvador", "PERU": "Pérou", "COLOMBIA": "Colombie", "ECUADOR": "Équateur",
    "HONG KONG": "Hong Kong", "MALAYSIA": "Malaisie", "THAILAND": "Thaïlande", "PHILIPPINES": "Philippines",
    "PAKISTAN": "Pakistan", "NEPAL": "Népal", "BANGLADESH": "Bangladesh", "KENYA": "Kenya", "TANZANIA": "Tanzanie",
    "UGANDA": "Ouganda", "ISRAEL": "Israël", "RUSSIA": "Russie", "UKRAINE": "Ukraine", "POLAND": "Pologne",
    "HUNGARY": "Hongrie", "AUSTRIA": "Autriche", "DENMARK": "Danemark", "SWEDEN": "Suède", "NORWAY": "Norvège",
    "CHILE": "Chili", "URUGUAY": "Uruguay", "HONDURAS": "Honduras", "COSTA RICA": "Costa Rica", "JAMAICA": "Jamaïque",
    "NEW CALEDONIA": "Nouvelle-Calédonie", "FIJI": "Fidji", "PAPUA NEW GUINEA": "Papouasie-Nouvelle-Guinée",
    "UNITED ARAB EMIRATES": "Émirats arabes unis", "SAUDI ARABIA": "Arabie saoudite", "ALBANIA": "Albanie",
    "UZBEKISTAN": "Ouzbékistan", "AZERBAIJAN": "Azerbaïdjan", "GHANA": "Ghana", "NIGERIA": "Nigeria",
    "ETHIOPIA": "Éthiopie", "SOMALIA": "Somalie", "OMAN": "Oman", "CAMBODIA": "Cambodge", "LAOS": "Laos",
}


def _key() -> str | None:
    return os.environ.get("CENSUS_API_KEY") or None


def _get(params: dict, retries: int = 3) -> list[list[str]]:
    params = {**params, "key": _key()}
    for attempt in range(retries):
        r = requests.get(API, params=params, timeout=180, allow_redirects=False)
        if r.status_code == 204:  # aucune donnée
            return []
        if r.status_code == 200:
            return r.json()
        if r.status_code in (301, 302):
            raise RuntimeError("clé CENSUS_API_KEY absente ou refusée")
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()
    return []


def discover(prefix: str = "3301", month: str = "2026-01") -> pd.DataFrame:
    """Liste des codes à 10 chiffres présents sous un préfixe, avec leur libellé."""
    rows = _get({
        "get": "I_COMMODITY,I_COMMODITY_LDESC,GEN_VAL_MO,UNIT_QY1",
        "COMM_LVL": "HS10", "I_COMMODITY": prefix + "*", "time": month,
    })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows[1:], columns=rows[0])


def fetch_code(code: str) -> pd.DataFrame:
    """Valeur (USD) et quantité (kg) importées par pays d'origine et par mois."""
    rows = _get({
        "get": "I_COMMODITY,CTY_CODE,CTY_NAME,GEN_VAL_MO,GEN_QY1_MO,UNIT_QY1",
        "COMM_LVL": "HS10", "I_COMMODITY": code, "time": f"from {SINCE}",
    })
    if not rows:
        return pd.DataFrame(columns=["partner", "label", "month", "value_usd", "qty_kg"])
    df = pd.DataFrame(rows[1:], columns=rows[0])
    unit = df["UNIT_QY1"].fillna("").str.upper()
    to_kg = unit.map({"KG": 1.0, "GM": 0.001, "T": 1000.0, "": 1.0})  # la rose est déclarée en grammes
    df = df[to_kg.notna()].copy()
    df["value_usd"] = pd.to_numeric(df["GEN_VAL_MO"], errors="coerce").fillna(0)
    df["qty_kg"] = pd.to_numeric(df["GEN_QY1_MO"], errors="coerce").fillna(0) * to_kg[to_kg.notna()]
    df["label"] = df["CTY_NAME"].map(lambda n: COUNTRY_FR.get(str(n).upper(), str(n).title()))
    df = df.rename(columns={"CTY_CODE": "partner", "time": "month"})
    return df[["partner", "label", "month", "value_usd", "qty_kg"]]


def is_country(code: str) -> bool:
    """Les codes pays sont à 4 chiffres et ne commencent pas par 0 (0xxx = regroupements)."""
    return len(code) == 4 and code.isdigit() and not code.startswith("0")


def fetch_material(codes: list[str]) -> pd.DataFrame:
    df = pd.concat([fetch_code(c) for c in codes], ignore_index=True)
    labels = df.drop_duplicates("partner").set_index("partner")["label"]
    out = df.groupby(["partner", "month"], as_index=False)[["value_usd", "qty_kg"]].sum()
    out["label"] = out["partner"].map(labels)
    return out
