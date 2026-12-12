"""Stockage des données brutes : base de données si DATABASE_URL est définie, sinon fichiers CSV.

Les collecteurs passent toujours par ces fonctions ; le choix du support se fait ici.
"""

import os
from pathlib import Path

import pandas as pd
from sqlalchemy import select

import db

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data"
TOTAL = {"EXT_EU27_2020": "", "-": ""}  # total des origines hors zone déclarante → partenaire ""
_engine = None


def using_db() -> bool:
    return bool(os.environ.get("DATABASE_URL"))


def _eng():
    global _engine
    if _engine is None:
        url = os.environ["DATABASE_URL"]
        if url.startswith("postgres://") or url.startswith("postgresql://"):  # format copié depuis Supabase/Neon
            url = "postgresql+psycopg://" + url.split("://", 1)[1]
        _engine = db.engine(url)
        db.init(_engine)
    return _engine


def _num(v):
    return None if pd.isna(v) else float(v)


def sync_catalog(sources: list[dict], series: list[dict], comparisons: list[dict]) -> None:
    """Met à jour la liste des sources, séries et comparaisons dans la base."""
    if not using_db():
        return
    known = {s["id"] for s in series}
    with _eng().begin() as conn:
        db.upsert(conn, db.sources, sources)
        db.upsert(conn, db.series, series)
        db.upsert(conn, db.comparisons, [{"id": c["id"], "name": c["name"]} for c in comparisons])
        conn.execute(db.comparison_series.delete())
        db.upsert(conn, db.comparison_series, [
            {"comparison_id": c["id"], "series_id": s, "position": k}
            for c in comparisons for k, s in enumerate(c["series"]) if s in known])


# --- douanes (Eurostat, Census) : l'historique complet est retéléchargé à chaque collecte ---

def save_customs(series_id: str, folder: str, df: pd.DataFrame, value_col: str) -> None:
    if not using_db():
        path = RAW / folder / f"{series_id}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        df.sort_values(["partner", "month"]).to_csv(path, index=False)
        return
    rows = []
    for r in df.itertuples(index=False):
        partner = TOTAL.get(r.partner, r.partner)
        rows.append({"series_id": series_id, "period": r.month, "partner": partner, "detail": "",
                     "partner_label": getattr(r, "label", None) if partner else "Total",
                     "value": _num(getattr(r, value_col)), "qty_kg": _num(r.qty_kg),
                     "price_kg": None, "price_min_kg": None, "price_max_kg": None})
    with _eng().begin() as conn:
        db.upsert(conn, db.observations, rows)


# --- enchères de cardamome : on ajoute les nouvelles enchères à l'historique ---

AUCTIONS_CSV = RAW / "spices_board" / "small_cardamom_auctions.csv"


def save_and_load_auctions(new: pd.DataFrame) -> pd.DataFrame:
    if not using_db():
        AUCTIONS_CSV.parent.mkdir(parents=True, exist_ok=True)
        if AUCTIONS_CSV.exists():
            new = pd.concat([pd.read_csv(AUCTIONS_CSV), new], ignore_index=True)
        out = new.drop_duplicates(subset=["date", "auctioneer"], keep="last").sort_values(["date", "auctioneer"])
        out.to_csv(AUCTIONS_CSV, index=False)
        return out
    rows = [{"series_id": "cardamome-encheres", "period": r.date, "partner": "", "detail": r.auctioneer,
             "partner_label": None, "value": None, "qty_kg": _num(r.qty_sold_kg), "price_kg": _num(r.avg_inr_kg),
             "price_min_kg": _num(r.min_inr_kg), "price_max_kg": _num(r.max_inr_kg)}
            for r in new.drop_duplicates(subset=["date", "auctioneer"], keep="last").itertuples(index=False)]
    o = db.observations
    with _eng().begin() as conn:
        db.upsert(conn, o, rows)
        res = conn.execute(select(o.c.period, o.c.detail, o.c.qty_kg, o.c.price_max_kg, o.c.price_min_kg, o.c.price_kg)
                           .where(o.c.series_id == "cardamome-encheres").order_by(o.c.period, o.c.detail)).all()
    return pd.DataFrame(res, columns=["date", "auctioneer", "qty_sold_kg", "max_inr_kg", "min_inr_kg", "avg_inr_kg"])


# --- prix de marché en Inde ---

def save_and_load_market(series_id: str, new: pd.DataFrame) -> pd.DataFrame:
    keys = ["date", "market", "grade", "source"]
    if not using_db():
        path = RAW / "spices_board" / f"market_{series_id}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            new = pd.concat([pd.read_csv(path), new], ignore_index=True)
        out = new.drop_duplicates(subset=keys, keep="last").sort_values(["date", "grade"])
        out.to_csv(path, index=False)
        return out
    new = new.fillna({"grade": "-", "source": "", "market": ""}).drop_duplicates(subset=keys, keep="last")
    rows = [{"series_id": series_id, "period": r.date, "partner": "", "detail": f"{r.market} | {r.grade} | {r.source}",
             "partner_label": None, "value": None, "qty_kg": None, "price_kg": _num(r.avg_inr_kg),
             "price_min_kg": _num(r.min_inr_kg), "price_max_kg": _num(r.max_inr_kg)}
            for r in new.itertuples(index=False)]
    o = db.observations
    with _eng().begin() as conn:
        db.upsert(conn, o, rows)
        res = conn.execute(select(o.c.period, o.c.detail, o.c.price_min_kg, o.c.price_max_kg, o.c.price_kg)
                           .where(o.c.series_id == series_id).order_by(o.c.period)).all()
    df = pd.DataFrame(res, columns=["date", "detail", "min_inr_kg", "max_inr_kg", "avg_inr_kg"])
    parts = df["detail"].str.split(" | ", n=2, expand=True, regex=False)
    df["market"], df["grade"], df["source"] = parts[0], parts[1], parts[2]
    return df.drop(columns="detail")


# --- taux de change ---

def save_fx(currency: str, freq: str, s: pd.Series) -> None:
    if not using_db():
        return
    with _eng().begin() as conn:
        db.upsert(conn, db.fx_rates, [{"currency": currency, "frequency": freq, "period": str(p), "rate": float(v)}
                                      for p, v in s.items()])


# --- exportations des pays producteurs (Comtrade) : on complète l'historique ---

def load_comtrade(series_id: str) -> pd.DataFrame:
    cols = ["period", "value_usd", "qty_kg"]
    if not using_db():
        path = RAW / "comtrade" / f"{series_id}.csv"
        return pd.read_csv(path, dtype={"period": str}) if path.exists() else pd.DataFrame(columns=cols)
    o = db.observations
    with _eng().begin() as conn:
        res = conn.execute(select(o.c.period, o.c.value, o.c.qty_kg)
                           .where(o.c.series_id == series_id, o.c.partner == "").order_by(o.c.period)).all()
    return pd.DataFrame(res, columns=cols)


def save_comtrade(series_id: str, new: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les périodes téléchargées (les plus récentes remplacent les anciennes) et renvoie tout l'historique."""
    if not using_db():
        path = RAW / "comtrade" / f"{series_id}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        out = pd.concat([load_comtrade(series_id), new], ignore_index=True)
        out = out.drop_duplicates(subset="period", keep="last").sort_values("period")
        out.to_csv(path, index=False)
        return out
    rows = [{"series_id": series_id, "period": r.period, "partner": "", "detail": "", "partner_label": "Monde",
             "value": _num(r.value_usd), "qty_kg": _num(r.qty_kg), "price_kg": None,
             "price_min_kg": None, "price_max_kg": None} for r in new.itertuples(index=False)]
    with _eng().begin() as conn:
        db.upsert(conn, db.observations, rows)
    return load_comtrade(series_id)


# --- importations miroir (Comtrade) : une ligne par pays acheteur et par mois ---

def load_mirror(series_id: str) -> pd.DataFrame:
    cols = ["reporter", "reporter_name", "period", "value_usd", "qty_kg"]
    if not using_db():
        path = RAW / "comtrade" / f"{series_id}.csv"
        return pd.read_csv(path, dtype={"period": str, "reporter": str}, keep_default_na=False, na_values=[""]) \
            if path.exists() else pd.DataFrame(columns=cols)
    o = db.observations
    with _eng().begin() as conn:
        res = conn.execute(select(o.c.partner, o.c.partner_label, o.c.period, o.c.value, o.c.qty_kg)
                           .where(o.c.series_id == series_id).order_by(o.c.period)).all()
    return pd.DataFrame(res, columns=cols)


def save_mirror(series_id: str, new: pd.DataFrame) -> pd.DataFrame:
    if not using_db():
        path = RAW / "comtrade" / f"{series_id}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        out = pd.concat([load_mirror(series_id), new], ignore_index=True)
        out = out.drop_duplicates(subset=["reporter", "period"], keep="last").sort_values(["period", "reporter"])
        out.to_csv(path, index=False)
        return out
    rows = [{"series_id": series_id, "period": r.period, "partner": r.reporter, "detail": "",
             "partner_label": r.reporter_name, "value": _num(r.value_usd), "qty_kg": _num(r.qty_kg),
             "price_kg": None, "price_min_kg": None, "price_max_kg": None} for r in new.itertuples(index=False)]
    with _eng().begin() as conn:
        db.upsert(conn, db.observations, rows)
    return load_mirror(series_id)


# --- séries de contexte (Brent, indice ONI) : l'historique complet est retéléchargé ---

def save_context(series_id: str, s: pd.Series) -> None:
    if not using_db():
        path = RAW / "contexte" / f"{series_id}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        s.rename_axis("period").rename("value").to_csv(path)
        return
    rows = [{"series_id": series_id, "period": str(p), "partner": "", "detail": "", "partner_label": None,
             "value": _num(v), "qty_kg": None, "price_kg": None, "price_min_kg": None, "price_max_kg": None}
            for p, v in s.items()]
    with _eng().begin() as conn:
        db.upsert(conn, db.observations, rows)


def event_row(e: dict) -> dict:
    """Ligne de la table events. Les liens détaillés (impacts, règle) sont dans site/data/events.json ;
    la base garde les matières visées et la règle, en texte, pour les recherches."""
    import json
    tags = sorted({t for i in e.get("impacts", []) for t in i["matieres"]})
    matieres = ",".join(tags) if tags else (f"regle:{e['regle']}" if e.get("regle") else "")
    zones = {i.get("zone") for i in e.get("impacts", [])}
    return {"id": e["id"], "date": e["date"], "fin": e.get("fin"), "type": e["type"], "titre": e["titre"],
            "resume": e["resume"], "portee": e["portee"], "matieres": matieres,
            "zone": zones.pop() if len(zones) == 1 else None,
            "effet_attendu": None, "sources": json.dumps(e["sources"], ensure_ascii=False)}


def sync_events(events: list[dict]) -> None:
    """Copie le catalogue d'événements dans la base (les événements retirés du catalogue sont supprimés)."""
    if not using_db():
        return
    rows = [event_row(e) for e in events]
    with _eng().begin() as conn:
        conn.execute(db.events.delete().where(db.events.c.id.notin_([r["id"] for r in rows])))
        db.upsert(conn, db.events, rows)
