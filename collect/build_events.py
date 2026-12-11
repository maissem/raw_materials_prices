"""Relie chaque événement aux matières qu'il touche vraiment, et mesure ce qui s'est passé ensuite.

Un lien événement → série n'existe que s'il a une raison :
- événement précis (cyclone à Madagascar, prix minimum de la vanille…) : le catalogue indique les matières,
  les pays d'origine touchés, le canal, le sens et le délai attendus. La série n'est reliée que si au moins
  10 % de ce qu'elle mesure vient de ces pays, d'après ses propres données ;
- événement mondial : une règle choisit les séries à partir des données (impacts.py) : route maritime
  par la mer Rouge, production dans des pays sensibles à El Niño, ou sensibilité mesurée au pétrole.

Pour chaque lien, on compare la moyenne des 3 mois avant l'événement à celle de la fenêtre où l'effet est
attendu (le « délai » du lien), dans la devise de la source. La même comparaison est faite à chaque mois de
l'historique : une variation « inhabituelle » est plus forte que 80 % d'entre elles. On ne prouve pas la cause :
on montre si les prix (ou les volumes) ont bougé nettement, dans le sens attendu, au moment attendu.
"""

import json
from pathlib import Path

import pandas as pd

import context
import impacts
from check_events import validate
from events import EVENTS, TYPES, VERIFIE_LE

BEFORE, UNUSUAL_PCTL = 3, 0.80


def matches(tags, sid: str, zone: str | None) -> bool:
    if not set(tags) & set(sid.split("-")):
        return False
    if zone == "us" and not sid.startswith("us-"):
        return False
    if zone == "ue" and not impacts.is_eu(sid):
        return False
    return True


def series_for(event: dict, ids: list[str]) -> list[str]:
    """Séries désignées par les mots-clés de l'événement (avant le filtre d'exposition)."""
    tags = {t for imp in event.get("impacts") or [] for t in imp["matieres"]}
    return [sid for sid in ids if matches(tags, sid, event.get("zone"))]


def native_monthly(d: dict, grandeur: str = "prix") -> tuple[pd.Series, str] | None:
    """Série mensuelle dans la devise de la source (ou en kg pour les volumes), None si annuelle."""
    if d.get("frequency") == "annuelle":
        return None
    if d.get("days"):
        if grandeur == "volume":
            if not d.get("qty_kg"):
                return None
            s = pd.Series(d["qty_kg"], index=d["days"], dtype="float64").dropna()
            return s.groupby(s.index.str[:7]).sum(), "kg"
        key = "inr_kg" if d.get("inr_kg") else "eur_kg"
        s = pd.Series(d[key], index=d["days"], dtype="float64").dropna()
        return s.groupby(s.index.str[:7]).mean(), ("INR/kg" if key == "inr_kg" else "EUR/kg")
    if grandeur == "volume":
        q = d["total"].get("qty_kg")
        return (pd.Series(q, index=d["months"], dtype="float64"), "kg") if q else None
    eu = impacts.is_eu(d["id"])
    key, cur = ("eur_kg", "EUR/kg") if eu else ("usd_kg", "USD/kg")
    return pd.Series(d["total"][key], index=d["months"], dtype="float64"), cur


def _shift(month: str, k: int) -> str:
    return str(pd.Period(month, freq="M") + k)


def _after_months(a: int, b: int) -> list[int]:
    a = max(a, 1)
    return list(range(a, max(b, a + 2) + 1))  # au moins 3 mois


def window_change(s: pd.Series, month: str, a: int = 1, b: int = 6):
    after_k = _after_months(a, b)
    before = s.reindex([_shift(month, -k) for k in range(1, BEFORE + 1)]).dropna()
    after = s.reindex([_shift(month, k) for k in after_k]).dropna()
    if len(before) < 2 or len(after) < min(3, len(after_k)) or before.mean() <= 0:
        return None, None, None
    bm, am = float(before.mean()), float(after.mean())
    return bm, am, am / bm - 1


def observed(s: pd.Series, month: str, delai=(1, 6)) -> dict:
    s = s[~s.index.duplicated()].dropna().sort_index()
    if s.empty:
        return {"statut": "indisponible", "raison": "pas de données"}
    full = pd.period_range(s.index.min(), s.index.max(), freq="M").astype(str)
    s = s.reindex(full)
    a, b = delai
    bm, am, chg = window_change(s, month, a, b)
    if chg is None:
        last = s.dropna().index.max()
        reason = "trop récent : la fenêtre où l'effet est attendu n'est pas encore couverte par les données" \
            if _shift(month, _after_months(a, b)[2]) > last else "données insuffisantes autour de cette date"
        return {"statut": "indisponible", "raison": reason}
    hist = [abs(c) for m in s.index if m != month for c in [window_change(s, m, a, b)[2]] if c is not None]
    rank = sum(h < abs(chg) for h in hist) / len(hist) if len(hist) >= 24 else None
    return {"statut": "ok", "avant": round(bm, 2), "apres": round(am, 2), "variation": round(chg, 4),
            "rang": round(rank, 2) if rank is not None else None,
            "inhabituel": bool(rank is not None and rank >= UNUSUAL_PCTL)}


def verdict(expected: str | None, obs: dict) -> str | None:
    """Accord entre le sens attendu et la variation mesurée."""
    if not expected or obs.get("statut") != "ok":
        return None
    same = (obs["variation"] > 0) == (expected == "hausse")
    if same and obs["inhabituel"]:
        return "confirme"
    if same:
        return "faible"
    return "contraire"


def sensitivities(series: dict[str, dict], brent: pd.Series | None, oni: pd.Series | None) -> dict:
    out = {}
    for sid, d in series.items():
        m = native_monthly(d)
        if m is None:
            continue
        row = {}
        if brent is not None and not brent.empty:
            row["petrole"] = impacts.oil_sensitivity(m[0], brent)
        if oni is not None and not oni.empty:
            row["el_nino"] = impacts.enso_sensitivity(m[0], oni)
        row = {k: v for k, v in row.items() if v}
        if row:
            out[sid] = row
    return out


def links_for(e: dict, series: dict[str, dict], sens: dict) -> list[dict]:
    """Séries touchées par un événement, avec canal, sens, délai, exposition et explication."""
    if e.get("regle"):
        oil = {sid: v["petrole"] for sid, v in sens.items() if v.get("petrole")}
        return impacts.rule_links(e["regle"], series, oil)
    links = []
    for imp in e.get("impacts") or []:
        for sid, d in series.items():
            if not matches(imp["matieres"], sid, e.get("zone")) or any(l["serie"] == sid for l in links):
                continue
            exp, who = (None, [])
            if imp.get("pays"):
                exp, who = impacts.exposure(impacts.country_shares(d), imp["pays"])
                if exp < impacts.MIN_EXPOSURE:
                    continue
            links.append({"serie": sid, "exposition": exp, "pays": who, "canal": imp["canal"],
                          "grandeur": imp.get("grandeur", "prix"), "sens": imp["sens"],
                          "sens_source": imp["sens_source"], "delai": imp["delai"], "pourquoi": imp["pourquoi"]})
    return links


def build(out: Path, index_rows: list[dict], brent: pd.Series | None, oni: pd.Series | None,
          usd_per_eur_m: pd.Series | None = None) -> list[str]:
    """Écrit events.json et contexte.json. Renvoie la liste des problèmes trouvés (vide si tout va bien)."""
    ids = [r["id"] for r in index_rows]
    problems = validate(EVENTS, ids)
    names = {r["id"]: r["name"] for r in index_rows}
    series = {}
    for sid in ids:
        p = out / f"{sid}.json"
        if p.exists():
            series[sid] = json.loads(p.read_text(encoding="utf-8"))
    sens = sensitivities(series, brent, oni)

    events = []
    for e in sorted(EVENTS, key=lambda x: x["date"], reverse=True):
        month = e["date"][:7]
        links = []
        for l in links_for(e, series, sens):
            grandeur = l.get("grandeur", "prix")
            m = native_monthly(series[l["serie"]], grandeur)
            if m is None:
                o, unit = {"statut": "indisponible", "raison": "série annuelle : trop peu de points pour mesurer l'effet"}, None
            else:
                o, unit = observed(m[0], month, tuple(l["delai"])), m[1]
            links.append({**l, "nom": names.get(l["serie"], l["serie"]), "grandeur": grandeur, "unite": unit,
                          "mesure": o, "accord": verdict(l.get("sens"), o)})
        brent_obs = None
        if e["type"] == "energie" and brent is not None and not brent.empty:
            brent_obs = observed(brent, month, (0, 3))
        events.append({**{k: e.get(k) for k in ("id", "date", "fin", "type", "titre", "resume", "portee", "zone",
                                                    "regle", "sources")},
                       "type_libelle": TYPES[e["type"]], "liens": links, "brent": brent_obs,
                       "series": [l["serie"] for l in links]})

    accords = [l["accord"] for e in events for l in e["liens"] if l.get("accord")]
    summary = {k: accords.count(k) for k in ("confirme", "faible", "contraire")}
    summary["liens"] = sum(len(e["liens"]) for e in events)
    summary["sans_sens"] = sum(1 for e in events for l in e["liens"] if not l.get("sens"))
    (out / "events.json").write_text(json.dumps({
        "verifie_le": VERIFIE_LE, "types": TYPES, "events": events, "auto_evaluation": summary,
        "sensibilites": sens, "noms": {sid: names.get(sid, sid) for sid in sens},
        "regles": {"avant_mois": BEFORE, "seuil_inhabituel": UNUSUAL_PCTL, "exposition_min": impacts.MIN_EXPOSURE,
                   "exposition_regle": impacts.RULE_EXPOSURE},
        "sources_el_nino": impacts.ENSO_SOURCES, "problemes": problems,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    ctx = {"sources": {
        "brent": {"nom": "U.S. Energy Information Administration, via FRED (série MCOILBRENTEU)", "url": context.BRENT_PAGE},
        "oni": {"nom": "NOAA, Climate Prediction Center : indice ONI", "url": context.ONI_PAGE}}}
    if brent is not None and not brent.empty:
        ctx["brent"] = {"months": list(brent.index), "usd_bbl": [round(float(v), 2) for v in brent.values]}
        if usd_per_eur_m is not None and not usd_per_eur_m.empty:
            rate = usd_per_eur_m.reindex(brent.index)
            ctx["brent"]["eur_bbl"] = [None if pd.isna(r) else round(float(v) / float(r), 2)
                                       for v, r in zip(brent.values, rate.values)]
    if oni is not None and not oni.empty:
        ctx["oni"] = {"months": list(oni.index), "values": [round(float(v), 2) for v in oni.values]}
        ctx["episodes"] = context.enso_episodes(oni)
    (out / "contexte.json").write_text(json.dumps(ctx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return problems
