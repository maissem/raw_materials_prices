"""Vérifications automatiques du catalogue d'événements.

    python collect/check_events.py           # format, dates, mots-clés reliés à des séries existantes
    python collect/check_events.py --liens   # + chaque lien source répond-il ?

Le même contrôle de format tourne à chaque collecte (run.py) : un problème déclenche l'alerte habituelle.
"""

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("id", "date", "type", "titre", "resume", "portee", "sources")
RULES = (None, "mer-rouge", "el-nino", "petrole")
IMPACT_FIELDS = ("matieres", "canal", "sens", "sens_source", "delai", "pourquoi")
DATE_RE = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")
ID_RE = re.compile(r"^[a-z0-9-]{3,60}$")


def _date(s: str) -> dt.date:
    return dt.date.fromisoformat(s if len(s) == 10 else s + "-01")


def validate(events: list[dict], series_ids: list[str], today: dt.date | None = None) -> list[str]:
    from events import TYPES
    today = today or dt.date.today()
    problems, seen = [], set()
    tokens = {t for sid in series_ids for t in sid.split("-")}
    for k, e in enumerate(events):
        eid = e.get("id", f"#{k}")
        miss = [f for f in REQUIRED if f not in e]
        if miss:
            problems.append(f"{eid} : champs manquants {miss}")
            continue
        if not ID_RE.match(eid):
            problems.append(f"{eid} : identifiant invalide")
        if eid in seen:
            problems.append(f"{eid} : identifiant en double")
        seen.add(eid)
        for f in ("date", "fin"):
            v = e.get(f)
            if v is None and f == "fin":
                continue
            if not isinstance(v, str) or not DATE_RE.match(v):
                problems.append(f"{eid} : {f} « {v} » n'est pas au format AAAA-MM ou AAAA-MM-JJ")
                continue
            try:
                if _date(v) > today:
                    problems.append(f"{eid} : {f} {v} est dans le futur")
            except ValueError:
                problems.append(f"{eid} : {f} {v} n'est pas une date réelle")
        if e.get("fin") and DATE_RE.match(e["fin"]) and DATE_RE.match(e["date"]) and e["fin"] < e["date"]:
            problems.append(f"{eid} : la fin précède le début")
        if e["type"] not in TYPES:
            problems.append(f"{eid} : type inconnu « {e['type']} »")
        if e["portee"] not in ("mondiale", "matiere"):
            problems.append(f"{eid} : portée inconnue « {e['portee']} »")
        imps = e.get("impacts") or []
        if e.get("regle") not in RULES:
            problems.append(f"{eid} : règle inconnue « {e.get('regle')} »")
        if e.get("regle") and imps:
            problems.append(f"{eid} : un événement a soit une règle, soit des impacts, pas les deux")
        if e["portee"] == "matiere" and not imps:
            problems.append(f"{eid} : événement lié à une matière sans impact décrit")
        for k2, imp in enumerate(imps):
            where = f"{eid} : impact n° {k2 + 1}"
            miss = [f for f in IMPACT_FIELDS if f not in imp]
            if miss:
                problems.append(f"{where} : champs manquants {miss}")
                continue
            for t in imp["matieres"]:
                if series_ids and t not in tokens:
                    problems.append(f"{where} : le mot-clé « {t} » ne correspond à aucune série")
            if imp["sens"] not in (None, "hausse", "baisse"):
                problems.append(f"{where} : sens doit être hausse, baisse ou None")
            if imp["sens_source"] not in ("source", "mecanisme"):
                problems.append(f"{where} : sens_source doit être source ou mecanisme")
            d = imp["delai"]
            if not (isinstance(d, list) and len(d) == 2 and all(isinstance(x, int) for x in d) and 0 <= d[0] <= d[1] <= 24):
                problems.append(f"{where} : délai invalide {d} (deux nombres de mois entre 0 et 24)")
            if imp.get("grandeur", "prix") not in ("prix", "volume"):
                problems.append(f"{where} : grandeur doit être prix ou volume")
            if imp.get("pays") is not None and not all(isinstance(c, str) and len(c) == 2 for c in imp["pays"]):
                problems.append(f"{where} : pays en codes ISO à 2 lettres")
            if len(imp["pourquoi"]) < 20:
                problems.append(f"{where} : explication trop courte")
        if e.get("zone") not in (None, "us", "ue"):
            problems.append(f"{eid} : zone inconnue « {e['zone']} »")
        if not e["sources"]:
            problems.append(f"{eid} : aucune source")
        for s in e["sources"]:
            if not str(s.get("url", "")).startswith("https://"):
                problems.append(f"{eid} : lien non sécurisé ou absent ({s.get('url')})")
            if not s.get("nom"):
                problems.append(f"{eid} : source sans nom")
            if not DATE_RE.match(str(s.get("date", ""))):
                problems.append(f"{eid} : source sans date de publication ({s.get('url')})")
        if not 20 <= len(e["resume"]) <= 600:
            problems.append(f"{eid} : résumé trop court ou trop long ({len(e['resume'])} caractères)")
    return problems


def check_links(events: list[dict], timeout: int = 30) -> list[str]:
    """Liens qui ne répondent pas. Certains sites refusent les robots (403) : signalé « à vérifier »."""
    import requests
    out = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; parfum-prix link check)"}
    for url in sorted({s["url"] for e in events for s in e["sources"]}):
        try:
            r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, stream=True)
            r.close()
            if r.status_code in (401, 403, 429):
                out.append(f"à vérifier à la main (le site refuse les robots, code {r.status_code}) : {url}")
            elif r.status_code >= 400:
                out.append(f"lien cassé (code {r.status_code}) : {url}")
        except requests.RequestException as exc:
            out.append(f"lien injoignable ({type(exc).__name__}) : {url}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--liens", action="store_true", help="vérifier aussi que chaque lien répond")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).parent))
    from events import EVENTS
    idx = ROOT / "site" / "data" / "index.json"
    ids = [m["id"] for m in json.loads(idx.read_text(encoding="utf-8"))["materials"]] if idx.exists() else []
    problems = validate(EVENTS, ids)
    links = check_links(EVENTS) if args.liens else []
    for p in problems + links:
        print("-", p)
    print(f"{len(EVENTS)} événements, {len(problems)} problème(s) de format"
          + (f", {len(links)} lien(s) à revoir" if args.liens else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
