"""Base de données des prix.

La même définition sert pour PostgreSQL (production, variable d'environnement DATABASE_URL,
par exemple postgresql+psycopg://user:motdepasse@hote/base) et pour SQLite (essais en local,
fichier data/prix.sqlite si DATABASE_URL n'est pas définie).

Modèle :
- sources : organisme qui publie (Eurostat, US Census, Spices Board, UN Comtrade…) ;
- series : une matière vue par une source (ex. vanille importée par l'UE) ;
- observations : une valeur par série, période, pays partenaire et détail
  (détail = salle d'enchère, qualité… ; chaîne vide quand il n'y en a pas) ;
- fx_rates : taux de change de la BCE, pour reproduire les conversions ;
- comparisons / comparison_series : séries à afficher ensemble ;
- events : catalogue des événements datés et sourcés (copie de collect/events.py).
"""

import os
from pathlib import Path

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, MetaData, String, Table, Text,
    create_engine, func, text,
)
from sqlalchemy.engine import Engine

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_URL = f"sqlite:///{ROOT / 'data' / 'prix.sqlite'}"

metadata = MetaData()

sources = Table(
    "sources", metadata,
    Column("id", String(40), primary_key=True),          # ex. "eurostat"
    Column("name", Text, nullable=False),
    Column("url", Text),
    Column("licence", Text),
)

series = Table(
    "series", metadata,
    Column("id", String(60), primary_key=True),          # identifiant de page du site, ex. "us-rose"
    Column("name", Text, nullable=False),
    Column("category", Text, nullable=False),
    Column("source_id", String(40), ForeignKey("sources.id"), nullable=False),
    Column("kind", String(20), nullable=False),          # import | export | auction | market
    Column("reporter", String(20), nullable=False),      # zone qui déclare : EU27, US, IN, MG…
    Column("codes", Text),                               # codes douaniers séparés par des virgules
    Column("frequency", String(1), nullable=False),      # D (jour), M (mois), A (année)
    Column("currency", String(3), nullable=False),       # devise des valeurs stockées
    Column("level", Integer, nullable=False),            # type de prix affiché (2 enchère, 3 import, 4 rapporté)
    Column("note", Text),
    Column("active", Boolean, nullable=False, default=True),
)

observations = Table(
    "observations", metadata,
    Column("series_id", String(60), ForeignKey("series.id"), primary_key=True),
    Column("period", String(10), primary_key=True),      # AAAA, AAAA-MM ou AAAA-MM-JJ
    Column("partner", String(20), primary_key=True),     # code pays partenaire, "" = total
    Column("detail", String(200), primary_key=True),     # salle d'enchère, qualité… "" = aucun
    Column("partner_label", Text),
    Column("value", Float),                              # valeur totale, dans la devise de la série
    Column("qty_kg", Float),
    Column("price_kg", Float),                           # prix publié (enchères, marchés)
    Column("price_min_kg", Float),
    Column("price_max_kg", Float),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

fx_rates = Table(
    "fx_rates", metadata,
    Column("currency", String(3), primary_key=True),     # devise pour 1 euro
    Column("frequency", String(1), primary_key=True),    # D ou M
    Column("period", String(10), primary_key=True),
    Column("rate", Float, nullable=False),
)

comparisons = Table(
    "comparisons", metadata,
    Column("id", String(60), primary_key=True),
    Column("name", Text, nullable=False),
)

comparison_series = Table(
    "comparison_series", metadata,
    Column("comparison_id", String(60), ForeignKey("comparisons.id"), primary_key=True),
    Column("series_id", String(60), ForeignKey("series.id"), primary_key=True),
    Column("position", Integer, nullable=False),
)


events = Table(
    "events", metadata,
    Column("id", String(60), primary_key=True),
    Column("date", String(10), nullable=False),          # AAAA-MM ou AAAA-MM-JJ
    Column("fin", String(10)),
    Column("type", String(20), nullable=False),
    Column("titre", Text, nullable=False),
    Column("resume", Text, nullable=False),
    Column("portee", String(10), nullable=False),        # mondiale | matiere
    Column("matieres", Text),                            # mots-clés séparés par des virgules
    Column("zone", String(4)),
    Column("effet_attendu", String(10)),
    Column("sources", Text, nullable=False),             # liste JSON de {nom, url, date}
)


SCHEMA = "prix"  # sous PostgreSQL ; hors du schéma « public » que Supabase expose sur Internet


def engine(url: str | None = None) -> Engine:
    eng = create_engine(url or os.environ.get("DATABASE_URL") or DEFAULT_URL, future=True)
    if eng.dialect.name == "postgresql":
        eng = eng.execution_options(schema_translate_map={None: SCHEMA})
    return eng


def init(eng: Engine) -> None:
    """Crée le schéma et les tables manquantes (sans toucher aux données existantes)."""
    if eng.dialect.name == "postgresql":
        with eng.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
    metadata.create_all(eng)


def upsert(conn, table: Table, rows: list[dict], chunk: int = 2000) -> int:
    """Insère ou met à jour des lignes selon la clé primaire (PostgreSQL et SQLite)."""
    if not rows:
        return 0
    if conn.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    keys = [c.name for c in table.primary_key.columns]
    cols = [c for c in rows[0] if c not in keys]
    for i in range(0, len(rows), chunk):
        stmt = insert(table).values(rows[i:i + chunk])
        stmt = stmt.on_conflict_do_update(index_elements=keys, set_={c: stmt.excluded[c] for c in cols}) if cols \
            else stmt.on_conflict_do_nothing(index_elements=keys)
        conn.execute(stmt)
    return len(rows)
