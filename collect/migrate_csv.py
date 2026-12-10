"""Migration unique : importe dans la base les fichiers CSV et JSON produits jusqu'ici.

    DATABASE_URL=postgresql+psycopg://… python collect/migrate_csv.py
    python collect/migrate_csv.py            # sans DATABASE_URL : fichier data/prix.sqlite

Le script peut être relancé sans risque : chaque ligne est insérée ou mise à jour selon sa clé.
"""

import json
from pathlib import Path

import pandas as pd

import db
import store
import ecb
from materials import BRAZIL, BRAZIL_CATEGORY, PORT_CATEGORY, PORTS, COMPARISONS, COMTRADE, COMTRADE_CATEGORY, INDIA_MARKETS, ORIGIN_CATEGORY, ORIGINS, MATERIALS, US_CATEGORY, US_MATERIALS

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data"
SITE = ROOT / "site" / "data"

SOURCES = [
    {"id": "eurostat", "name": "Eurostat Comext, DS-045409", "url": "https://ec.europa.eu/eurostat/comext/newxtweb/",
     "licence": "Réutilisation libre avec mention de la source (décision 2011/833/UE)"},
    {"id": "census", "name": "US Census Bureau, International Trade", "url": "https://www.census.gov/foreign-trade/data/index.html",
     "licence": "Domaine public (CC0)"},
    {"id": "spices-board", "name": "Spices Board India", "url": "https://indianspices.com/",
     "licence": "Aucune condition publiée ; prix présentés comme indicatifs"},
    {"id": "comtrade", "name": "UN Comtrade", "url": "https://comtradeplus.un.org/",
     "licence": "Données transformées publiables avec mention ; pas de republication des données brutes"},
    {"id": "hmrc", "name": "HM Revenue & Customs, Overseas Trade Statistics", "url": "https://www.uktradeinfo.com/",
     "licence": "Open Government Licence v3.0 (réutilisation libre avec mention de la source)"},
    {"id": "comexstat", "name": "Comex Stat (MDIC, Brésil)", "url": "https://comexstat.mdic.gov.br/",
     "licence": "Données publiques du gouvernement brésilien, réutilisation avec mention de la source"},
    {"id": "ecb", "name": "Banque centrale européenne", "url": "https://data.ecb.europa.eu/", "licence": "Réutilisation libre avec mention"},
    {"id": "eia", "name": "U.S. Energy Information Administration (via FRED)", "url": "https://fred.stlouisfed.org/series/MCOILBRENTEU",
     "licence": "Domaine public (EIA)"},
    {"id": "noaa", "name": "NOAA, Climate Prediction Center", "url": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
     "licence": "Domaine public"},
]
TOTAL = {"EXT_EU27_2020": "", "-": ""}  # total des origines hors zone déclarante → partenaire ""


def _note(series_id: str) -> str | None:
    p = SITE / f"{series_id}.json"
    return json.loads(p.read_text(encoding="utf-8")).get("note") if p.exists() else None


def _num(v):
    return None if pd.isna(v) else float(v)


def series_rows() -> list[dict]:
    rows = []
    for m in MATERIALS:
        rows.append({"id": m["id"], "name": m["name"], "category": m["category"], "source_id": "eurostat",
                     "kind": "import", "reporter": "EU27", "codes": ",".join(m["codes"]), "frequency": "M",
                     "currency": "EUR", "level": 3, "note": m.get("note") or _note(m["id"]), "active": True})
    for m in US_MATERIALS:
        rows.append({"id": m["id"], "name": m["name"], "category": m.get("category", US_CATEGORY), "source_id": "census",
                     "kind": "import", "reporter": "US", "codes": ",".join(m["codes"]), "frequency": "M",
                     "currency": "USD", "level": 3, "note": _note(m["id"]), "active": True})
    rows.append({"id": "cardamome-encheres", "name": "Cardamome verte : enchères en Inde", "category": "Épices et gousses",
                 "source_id": "spices-board", "kind": "auction", "reporter": "IN", "codes": None, "frequency": "D",
                 "currency": "INR", "level": 2, "note": _note("cardamome-encheres"), "active": True})
    for m in INDIA_MARKETS:
        rows.append({"id": m["id"], "name": m["name"], "category": "Prix de gros en Inde", "source_id": "spices-board",
                     "kind": "market", "reporter": "IN", "codes": None, "frequency": "D", "currency": "INR",
                     "level": 4, "note": _note(m["id"]), "active": True})
    for m in COMTRADE:
        rows.append({"id": m["id"], "name": m["name"], "category": COMTRADE_CATEGORY, "source_id": "comtrade",
                     "kind": "export", "reporter": str(m["reporter"]), "codes": ",".join(m["codes"]),
                     "frequency": m["freq"], "currency": "USD", "level": 5, "note": m.get("note"), "active": True})
    for p in PORTS:
        for m in MATERIALS:
            rows.append({"id": f"{p['id']}-{m['id']}", "name": f"{m['name']} : importations, {p['name']}", "category": PORT_CATEGORY,
                         "source_id": p["source"], "kind": "import", "reporter": p["reporter"], "codes": ",".join(m["codes"]),
                         "frequency": "M", "currency": "GBP" if p["source"] == "hmrc" else "EUR", "level": 3,
                         "note": p["note"], "active": True})
    for m in BRAZIL:
        rows.append({"id": m["id"], "name": m["name"], "category": BRAZIL_CATEGORY, "source_id": "comexstat",
                     "kind": m["flow"], "reporter": "BR", "codes": ",".join(m["codes"]), "frequency": "M",
                     "currency": "USD", "level": 5, "note": m.get("note"), "active": True})
    for o in ORIGINS:
        rows.append({"id": f"miroir-{o['id']}", "name": o["name"] + " : tous pays acheteurs", "category": ORIGIN_CATEGORY,
                     "source_id": "comtrade", "kind": "import", "reporter": "WORLD", "codes": ",".join(o["codes"]),
                     "frequency": "M", "currency": "USD", "level": 3, "note": None, "active": True})
    rows.append({"id": "brent", "name": "Pétrole Brent (prix spot mensuel)", "category": "Contexte", "source_id": "eia",
                 "kind": "context", "reporter": "WORLD", "codes": None, "frequency": "M", "currency": "USD",
                 "level": 0, "note": "Dollars par baril", "active": True})
    rows.append({"id": "enso-oni", "name": "Indice El Niño / La Niña (ONI)", "category": "Contexte", "source_id": "noaa",
                 "kind": "context", "reporter": "WORLD", "codes": None, "frequency": "M", "currency": "",
                 "level": 0, "note": "Anomalie de température en °C, moyenne sur 3 mois centrée sur le mois indiqué",
                 "active": True})
    return rows


def customs_obs(series_id: str, path: Path, value_col: str) -> list[dict]:
    df = pd.read_csv(path, dtype={"partner": str}, keep_default_na=False, na_values=[""])
    out = []
    for r in df.itertuples(index=False):
        partner = TOTAL.get(r.partner, r.partner)
        out.append({"series_id": series_id, "period": r.month, "partner": partner, "detail": "",
                    "partner_label": getattr(r, "label", None) if partner else "Total",
                    "value": _num(getattr(r, value_col)), "qty_kg": _num(r.qty_kg),
                    "price_kg": None, "price_min_kg": None, "price_max_kg": None})
    return out


def auction_obs(path: Path) -> list[dict]:
    df = pd.read_csv(path)
    return [{"series_id": "cardamome-encheres", "period": r.date, "partner": "", "detail": r.auctioneer,
             "partner_label": None, "value": None, "qty_kg": _num(r.qty_sold_kg), "price_kg": _num(r.avg_inr_kg),
             "price_min_kg": _num(r.min_inr_kg), "price_max_kg": _num(r.max_inr_kg)}
            for r in df.itertuples(index=False)]


def market_obs(series_id: str, path: Path) -> list[dict]:
    df = pd.read_csv(path).fillna({"grade": "-", "source": "", "market": ""})
    df = df.drop_duplicates(subset=["date", "market", "grade", "source"], keep="last")
    return [{"series_id": series_id, "period": r.date, "partner": "", "detail": f"{r.market} | {r.grade} | {r.source}",
             "partner_label": None, "value": None, "qty_kg": None, "price_kg": _num(r.avg_inr_kg),
             "price_min_kg": _num(r.min_inr_kg), "price_max_kg": _num(r.max_inr_kg)}
            for r in df.itertuples(index=False)]


def fx_rows() -> list[dict]:
    rows = []
    for cur, freq, start in [("USD", "M", "2002-01"), ("USD", "D", "2015-01-01"), ("INR", "D", "2015-01-01")]:
        s = ecb.rates(cur, freq, start)
        rows += [{"currency": cur, "frequency": freq, "period": str(p), "rate": float(v)} for p, v in s.items()]
    return rows


def main() -> None:
    eng = store._eng() if store.using_db() else db.engine()
    db.init(eng)
    with eng.begin() as conn:
        db.upsert(conn, db.sources, SOURCES)
        srs = series_rows()
        db.upsert(conn, db.series, srs)
        known = {s["id"] for s in srs}
        n = 0
        for s in srs:
            if s["source_id"] == "eurostat" and (RAW / "eurostat" / f"{s['id']}.csv").exists():
                n += db.upsert(conn, db.observations, customs_obs(s["id"], RAW / "eurostat" / f"{s['id']}.csv", "value_eur"))
            elif s["source_id"] == "census" and (RAW / "census" / f"{s['id']}.csv").exists():
                n += db.upsert(conn, db.observations, customs_obs(s["id"], RAW / "census" / f"{s['id']}.csv", "value_usd"))
        n += db.upsert(conn, db.observations, auction_obs(RAW / "spices_board" / "small_cardamom_auctions.csv"))
        for m in INDIA_MARKETS:
            p = RAW / "spices_board" / f"market_{m['id']}.csv"
            if p.exists():
                n += db.upsert(conn, db.observations, market_obs(m["id"], p))
        for m in COMTRADE:
            p = RAW / "comtrade" / f"{m['id']}.csv"
            if p.exists():
                df = pd.read_csv(p, dtype={"period": str})
                n += db.upsert(conn, db.observations, [
                    {"series_id": m["id"], "period": r.period, "partner": "", "detail": "", "partner_label": "Monde",
                     "value": _num(r.value_usd), "qty_kg": _num(r.qty_kg), "price_kg": None,
                     "price_min_kg": None, "price_max_kg": None} for r in df.itertuples(index=False)])
        db.upsert(conn, db.comparisons, [{"id": c["id"], "name": c["name"]} for c in COMPARISONS])
        db.upsert(conn, db.comparison_series, [
            {"comparison_id": c["id"], "series_id": s, "position": k}
            for c in COMPARISONS for k, s in enumerate(c["series"]) if s in known])
        fx = fx_rows()
        db.upsert(conn, db.fx_rates, fx)
    print(f"{len(srs)} séries, {n} observations, {len(fx)} taux de change → {eng.url.render_as_string(hide_password=True)}")


if __name__ == "__main__":
    main()
