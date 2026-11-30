"""Rattrapage de l'historique des enchères de cardamome, page par page, avec reprise.

Le site du Spices Board est lent (environ 15 s par page) : le script enregistre après chaque page
et reprend là où il s'était arrêté.

    python collect/backfill_cardamom.py --last 592
"""

import argparse
from pathlib import Path

import pandas as pd

import spices_board

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "spices_board" / "small_cardamom_auctions.csv"
STATE = ROOT / "data" / "spices_board" / ".backfill_page"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--last", type=int, required=True, help="dernière page d'archive à lire")
    args = parser.parse_args()
    CSV.parent.mkdir(parents=True, exist_ok=True)
    start = int(STATE.read_text()) + 1 if STATE.exists() else 1
    for page in range(start, args.last + 1):
        new = spices_board.fetch_pages(page, page, pause=0.5)
        old = pd.read_csv(CSV) if CSV.exists() else new.iloc[0:0]
        merged = pd.concat([old, new], ignore_index=True)
        merged = merged.drop_duplicates(subset=["date", "auctioneer"], keep="last").sort_values(["date", "auctioneer"])
        merged.to_csv(CSV, index=False)
        STATE.write_text(str(page))
        print(f"page {page} : {len(merged)} enchères, plus ancienne {merged['date'].min()}", flush=True)
    STATE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
