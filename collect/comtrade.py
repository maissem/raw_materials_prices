"""Exportations déclarées par les pays producteurs (UN Comtrade).

Le prix tiré de Comtrade est un prix moyen à l'export (valeur FOB ÷ poids net), en dollars,
au niveau des codes SH à 6 chiffres. Les données brutes ne sont pas republiées : le site
n'affiche que des moyennes calculées, avec mention de la source.

Clés : secrets GitHub FIRST_COMTRADE_API_KEY (puis SECONDARY_COMTRADE_API_KEY en secours).
Sans clé, l'API publique d'aperçu est utilisée (une période par appel) : réservé aux essais.
"""

import datetime as dt
import os
import time

import pandas as pd
import requests

API = "https://comtradeapi.un.org/data/v1/get/C/{freq}/HS"
PREVIEW = "https://comtradeapi.un.org/public/v1/preview/C/{freq}/HS"
COLUMNS = ["period", "value_usd", "qty_kg"]


def _keys() -> list[str]:
    return [k for k in (os.environ.get("FIRST_COMTRADE_API_KEY"), os.environ.get("SECONDARY_COMTRADE_API_KEY")) if k]


def _call(freq: str, params: dict) -> list[dict]:
    keys = _keys()
    attempts = [(API, {"Ocp-Apim-Subscription-Key": k}) for k in keys] or [(PREVIEW, {})]
    last = None
    for url, headers in attempts:
        for wait in (0, 5, 20):
            time.sleep(wait or 1.1)  # l'API limite le débit : environ un appel par seconde
            r = requests.get(url.format(freq=freq), params=params, headers=headers, timeout=120)
            if r.status_code == 200:
                return r.json().get("data") or []
            last = r
            if r.status_code in (401, 403):
                break  # clé refusée ou quota épuisé : on essaie la clé suivante
    raise RuntimeError(f"Comtrade : {last.status_code if last is not None else '?'} {last.text[:200] if last is not None else ''}")


def _periods(freq: str, first_year: int) -> list[list[str]]:
    """Paquets de 12 périodes au plus (limite de l'API)."""
    this_year = dt.date.today().year
    if freq == "A":
        years = [str(y) for y in range(first_year, this_year)]
        return [years[i:i + 12] for i in range(0, len(years), 12)]
    return [[f"{y}{m:02d}" for m in range(1, 13)] for y in range(first_year, this_year + 1)]


def fetch(reporter: int, codes: list[str], freq: str, first_year: int) -> pd.DataFrame:
    """Valeur (USD) et poids net (kg) exportés vers le monde entier, par période."""
    rows = []
    preview = not _keys()
    for chunk in _periods(freq, first_year):
        for periods in ([[p] for p in chunk] if preview else [chunk]):
            data = _call(freq, {
                "reporterCode": reporter, "period": ",".join(periods), "cmdCode": ",".join(codes),
                "flowCode": "X", "partnerCode": 0, "partner2Code": 0, "customsCode": "C00", "motCode": 0,
            })
            for d in data:
                kg = d.get("netWgt") or (d.get("qty") if d.get("qtyUnitCode") == 8 else None)
                rows.append({"period": str(d["period"]), "value_usd": d.get("primaryValue"), "qty_kg": kg})
    df = pd.DataFrame(rows, columns=COLUMNS)
    if df.empty:
        return df
    df = df.groupby("period", as_index=False)[["value_usd", "qty_kg"]].sum(min_count=1)
    df["period"] = df["period"].map(lambda p: f"{p[:4]}-{p[4:]}" if len(p) == 6 else p)
    return df


REFERENCE = "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"


def reporters() -> dict[int, dict]:
    """Code Comtrade → {iso2, name, group} pour chaque pays déclarant."""
    r = requests.get(REFERENCE, timeout=120)
    r.raise_for_status()
    return {x["reporterCode"]: {"iso2": x.get("reporterCodeIsoAlpha2") or str(x["reporterCode"]),
                                "name": x["reporterDesc"], "group": bool(x.get("isGroup"))}
            for x in r.json()["results"]}


def fetch_mirror(partner: int, codes: list[str], first_year: int) -> pd.DataFrame:
    """Importations mensuelles déclarées par tous les pays acheteurs depuis un pays d'origine.

    Sert pour les pays qui ne publient que des chiffres annuels (Madagascar, Comores…) :
    leurs clients, eux, publient chaque mois.
    """
    ref = reporters()
    rows = []
    preview = not _keys()
    for chunk in _periods("M", first_year):
        for periods in ([[p] for p in chunk] if preview else [chunk]):
            data = _call("M", {
                "period": ",".join(periods), "cmdCode": ",".join(codes), "flowCode": "M",
                "partnerCode": partner, "partner2Code": 0, "customsCode": "C00", "motCode": 0,
            })
            for d in data:
                rep = ref.get(d["reporterCode"], {"iso2": str(d["reporterCode"]), "name": str(d["reporterCode"]), "group": False})
                if rep["group"]:
                    continue  # regroupements (UE…) : déjà comptés via leurs membres
                kg = d.get("netWgt") or (d.get("qty") if d.get("qtyUnitCode") == 8 else None)
                rows.append({"reporter": rep["iso2"], "reporter_name": rep["name"], "period": str(d["period"]),
                             "value_usd": d.get("primaryValue"), "qty_kg": kg})
    df = pd.DataFrame(rows, columns=["reporter", "reporter_name", "period", "value_usd", "qty_kg"])
    if df.empty:
        return df
    df = df.groupby(["reporter", "reporter_name", "period"], as_index=False)[["value_usd", "qty_kg"]].sum(min_count=1)
    df["period"] = df["period"].map(lambda p: f"{p[:4]}-{p[4:]}")
    return df
