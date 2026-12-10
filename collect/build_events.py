"""Relie les événements du catalogue (events.py) aux séries de prix et mesure ce qui s'est passé ensuite.

Pour chaque événement et chaque série concernée, on compare :
- la moyenne des 3 mois qui précèdent le mois de l'événement,
- la moyenne des 6 mois qui le suivent.
Cette variation est ensuite située parmi toutes les variations du même type dans l'historique de la série
(même calcul fait à chaque mois) : une variation « inhabituelle » est plus forte que 80 % d'entre elles.
On ne prétend pas prouver un lien de cause à effet : on montre si les prix ont bougé nettement ou non.

Les prix sont pris dans la devise d'origine de la source (euros pour Eurostat, dollars pour les douanes
américaines et Comtrade, roupies pour l'Inde), pour que les variations du taux de change ne s'y mêlent pas.
"""

import json
from pathlib import Path

import pandas as pd

import context
from check_events import validate
from events import EVENTS, TYPES, VERIFIE_LE

BEFORE, AFTER, UNUSUAL_PCTL = 3, 6, 0.80
PREFIXES = ("us-", "ue-", "export-", "miroir-")


def series_for(event: dict, ids: list[str]) -> list[str]:
    tags = set(event.get("matieres") or [])
    if not tags:
        return []
    out = []
    for sid in ids:
        if not tags & set(sid.split("-")):
            continue
        zone = event.get("zone")
        if zone == "us" and not sid.startswith("us-"):
            continue
        if zone == "ue" and (sid.startswith(("us-", "export-", "miroir-")) or "cochin" in sid or "encheres" in sid):
            continue
        out.append(sid)
    return out


def native_monthly(d: dict) -> tuple[pd.Series, str] | None:
    """Série mensuelle dans la devise de la source, ou None pour une série annuelle."""
    if d.get("frequency") == "annuelle":
        return None
    if d.get("days"):
        key = "inr_kg" if d.get("inr_kg") else "eur_kg"
        s = pd.Series(d[key], index=d["days"], dtype="float64").dropna()
        s = s.groupby(s.index.str[:7]).mean()
        return s, ("INR" if key == "inr_kg" else "EUR")
    sid = d["id"]
    eu = not sid.startswith(("us-", "export-", "miroir-"))
    key, cur = ("eur_kg", "EUR") if eu else ("usd_kg", "USD")
    s = pd.Series(d["total"][key], index=d["months"], dtype="float64")
    return s, cur


def _shift(month: str, k: int) -> str:
    p = pd.Period(month, freq="M") + k
    return str(p)


def window_change(s: pd.Series, month: str) -> tuple[float | None, float | None, float | None]:
    before = s.reindex([_shift(month, -k) for k in range(1, BEFORE + 1)]).dropna()
    after = s.reindex([_shift(month, k) for k in range(1, AFTER + 1)]).dropna()
    if len(before) < 2 or len(after) < 3 or before.mean() <= 0:
        return None, None, None
    b, a = float(before.mean()), float(after.mean())
    return b, a, a / b - 1


def observed(s: pd.Series, month: str) -> dict:
    s = s[~s.index.duplicated()].sort_index()
    full = pd.period_range(s.index.min(), s.index.max(), freq="M").astype(str)
    s = s.reindex(full)
    b, a, chg = window_change(s, month)
    if chg is None:
        last = s.dropna().index.max()
        reason = "trop récent : moins de 3 mois de données après l'événement" if last and _shift(month, 3) > last \
            else "données insuffisantes autour de cette date"
        return {"statut": "indisponible", "raison": reason}
    hist = [abs(c) for m in s.index if m != month for c in [window_change(s, m)[2]] if c is not None]
    rank = sum(h < abs(chg) for h in hist) / len(hist) if len(hist) >= 24 else None
    return {"statut": "ok", "avant": round(b, 2), "apres": round(a, 2), "variation": round(chg, 4),
            "rang": round(rank, 2) if rank is not None else None,
            "inhabituel": bool(rank is not None and rank >= UNUSUAL_PCTL)}


def verdict(expected: str | None, obs: dict) -> str | None:
    """Accord entre l'effet annoncé par la source et la variation mesurée."""
    if not expected or obs.get("statut") != "ok":
        return None
    same = (obs["variation"] > 0) == (expected == "hausse")
    if same and obs["inhabituel"]:
        return "confirme"
    if same:
        return "faible"
    return "contraire"


def build(out: Path, index_rows: list[dict], brent: pd.Series | None, oni: pd.Series | None,
          usd_per_eur_m: pd.Series | None = None) -> list[str]:
    """Écrit events.json et contexte.json. Renvoie la liste des problèmes trouvés (vide si tout va bien)."""
    ids = [r["id"] for r in index_rows]
    problems = validate(EVENTS, ids)
    names = {r["id"]: r["name"] for r in index_rows}
    cache: dict[str, tuple[pd.Series, str] | None] = {}

    def load(sid):
        if sid not in cache:
            p = out / f"{sid}.json"
            cache[sid] = native_monthly(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else None
        return cache[sid]

    events = []
    for e in sorted(EVENTS, key=lambda x: x["date"], reverse=True):
        month = e["date"][:7]
        linked = series_for(e, ids)
        checks = []
        if e["type"] == "energie" and brent is not None and not brent.empty:
            o = observed(brent, month)
            checks.append({"serie": "brent", "nom": "Pétrole Brent", "devise": "USD/baril", **o,
                           "accord": verdict(e.get("effet_attendu"), o)})
        for sid in linked:
            m = load(sid)
            if m is None:
                checks.append({"serie": sid, "nom": names.get(sid, sid), "statut": "indisponible",
                               "raison": "série annuelle : trop peu de points pour mesurer l'effet"})
                continue
            o = observed(m[0], month)
            checks.append({"serie": sid, "nom": names.get(sid, sid), "devise": m[1] + "/kg", **o,
                           "accord": verdict(e.get("effet_attendu"), o)})
        events.append({**{k: e.get(k) for k in ("id", "date", "fin", "type", "titre", "resume", "portee",
                                                    "matieres", "zone", "effet_attendu", "sources")},
                       "type_libelle": TYPES[e["type"]], "series": linked, "mesures": checks})

    with_expect = [c for e in events for c in e["mesures"] if c.get("accord")]
    summary = {k: sum(c["accord"] == k for c in with_expect) for k in ("confirme", "faible", "contraire")}
    (out / "events.json").write_text(json.dumps({
        "verifie_le": VERIFIE_LE, "types": TYPES, "events": events, "auto_evaluation": summary,
        "regles": {"avant_mois": BEFORE, "apres_mois": AFTER, "seuil_inhabituel": UNUSUAL_PCTL},
        "problemes": problems,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    ctx = {"sources": {
        "brent": {"nom": "U.S. Energy Information Administration, via FRED (série MCOILBRENTEU)", "url": context.BRENT_PAGE},
        "oni": {"nom": "NOAA, Climate Prediction Center : indice ONI", "url": context.ONI_PAGE}}}
    if brent is not None and not brent.empty:
        ctx["brent"] = {"months": list(brent.index), "usd_bbl": [round(float(v), 2) for v in brent.values]}
        if usd_per_eur_m is not None:
            rate = usd_per_eur_m.reindex(brent.index)
            ctx["brent"]["eur_bbl"] = [None if pd.isna(r) else round(float(v) / float(r), 2)
                                       for v, r in zip(brent.values, rate.values)]
    if oni is not None and not oni.empty:
        ctx["oni"] = {"months": list(oni.index), "values": [round(float(v), 2) for v in oni.values]}
        ctx["episodes"] = context.enso_episodes(oni)
    (out / "contexte.json").write_text(json.dumps(ctx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return problems
