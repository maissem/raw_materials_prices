"""Contrôles automatiques de cohérence entre sources, recalculés à chaque collecte.

Trois sortes de contrôles, sur les 12 derniers mois où les deux séries ont un prix
(moyennes pondérées par les quantités) :

- « même flux » : deux publications des mêmes chiffres (ex. exportations du Brésil selon les douanes
  brésiliennes et selon UN Comtrade). L'écart doit être quasi nul ; sinon l'une des collectes est fausse.
- « miroir » : les exportations d'un pays vers un autre, comparées aux importations déclarées par cet autre
  pays depuis le premier. Le prix à l'import (CAF : transport et assurance compris) doit être un peu
  au-dessus du prix à l'export (FOB) : en général entre 0,95 et 1,3 fois.
- « pays-port » : le prix à l'import d'un pays-port comparé à celui de l'UE entière. Un écart de plus du
  simple au double signale un marché différent (réexportations, autres qualités) : à lire avec prudence.

Résultat : site/data/verifications.json, affiché sur la page Méthode et les pages de comparaison.
"""

import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data"

# (série, code pays dans les origines de la série ou None pour le total)
SAME_FLOW = [
    {"id": "orange-bresil-deux-sources", "label": "Huile d'orange exportée par le Brésil : douanes brésiliennes et UN Comtrade",
     "a": ("bresil-orange", None), "b": ("export-orange-bresil", None)},
]
MIRROR = [
    {"id": "orange-bresil-pays-bas", "label": "Huile d'orange : exportations du Brésil vers les Pays-Bas et importations néerlandaises depuis le Brésil",
     "a": ("bresil-orange", "NL"), "b": ("nl-orange", "BR")},
    {"id": "orange-bresil-ue", "label": "Huile d'orange : exportations totales du Brésil (FOB) et importations de l'UE depuis le Brésil (CAF)",
     "a": ("export-orange-bresil", None), "b": ("orange", "BR")},
    {"id": "orange-bresil-etats-unis", "label": "Huile d'orange : exportations du Brésil vers les États-Unis et importations américaines depuis le Brésil",
     "a": ("bresil-orange", "US"), "b": ("us-orange", "3510")},
    {"id": "orange-bresil-royaume-uni", "label": "Huile d'orange : exportations du Brésil vers le Royaume-Uni et importations britanniques depuis le Brésil",
     "a": ("bresil-orange", "GB"), "b": ("uk-orange", "BR")},
]
SAME_TOL = 0.03          # écart toléré entre deux publications du même flux
MIRROR_RANGE = (0.95, 1.35)
PORT_RANGE = (0.5, 2.0)
PORTS = ("nl", "es", "uk")


def _load(sid: str) -> dict | None:
    p = OUT / f"{sid}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _monthly(sid: str, partner: str | None) -> dict[str, tuple[float, float]] | None:
    """Mois → (prix €/kg, quantité kg) pour le total ou un pays partenaire d'une série mensuelle."""
    d = _load(sid)
    if not d or d.get("frequency") != "mensuelle" or "months" not in d:
        return None
    if partner is None:
        t = d["total"]
    else:
        t = next((o for o in d.get("origins", []) if o["code"] == partner), None)
        if t is None:
            return None
    out = {}
    for m, e, q in zip(d["months"], t["eur_kg"], t.get("qty_kg") or [None] * len(d["months"])):
        if e is not None:
            out[m] = (e, q if q else 1.0)
    return out


def _compare(a: dict, b: dict, n: int = 12):
    common = sorted(set(a) & set(b))
    if common:  # au plus les 3 dernières années : des mois trop anciens ne disent rien de la situation actuelle
        last = common[-1]
        common = [m for m in common if m > f"{int(last[:4]) - 3}{last[4:]}"]
    common = common[-n:]
    if len(common) < 6:
        return None
    wa = sum(a[m][0] * a[m][1] for m in common) / sum(a[m][1] for m in common)
    wb = sum(b[m][0] * b[m][1] for m in common) / sum(b[m][1] for m in common)
    return common, wa, wb


def run() -> list[dict]:
    checks = []

    def add(kind, cid, label, a_ref, b_ref, ok_range, explain):
        a, b = _monthly(*a_ref), _monthly(*b_ref)
        if not a or not b:
            return
        res = _compare(a, b)
        if not res:
            return
        common, wa, wb = res
        ratio = wb / wa
        ok = ok_range[0] <= ratio <= ok_range[1]
        checks.append({
            "id": cid, "kind": kind, "label": label, "series": [a_ref[0], b_ref[0]],
            "from": common[0], "to": common[-1], "a_eur_kg": round(wa, 2), "b_eur_kg": round(wb, 2),
            "ratio": round(ratio, 3), "expected": list(ok_range), "status": "ok" if ok else "ecart",
            "explain": explain,
        })

    for c in SAME_FLOW:
        add("meme-flux", c["id"], c["label"], c["a"], c["b"], (1 - SAME_TOL, 1 + SAME_TOL),
            "Deux publications des mêmes déclarations douanières : elles doivent coïncider.")
    for c in MIRROR:
        add("miroir", c["id"], c["label"], c["a"], c["b"], MIRROR_RANGE,
            "Le prix à l'import (CAF) inclut transport et assurance : il doit dépasser légèrement le prix à l'export (FOB).")

    from materials import MATERIALS, PORTS as PORT_DEFS
    names = {p["id"]: p["name"] for p in PORT_DEFS}
    for m in MATERIALS:
        for p in PORTS:
            add("pays-port", f"{p}-{m['id']}-ue", f"{m['name']} : {names[p]} comparé à l'UE entière",
                (m["id"], None), (f"{p}-{m['id']}", None), PORT_RANGE,
                "Un écart de plus du simple au double signale un marché différent (réexportations, qualités, petits volumes).")

    from materials import COMPARISONS
    for c in checks:  # page de comparaison qui montre les deux séries
        c["compare"] = next((x["id"] for x in COMPARISONS if all(s in x["series"] for s in c["series"])), None)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "verifications.json").write_text(json.dumps({
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "checks": checks,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return checks


def failures(checks: list[dict]) -> list[str]:
    """Contrôles en échec qui signalent probablement une erreur de collecte (pas les écarts de marché)."""
    return [f"{c['label']} : rapport {c['ratio']} (attendu entre {c['expected'][0]} et {c['expected'][1]}), "
            f"{c['from']} à {c['to']}" for c in checks if c["status"] != "ok" and c["kind"] != "pays-port"]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    for c in run():
        print(f"{c['status']:6} {c['ratio']:7.3f}  {c['label']}  ({c['a_eur_kg']} / {c['b_eur_kg']} €/kg, {c['from']}–{c['to']})")
