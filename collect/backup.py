"""Sauvegarde complète de la base : un fichier CSV compressé par table, réunis dans une archive zip.

    python collect/backup.py sauvegarde.zip

Les observations UN Comtrade sont exclues (pas de republication des données brutes, et elles se
retéléchargent avec la clé). Indépendant de la version de PostgreSQL (pas besoin de pg_dump). Pour restaurer, migrate_csv.py
n'est pas nécessaire : chaque CSV se recharge tel quel dans sa table (COPY ou Table Editor de Supabase).
"""

import io
import sys
import zipfile

import pandas as pd

import db
import store


def main(path: str) -> None:
    eng = store._eng() if store.using_db() else db.engine()
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z, eng.connect() as conn:
        for table in db.metadata.sorted_tables:
            df = pd.read_sql(table.select(), conn)
            if table.name == "observations":  # Comtrade interdit de republier ses données brutes : on les retélécharge au besoin
                comtrade = pd.read_sql(db.series.select().where(db.series.c.source_id == "comtrade"), conn)["id"]
                df = df[~df["series_id"].isin(comtrade)]
            buf = io.StringIO()
            df.to_csv(buf, index=False)
            z.writestr(f"{table.name}.csv", buf.getvalue())
            print(f"{table.name} : {len(df)} lignes")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sauvegarde.zip")
