"""Collecte toutes les sources puis écrit les fichiers JSON lus par le site.

Usage :
    python collect/run.py                      # mise à jour normale
    python collect/run.py --cardamom-pages 600 # rattrapage de l'historique des enchères de cardamome
"""

import argparse
import datetime as dt
import json
import math
from pathlib import Path

import pandas as pd

import build_events
import census
import check_events
import comexstat
import context
import comtrade
import ecb
import estimates
import eurostat
import hmrc
import quality
import spices_board
import spices_market
import store
import verify
from migrate_csv import SOURCES, series_rows
from events import EVENTS
import families
from materials import BRAZIL, BRAZIL_CATEGORY, BRAZIL_NOTE, PORT_CATEGORY, PORTS, COMPARISONS, COMTRADE, COMTRADE_CATEGORY, COMTRADE_NOTE, INDIA_MARKETS, ORIGIN_CATEGORY, ORIGINS, MATERIALS, US_CATEGORY, US_MATERIALS, US_NOTE

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data"
OUT = ROOT / "site" / "data"
MIN_QTY_KG = 50  # en dessous, le prix moyen d'un mois n'a pas de sens (quelques colis)
TOP_ORIGINS = 6
SOURCE_EUROSTAT = {
    "name": "Eurostat Comext, DS-045409",
    "url": "https://ec.europa.eu/eurostat/comext/newxtweb/",
    "kind": "Prix moyen à l'import",
}


def _clean(values):
    return [None if (v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v)))) else round(v, 2)
            for v in values]


def _write(name: str, payload: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _outliers(price: pd.Series, qty: pd.Series) -> pd.Series:
    """Mois aberrants : prix plus de 3 fois au-dessus ou en dessous de la médiane des mois voisins,
    ET volume inférieur au cinquième du volume habituel (un petit envoi atypique fausse la moyenne)."""
    ref_p = price.rolling(13, center=True, min_periods=5).median()
    ref_q = qty.where(qty > 0).rolling(13, center=True, min_periods=5).median()
    ratio = price / ref_p
    return ((ratio > 3) | (ratio < 1 / 3)) & (qty < ref_q / 5)


def _unit_prices(df: pd.DataFrame, months: list[str], usd_per_eur: pd.Series) -> dict:
    s = df.set_index("month").reindex(months)
    eur = (s["value_eur"] / s["qty_kg"]).where(s["qty_kg"] >= MIN_QTY_KG)
    bad = _outliers(eur, s["qty_kg"])
    eur = eur.where(~bad)
    usd = eur * usd_per_eur.reindex(months)
    return {
        "eur_kg": _clean(eur.tolist()),
        "usd_kg": _clean(usd.tolist()),
        "qty_kg": _clean(s["qty_kg"].tolist()),
        "excluded": [m for m, b in zip(months, bad.tolist()) if b],
    }


FAILURES: list[str] = []  # sources en échec pendant cette collecte (signalées par une alerte)
RAW_FRAMES: dict[str, pd.DataFrame] = {}  # données brutes de la collecte en cours, réutilisées pour les prix par origine


def build_material(m: dict, usd_per_eur: pd.Series) -> dict:
    df = eurostat.fetch_material(m["codes"])
    store.save_customs(m["id"], "eurostat", df, "value_eur")
    RAW_FRAMES[m["id"]] = df

    total = df[df["partner"] == eurostat.EXTRA_EU]
    total = total[total["qty_kg"] > 0]
    if total.empty:
        return {}
    months = sorted(total["month"].unique())
    # Eurostat publie parfois des mois futurs vides : on coupe au dernier mois renseigné
    months = [mo for mo in months if mo <= total["month"].max()]

    # Principaux pays d'origine hors UE sur les 24 derniers mois
    recent = df[(df["month"] >= months[-24 if len(months) >= 24 else 0])
                & (df["partner"].str.len() == 2)
                & (~df["partner"].isin(eurostat.EU27))]  # seulement les pays hors UE
    by_value = recent.groupby("partner")["value_eur"].sum().sort_values(ascending=False)
    total_recent = by_value.sum()
    origins = []
    for code, value in by_value.head(TOP_ORIGINS).items():
        origins.append({
            "code": code,
            "label": eurostat.PARTNER_LABELS.get(code, code),
            "share": round(value / total_recent, 4) if total_recent else None,
            **_unit_prices(df[df["partner"] == code], months, usd_per_eur),
        })

    series = _unit_prices(total, months, usd_per_eur)
    return {
        "id": m["id"],
        "name": m["name"],
        "category": m["category"],
        "codes": m["codes"],
        "note": m.get("note"),
        "level": 3,
        "source": SOURCE_EUROSTAT,
        "frequency": "mensuelle",
        "months": months,
        "total": series,
        "origins": origins,
    }


SOURCE_HMRC = {
    "name": "HM Revenue & Customs, Overseas Trade Statistics",
    "url": "https://www.uktradeinfo.com/trade-data/",
    "kind": "Prix moyen à l'import",
}
SOURCE_COMEXSTAT = {
    "name": "Comex Stat (MDIC, Brésil)",
    "url": "https://comexstat.mdic.gov.br/",
    "kind": "Prix moyen à l'export",
}


def _by_partner(df: pd.DataFrame, months: list[str], usd_per_eur: pd.Series, value_col: str, labels, exclude=(),
                iso_only: bool = False) -> list[dict]:
    """Principaux partenaires sur les 24 derniers mois, avec leur prix mensuel."""
    prices = _unit_prices if value_col == "value_eur" else _us_prices
    keep = (df["partner"].str.len() == 2) if iso_only else (df["partner"] != "-")
    recent = df[(df["month"] >= months[-24 if len(months) >= 24 else 0]) & keep & (~df["partner"].isin(exclude))]
    by_value = recent.groupby("partner")[value_col].sum().sort_values(ascending=False)
    tot = by_value.sum()
    return [{"code": code, "label": labels(code), "share": round(v / tot, 4) if tot else None,
             **prices(df[df["partner"] == code], months, usd_per_eur)}
            for code, v in by_value.head(TOP_ORIGINS).items()]


def build_port(m: dict, port: dict, usd_per_eur: pd.Series, gbp_per_eur: pd.Series) -> dict:
    """Une matière vue par les douanes d'un pays-port (Pays-Bas, Espagne : Eurostat ; Royaume-Uni : HMRC)."""
    sid = f"{port['id']}-{m['id']}"
    if port["source"] == "eurostat":
        df = eurostat.fetch_material(m["codes"], reporter=port["reporter"])
        store.save_customs(sid, "eurostat", df, "value_eur")
        total_code, source, exclude = eurostat.EXTRA_EU, SOURCE_EUROSTAT, eurostat.EU27
        labels = lambda c: eurostat.PARTNER_LABELS.get(c, c)
    else:
        df = hmrc.fetch_material(m["codes"])
        if df.empty:
            return {}
        store.save_customs(sid, "hmrc", df, "value_gbp")
        # livres → euros au taux moyen du mois (BCE)
        df = df.assign(value_eur=df["value_gbp"] / df["month"].map(gbp_per_eur))
        total_code, source, exclude = hmrc.TOTAL, SOURCE_HMRC, ()
        names = df.drop_duplicates("partner").set_index("partner")["label"]
        labels = lambda c: eurostat.PARTNER_LABELS.get(c, names.get(c, c))
    RAW_FRAMES[sid] = df
    total = df[(df["partner"] == total_code) & (df["qty_kg"] > 0)]
    months = [mo for mo in sorted(total["month"].unique()) if mo in usd_per_eur.index and mo in gbp_per_eur.index]
    if not months:
        return {}
    return {
        "id": sid, "name": f"{m['name']} : importations {port['of']}",
        "category": PORT_CATEGORY, "codes": m["codes"], "note": port["note"], "level": 3, "source": source,
        "source_label": f"Importations : {port['name']}" + (" (HMRC)" if port["source"] == "hmrc" else " (Eurostat)"),
        "frequency": "mensuelle", "months": months, "total": _unit_prices(total, months, usd_per_eur),
        "origins": _by_partner(df, months, usd_per_eur, "value_eur", labels, exclude, iso_only=port["source"] == "eurostat"),
    }


def build_brazil(m: dict, usd_per_eur: pd.Series) -> dict:
    """Exportations (ou importations) du Brésil d'après Comex Stat, en dollars FOB."""
    df = comexstat.fetch(m["flow"], m["codes"])
    if df.empty:
        return {}
    store.save_customs(m["id"], "comexstat", df, "value_usd")
    RAW_FRAMES[m["id"]] = df
    note = (m["note"] + " " + BRAZIL_NOTE) if m.get("note") else BRAZIL_NOTE
    base = {"id": m["id"], "name": m["name"], "category": BRAZIL_CATEGORY, "codes": m["codes"], "note": note,
            "level": 5, "source": SOURCE_COMEXSTAT, "source_label": "Exportations du Brésil (Comex Stat, douanes brésiliennes)"}
    if m["freq"] == "A":
        y = df.assign(year=df["month"].str[:4])
        y = y[y["partner"] == comexstat.TOTAL].groupby("year", as_index=False)[["value_usd", "qty_kg"]].sum()
        y = y[(y["qty_kg"] >= MIN_QTY_KG) & (y["year"] < str(dt.date.today().year))]
        rate = usd_per_eur.groupby(usd_per_eur.index.str[:4]).mean().reindex(y["year"]).values
        usd = (y["value_usd"] / y["qty_kg"]).values
        return {**base, "frequency": "annuelle", "months": y["year"].tolist(),
                "total": {"eur_kg": _clean(list(usd / rate)), "usd_kg": _clean(list(usd)), "qty_kg": _clean(y["qty_kg"].tolist())},
                "origins": []}
    total = df[(df["partner"] == comexstat.TOTAL) & (df["qty_kg"] > 0)]
    months = [mo for mo in sorted(total["month"].unique()) if mo in usd_per_eur.index]
    if not months:
        return {}
    names = df.drop_duplicates("partner").set_index("partner")["label"]
    return {**base, "frequency": "mensuelle", "months": months, "total": _us_prices(total, months, usd_per_eur),
            "origins": _by_partner(df, months, usd_per_eur, "value_usd", lambda c: names.get(c, c)), "buyers": True}


def build_cardamom_auctions(pages: int, inr_per_eur: pd.Series, usd_per_eur: pd.Series) -> dict:
    auctions = store.save_and_load_auctions(spices_board.fetch_pages(1, pages))

    daily = spices_board.daily_average(auctions)
    days = daily["date"].tolist()
    # taux BCE du jour, ou du dernier jour ouvré précédent
    idx = pd.Index(sorted(set(days) | set(inr_per_eur.index)))
    inr = inr_per_eur.reindex(idx).ffill().reindex(days)
    usd = usd_per_eur.reindex(idx).ffill().reindex(days)
    eur_kg = daily["avg_inr_kg"].values / inr.values
    return {
        "id": "cardamome-encheres",
        "name": "Cardamome verte : enchères en Inde",
        "category": "Épices et gousses",
        "note": "Moyenne du jour pondérée par les quantités vendues, toutes enchères du Spices Board confondues.",
        "level": 2,
        "source": {
            "name": "Spices Board India",
            "url": "https://indianspices.com/marketing/price/domestic/daily-price",
            "kind": "Enchère officielle",
        },
        "frequency": "quotidienne",
        "days": days,
        "inr_kg": _clean(daily["avg_inr_kg"].tolist()),
        "eur_kg": _clean(list(eur_kg)),
        "usd_kg": _clean(list(eur_kg * usd.values)),
        "qty_kg": _clean(daily["qty_sold_kg"].tolist()),
    }


def build_india_market(m: dict, inr_per_eur: pd.Series, usd_per_eur: pd.Series) -> dict | None:
    rows = store.save_and_load_market(m["id"], spices_market.fetch(m["spice"]))
    if m["grades"]:
        rows = rows[rows["grade"].isin(m["grades"])]
    daily = rows.groupby("date")["avg_inr_kg"].median()
    # erreurs de saisie (un zéro en trop ou en moins) : écart de plus de 35 % avec la médiane des jours voisins
    ref = daily.rolling(9, center=True, min_periods=3).median()
    daily = daily[(daily / ref - 1).abs() <= 0.35]
    if daily.empty:
        return None
    days = daily.index.tolist()
    idx = pd.Index(sorted(set(days) | set(inr_per_eur.index)))
    inr = inr_per_eur.reindex(idx).ffill().reindex(days)
    usd = usd_per_eur.reindex(idx).ffill().reindex(days)
    eur_kg = daily.values / inr.values
    return {
        "id": m["id"], "name": m["name"], "category": "Épices et gousses",
        "note": "Prix de gros relevé chaque jour de marché à Cochin (Kerala) et publié par le Spices Board, "
                "le plus souvent d'après la presse locale. C'est un prix du marché intérieur indien, "
                "qui peut s'écarter nettement des prix à l'import en Europe ou aux États-Unis "
                "(qualités, frais d'export, droits de douane indiens sur les épices importées).",
        "level": 4,
        "source": {"name": "Spices Board India", "url": spices_market.URL, "kind": "Prix rapporté"},
        "frequency": "quotidienne",
        "days": days,
        "inr_kg": _clean(daily.tolist()),
        "eur_kg": _clean(list(eur_kg)),
        "usd_kg": _clean(list(eur_kg * usd.values)),
    }


SOURCE_COMTRADE = {
    "name": "UN Comtrade (calculs du site)",
    "url": "https://comtradeplus.un.org/",
    "kind": "Prix moyen à l'export",
}
COMTRADE_FIRST_YEAR = 2010


def build_comtrade(m: dict, usd_per_eur_m: pd.Series) -> dict | None:
    """Prix moyen à l'export d'un pays producteur ; seules les deux dernières années sont retéléchargées."""
    old = store.load_comtrade(m["id"])
    this_year = dt.date.today().year
    plen = 4 if m["freq"] == "A" else 7  # AAAA ou AAAA-MM
    if not old.empty:  # série passée d'annuelle à mensuelle (ou l'inverse) : on retélécharge tout l'historique
        old = old[old["period"].astype(str).str.len() == plen]
    first = COMTRADE_FIRST_YEAR if old.empty else max(COMTRADE_FIRST_YEAR, this_year - (3 if m["freq"] == "A" else 1))
    df = store.save_comtrade(m["id"], comtrade.fetch(m["reporter"], m["codes"], m["freq"], first))
    df = df[df["period"].astype(str).str.len() == plen]
    df = df[(pd.to_numeric(df["qty_kg"], errors="coerce") >= MIN_QTY_KG)]
    if df.empty:
        return None
    periods = df["period"].astype(str).tolist()
    usd = (df["value_usd"].astype(float) / df["qty_kg"].astype(float)).values
    if m["freq"] == "A":  # taux moyen de l'année
        yearly = usd_per_eur_m.groupby(usd_per_eur_m.index.str[:4]).mean()
        rate = yearly.reindex(periods).values
    else:
        rate = usd_per_eur_m.reindex(periods).values
    note = (m["note"] + " " + COMTRADE_NOTE) if m.get("note") else COMTRADE_NOTE
    return {
        "id": m["id"], "name": m["name"], "category": COMTRADE_CATEGORY, "codes": m["codes"], "note": note,
        "level": 5, "source": SOURCE_COMTRADE, "frequency": "annuelle" if m["freq"] == "A" else "mensuelle",
        "months": periods,
        "total": {"eur_kg": _clean(list(usd / rate)), "usd_kg": _clean(list(usd)),
                  "qty_kg": _clean(df["qty_kg"].astype(float).tolist())},
        "origins": [],
    }


MIRROR_NOTE = ("Prix moyen des importations déclarées chaque mois par l'ensemble des pays acheteurs depuis ce pays d'origine "
               "(valeur ÷ poids, données UN Comtrade). Utile quand le pays d'origine ne publie que des chiffres annuels. "
               "Les valeurs à l'import incluent en général le transport et l'assurance (CAF).")


def build_mirror(o: dict, usd_per_eur_m: pd.Series) -> dict | None:
    sid = f"miroir-{o['id']}"
    old = store.load_mirror(sid)
    first = COMTRADE_FIRST_YEAR if old.empty else dt.date.today().year - 1
    df = store.save_mirror(sid, comtrade.fetch_mirror(o["partner"], o["codes"], first))
    if df.empty:
        return None
    df = df.assign(value_usd=pd.to_numeric(df["value_usd"], errors="coerce"), qty_kg=pd.to_numeric(df["qty_kg"], errors="coerce"))
    df = df[df["qty_kg"] > 0]
    total = df.groupby("period", as_index=False)[["value_usd", "qty_kg"]].sum().rename(columns={"period": "month"})
    total = total[total["qty_kg"] > 0].sort_values("month")
    # Derniers mois incomplets : tous les pays acheteurs n'ont pas encore déclaré. On les retire tant que
    # le volume total reste sous 30 % du volume médian des 12 mois précédents.
    while len(total) > 12 and total["qty_kg"].iloc[-1] < 0.3 * total["qty_kg"].iloc[-13:-1].median():
        total = total.iloc[:-1]
    months = [mo for mo in sorted(total["month"]) if mo in usd_per_eur_m.index]
    if not months:
        return None
    start = months[-24] if len(months) >= 24 else months[0]
    recent = df[df["period"] >= start]
    by_value = recent.groupby("reporter")["value_usd"].sum().sort_values(ascending=False)
    names = df.drop_duplicates("reporter").set_index("reporter")["reporter_name"]
    tot = by_value.sum()
    buyers = [{
        "code": code, "label": eurostat.PARTNER_LABELS.get(code, names.get(code, code)),
        "share": round(v / tot, 4) if tot else None,
        **_us_prices(df[df["reporter"] == code].rename(columns={"period": "month"}), months, usd_per_eur_m),
    } for code, v in by_value.head(TOP_ORIGINS).items()]
    return {
        "id": sid, "name": o["name"] + " : tous pays acheteurs", "category": ORIGIN_CATEGORY, "codes": o["codes"],
        "note": MIRROR_NOTE, "level": 3, "source": SOURCE_COMTRADE, "frequency": "mensuelle",
        "months": months, "total": _us_prices(total, months, usd_per_eur_m), "origins": buyers, "buyers": True,
    }


def build_origin_slice(o: dict, zone: str, usd_per_eur_m: pd.Series) -> dict | None:
    """La même origine vue dans les importations de l'UE (zone « eu ») ou des États-Unis (« us »)."""
    if not o.get(zone):
        return None
    material, partner = o[zone]
    df = RAW_FRAMES.get(material)
    if df is None:
        return None
    part = df[(df["partner"] == partner) & (df["qty_kg"] > 0)]
    if part.empty:
        return None
    months = [mo for mo in sorted(part["month"].unique()) if mo in usd_per_eur_m.index]
    if zone == "eu":
        prices, source, sid = _unit_prices(part, months, usd_per_eur_m), SOURCE_EUROSTAT, f"ue-{o['id']}"
        name, who = f"{o['name']} : importations de l'UE", "l'Union européenne"
    else:
        prices, source, sid = _us_prices(part, months, usd_per_eur_m), SOURCE_CENSUS, f"us-{o['id']}"
        name, who = f"{o['name']} : importations des États-Unis", "les États-Unis"
    return {
        "id": sid, "name": name, "category": ORIGIN_CATEGORY, "codes": [], "level": 3, "source": source,
        "note": f"Prix moyen des importations de {who} en provenance de ce seul pays (valeur ÷ poids).",
        "frequency": "mensuelle", "months": months, "total": prices, "origins": [],
    }


def _change(values: list, back: int):
    vals = [v for v in values if v is not None]
    if len(vals) <= back or not vals[-1 - back]:
        return None
    return round(vals[-1] / vals[-1 - back] - 1, 4)


SOURCE_CENSUS = {
    "name": "US Census Bureau, International Trade",
    "url": "https://www.census.gov/foreign-trade/data/index.html",
    "kind": "Prix moyen à l'import",
}


def _us_prices(df: pd.DataFrame, months: list[str], usd_per_eur: pd.Series) -> dict:
    s = df.set_index("month").reindex(months)
    usd = (s["value_usd"] / s["qty_kg"]).where(s["qty_kg"] >= MIN_QTY_KG)
    bad = _outliers(usd, s["qty_kg"])
    usd = usd.where(~bad)
    eur = usd / usd_per_eur.reindex(months)
    return {"eur_kg": _clean(eur.tolist()), "usd_kg": _clean(usd.tolist()), "qty_kg": _clean(s["qty_kg"].tolist()),
            "excluded": [m for m, b in zip(months, bad.tolist()) if b]}


def build_us_material(m: dict, usd_per_eur: pd.Series) -> dict:
    df = census.fetch_material(m["codes"])
    if df.empty:
        return {}
    store.save_customs(m["id"], "census", df, "value_usd")
    RAW_FRAMES[m["id"]] = df

    total = df[(df["partner"] == census.TOTAL) & (df["qty_kg"] > 0)]
    if total.empty:  # pas de ligne « total » : on additionne les pays
        total = (df[df["partner"].map(census.is_country)]
                 .groupby("month", as_index=False)[["value_usd", "qty_kg"]].sum())
        total = total[total["qty_kg"] > 0]
    if total.empty:
        return {}
    months = [mo for mo in sorted(total["month"].unique()) if mo in usd_per_eur.index]
    if not months:
        return {}
    start = months[-24] if len(months) >= 24 else months[0]
    recent = df[(df["month"] >= start) & df["partner"].map(census.is_country)]
    by_value = recent.groupby("partner")["value_usd"].sum().sort_values(ascending=False)
    labels = df.drop_duplicates("partner").set_index("partner")["label"]
    total_recent = by_value.sum()
    origins = [{
        "code": code, "label": labels.get(code, code),
        "share": round(v / total_recent, 4) if total_recent else None,
        **_us_prices(df[df["partner"] == code], months, usd_per_eur),
    } for code, v in by_value.head(TOP_ORIGINS).items()]
    return {
        "id": m["id"], "name": m["name"], "category": m.get("category", US_CATEGORY), "codes": m["codes"],
        "note": (m["note"] + " " + US_NOTE) if m.get("note") else US_NOTE, "level": 3, "source": SOURCE_CENSUS, "frequency": "mensuelle",
        "months": months, "total": _us_prices(total, months, usd_per_eur), "origins": origins,
    }


def _index_row(data: dict) -> dict:
    t = data["total"]
    return {
        "id": data["id"], "name": data["name"], "category": data["category"], "level": 3,
        "frequency": "mensuelle", "source": data["source"]["name"],
        "last_period": data["months"][-1],
        "eur_kg": next((v for v in reversed(t["eur_kg"]) if v is not None), None),
        "usd_kg": next((v for v in reversed(t["usd_kg"]) if v is not None), None),
        "change_1": _change(t["eur_kg"], 1),
        "change_12": _change(t["eur_kg"], 12),
        "spark": t["eur_kg"][-36:],
    }


def _late(row: dict, today: dt.date) -> bool:
    """La dernière donnée est-elle plus ancienne que le délai habituel de la source ?"""
    p = str(row.get("last_period") or "")
    try:
        if len(p) == 10:
            return (today - dt.date.fromisoformat(p)).days > 10
        if len(p) == 7:
            lag = (today.year - int(p[:4])) * 12 + today.month - int(p[5:7])
            return lag > (8 if "Comtrade" in row.get("source", "") else 5)
        if len(p) == 4:
            return today.year - int(p) > 2
    except ValueError:
        return False
    return False


EVENT_PROBLEMS: list[str] = []  # catalogue d'événements : format, dates, liens


def _context_series(name: str, fetch, previous_key: str) -> pd.Series | None:
    """Télécharge une série de contexte ; en cas d'échec, reprend la dernière version publiée."""
    try:
        s = fetch()
        store.save_context(name, s)
        return s
    except Exception as exc:
        print(f"  {name} : échec, on garde les données précédentes :", exc)
        FAILURES.append(f"{name} : {exc}")
        prev = OUT / "contexte.json"
        if prev.exists():
            d = json.loads(prev.read_text(encoding="utf-8")).get(previous_key)
            if d:
                return pd.Series(d["usd_bbl"] if "usd_bbl" in d else d["values"], index=d["months"], dtype="float64")
        return None


def build_context_and_events(index: list[dict], usd_m: pd.Series) -> None:
    print("Contexte : Brent (EIA via FRED) et indice ONI (NOAA)")
    brent = _context_series("brent", context.fetch_brent, "brent")
    oni = _context_series("enso-oni", context.fetch_oni, "oni")
    EVENT_PROBLEMS.extend(build_events.build(OUT, index, brent, oni, usd_m))
    store.sync_events(EVENTS)
    if dt.date.today().weekday() == 0:  # liens des sources vérifiés une fois par semaine (lundi)
        EVENT_PROBLEMS.extend(check_events.check_links(EVENTS))
    print(f"Événements : {len(EVENTS)}, problèmes : {len(EVENT_PROBLEMS)}")


def _write_alerts(index: list[dict]) -> None:
    today = dt.date.today()
    late = [r for r in index if r.get("late") and not r.get("hidden")]
    lines = []
    if FAILURES:
        lines += ["## Sources en échec pendant la collecte", ""] + [f"- {f}" for f in FAILURES] + [""]
    if late:
        lines += ["## Séries en retard sur le délai habituel de leur source", ""] + \
                 [f"- {r['id']} : dernière donnée {r['last_period']} ({r['source']})" for r in late] + [""]
    path = ROOT / "alertes.md"
    if lines:
        path.write_text(f"Collecte du {today.isoformat()}\n\n" + "\n".join(lines), encoding="utf-8")
        print("\n".join(lines))
    elif path.exists():
        path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cardamom-pages", type=int, default=3)
    parser.add_argument("--only", help="identifiant d'une seule matière (test)")
    args = parser.parse_args()

    usd_m = ecb.rates("USD", "M")
    gbp_m = ecb.rates("GBP", "M")
    store.save_fx("GBP", "M", gbp_m)
    usd_d = ecb.rates("USD", "D", "2015-01-01")
    inr_d = ecb.rates("INR", "D", "2015-01-01")
    store.save_fx("USD", "M", usd_m)
    store.save_fx("USD", "D", usd_d)
    store.save_fx("INR", "D", inr_d)
    store.sync_catalog(SOURCES, series_rows(), COMPARISONS)
    print("Stockage :", "base de données" if store.using_db() else "fichiers CSV")

    index = []
    for m in MATERIALS:
        if args.only and m["id"] != args.only:
            continue
        print("Eurostat :", m["id"])
        data = build_material(m, usd_m)
        if not data:
            continue
        _write(f"{m['id']}.json", data)
        t = data["total"]
        index.append({
            "id": m["id"], "name": m["name"], "category": m["category"], "level": 3,
            "frequency": "mensuelle", "source": SOURCE_EUROSTAT["name"],
            "last_period": data["months"][-1],
            "eur_kg": next((v for v in reversed(t["eur_kg"]) if v is not None), None),
            "usd_kg": next((v for v in reversed(t["usd_kg"]) if v is not None), None),
            "change_1": _change(t["eur_kg"], 1),
            "change_12": _change(t["eur_kg"], 12),
            "spark": t["eur_kg"][-36:],
        })

    # Pays-ports : Pays-Bas, Espagne (Eurostat) et Royaume-Uni (HMRC). Après Eurostat, dont on reprend les noms de pays.
    for port in PORTS:
        for m in MATERIALS:
            sid = f"{port['id']}-{m['id']}"
            if args.only and args.only not in (sid, f"{port['id']}-*"):
                continue
            print("Pays-port :", sid)
            try:
                data = build_port(m, port, usd_m, gbp_m)
            except Exception as exc:  # une source en panne ne bloque pas les autres
                print("  échec, on garde les données précédentes :", exc)
                FAILURES.append(f"{sid} : {exc}")
                prev = OUT / f"{sid}.json"
                data = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else None
            else:
                if data:
                    _write(f"{sid}.json", data)
            if data:
                index.append({**_index_row(data), "hidden": True})  # visibles dans les comparaisons par pays-port

    if census._key() and (not args.only or args.only.startswith("us-")):
        try:
            codes = census.discover()
            (RAW / "census").mkdir(parents=True, exist_ok=True)
            codes.to_csv(RAW / "census" / "codes_3301.csv", index=False)
        except Exception as exc:
            print("Census : liste des codes indisponible :", exc)
        for m in US_MATERIALS:
            if args.only and m["id"] != args.only:
                continue
            print("Census :", m["id"])
            try:
                data = build_us_material(m, usd_m)
            except Exception as exc:  # une huile en échec ne bloque pas les autres
                print("  échec :", exc)
                FAILURES.append(f"{m['id']} : {exc}")
                continue
            if data:
                _write(f"{m['id']}.json", data)
                index.append(_index_row(data))
            else:
                print("  aucune donnée pour", m["codes"])
    elif not args.only:
        print("Census : pas de clé CENSUS_API_KEY, huiles américaines ignorées")
        for m in US_MATERIALS:  # on garde les pages déjà publiées
            prev = OUT / f"{m['id']}.json"
            if prev.exists():
                index.append(_index_row(json.loads(prev.read_text(encoding="utf-8"))))

    c = None
    if not args.only:
        print("Spices Board : cardamome")
        try:
            c = build_cardamom_auctions(args.cardamom_pages, inr_d, usd_d)
            _write("cardamome-encheres.json", c)
        except Exception as exc:  # site lent ou indisponible : on garde la dernière version publiée
            print("  échec, on garde les données précédentes :", exc)
            FAILURES.append(f"cardamome-encheres : {exc}")
            previous = OUT / "cardamome-encheres.json"
            c = json.loads(previous.read_text(encoding="utf-8")) if previous.exists() else None
    if not args.only and c:
        index.insert(0, {
            "id": c["id"], "name": c["name"], "category": c["category"], "level": 2,
            "frequency": "quotidienne", "source": c["source"]["name"],
            "last_period": c["days"][-1], "eur_kg": c["eur_kg"][-1], "usd_kg": c["usd_kg"][-1],
            "change_1": _change(c["eur_kg"], 1), "change_12": None,
            "spark": c["eur_kg"][-60:],
        })

    if not args.only or args.only.startswith("export-"):
        for m in COMTRADE:
            if args.only and m["id"] != args.only:
                continue
            print("Comtrade :", m["id"])
            try:
                data = build_comtrade(m, usd_m)
                if data:
                    _write(f"{m['id']}.json", data)
            except Exception as exc:  # quota ou panne : on garde la dernière version publiée
                print("  échec, on garde les données précédentes :", exc)
                FAILURES.append(f"{m['id']} : {exc}")
                prev = OUT / f"{m['id']}.json"
                data = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else None
            if data:
                row = _index_row(data)
                row["level"] = 5
                if data["frequency"] == "annuelle":
                    row.update(frequency="annuelle", change_1=_change(data["total"]["eur_kg"], 1), change_12=None,
                               spark=data["total"]["eur_kg"][-12:])
                index.append(row)

    if not args.only or args.only.startswith("bresil-"):
        for m in BRAZIL:
            if args.only and m["id"] != args.only:
                continue
            print("Comex Stat :", m["id"])
            try:
                data = build_brazil(m, usd_m)
                if data:
                    _write(f"{m['id']}.json", data)
            except Exception as exc:
                print("  échec, on garde les données précédentes :", exc)
                FAILURES.append(f"{m['id']} : {exc}")
                prev = OUT / f"{m['id']}.json"
                data = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else None
            if data:
                row = {**_index_row(data), "level": 5}
                if data["frequency"] == "annuelle":
                    row.update(frequency="annuelle", change_1=_change(data["total"]["eur_kg"], 1), change_12=None,
                               spark=data["total"]["eur_kg"][-12:])
                index.append(row)

    if not args.only or args.only.startswith("miroir-"):
        for o in ORIGINS:
            if args.only and f"miroir-{o['id']}" != args.only:
                continue
            print("Comtrade, importations miroir :", o["id"])
            try:
                data = build_mirror(o, usd_m)
                if data:
                    _write(f"{data['id']}.json", data)
            except Exception as exc:
                print("  échec, on garde les données précédentes :", exc)
                FAILURES.append(f"miroir-{o['id']} : {exc}")
                prev = OUT / f"miroir-{o['id']}.json"
                data = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else None
            if data:
                index.append(_index_row(data))
            for zone in ("eu", "us"):
                sl = build_origin_slice(o, zone, usd_m)
                sid = f"{'ue' if zone == 'eu' else 'us'}-{o['id']}"
                if sl:
                    _write(f"{sid}.json", sl)
                elif (OUT / f"{sid}.json").exists():  # source non collectée cette fois
                    sl = json.loads((OUT / f"{sid}.json").read_text(encoding="utf-8"))
                if sl:
                    index.append({**_index_row(sl), "hidden": True})

    if not args.only:
        for m in INDIA_MARKETS:
            print("Spices Board :", m["id"])
            try:
                data = build_india_market(m, inr_d, usd_d)
                if data:
                    _write(f"{m['id']}.json", data)
            except Exception as exc:
                print("  échec, on garde les données précédentes :", exc)
                FAILURES.append(f"{m['id']} : {exc}")
                prev = OUT / f"{m['id']}.json"
                data = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else None
            if data:
                index.append({
                    "id": data["id"], "name": data["name"], "category": "Prix de gros en Inde", "level": 4,
                    "frequency": "quotidienne", "source": data["source"]["name"],
                    "last_period": data["days"][-1], "eur_kg": data["eur_kg"][-1], "usd_kg": data["usd_kg"][-1],
                    "change_1": _change(data["eur_kg"], 1), "change_12": None,
                    "spark": data["eur_kg"][-60:],
                })

    available = {m["id"] for m in index}
    comparisons = [
        {"id": c["id"], "name": c["name"], "series": [x for x in c["series"] if x in available]}
        for c in COMPARISONS
    ]
    comparisons = [c for c in comparisons if len(c["series"]) >= 2]

    today = dt.date.today()
    for r in index:
        r["late"] = _late(r, today)
    if not args.only:
        try:
            FAILURES.extend("contrôle de cohérence en échec : " + f for f in verify.failures(verify.run()))
        except Exception as exc:
            FAILURES.append(f"contrôles de cohérence : {exc}")
    missing = families.unassigned(index)
    if missing:
        FAILURES.append("séries sans famille ni matière (collect/families.py) : " + ", ".join(missing))
    _write_alerts(index)

    _write("index.json", {
        "comparisons": comparisons,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
        "eur_usd": round(float(usd_d.iloc[-1]), 4),
        "eur_usd_date": usd_d.index[-1],
        "materials": index,
    })
    # Classement du site : familles → matières → séries (collect/families.py).
    families.add_to_index(OUT / "index.json")

    if not args.only:
        # Contrôle de plausibilité : prix impossibles écartés (et expliqués), moyennes corrigées, score de confiance.
        report = quality.apply(OUT)
        failed = [c for c in report["checks"] if not c["ok"]]
        if failed:
            path = ROOT / "alertes.md"
            text = path.read_text(encoding="utf-8") if path.exists() else f"Collecte du {today.isoformat()}\n\n"
            text += "## Contrôles de plausibilité en échec\n\n" + "\n".join(f"- {c['name']} : {c['detail']}" for c in failed) + "\n"
            path.write_text(text, encoding="utf-8")
            print(text)

    if not args.only:
        # Après le contrôle de plausibilité : la variation des prix après chaque événement est mesurée sur les prix corrigés.
        n_fail = len(FAILURES)
        try:
            estimates.build()  # sur les prix corrigés, comme les événements
        except Exception as exc:
            FAILURES.append(f"prix estimés par les rendements : {exc}")
        build_context_and_events(index, usd_m)
        lines = [f"- {f}" for f in FAILURES[n_fail:]] + [f"- {p}" for p in EVENT_PROBLEMS]
        if lines:
            path = ROOT / "alertes.md"
            text = path.read_text(encoding="utf-8") if path.exists() else f"Collecte du {today.isoformat()}\n\n"
            text += "## Estimations, événements et séries de contexte (Brent, El Niño)\n\n" + "\n".join(lines) + "\n"
            path.write_text(text, encoding="utf-8")
            print(text)


if __name__ == "__main__":
    main()
