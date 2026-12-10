"""Contrôle de plausibilité des prix publiés, score de confiance et rapport d'auto-évaluation.

S'exécute après la collecte, sur les fichiers site/data/*.json (donc aussi hors ligne, sans base ni clé) :

    python collect/quality.py            # contrôle et réécrit les fichiers, écrit qualite.md
    python collect/quality.py --check    # contrôle sans rien réécrire (code de sortie 1 si un contrôle échoue)

Principes :
- rien n'est supprimé : un point jugé impossible est retiré de la courbe mais conservé (clé `brut`) et affiché
  à part avec son explication ; un point seulement suspect reste sur la courbe, signalé ;
- chaque série reçoit un score de confiance de 0 à 100 avec la liste des raisons qui l'expliquent ;
- le traitement est idempotent : relancé sur des fichiers déjà traités, il repart des valeurs brutes.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import statistics
from pathlib import Path

from references import CORRECT_TOTAL, FAMILIES, PRODUCTS, SERIES

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data"
MIN_QTY_KG = 50

# Marges autour des fourchettes de marché : un prix moyen en douane mélange les qualités et les contrats,
# il peut donc s'écarter d'une cotation de négociant sans être faux.
RANGE_LOW, RANGE_HIGH = 0.5, 1.5
Z_LIMIT = 4.0          # écart robuste (en nombre d'écarts absolus médians) au-delà duquel un point est suspect
MIN_JUMP = 1.6         # et seulement s'il s'écarte d'au moins 60 % (ou 1/1,6) de la médiane des voisins

BASE_SCORE = {2: 90, 4: 75, 3: 70, 5: 65}
GRADES = [(75, "élevée"), (55, "moyenne"), (35, "faible"), (0, "très faible")]
SEVERE_RARITY = {"élevée", "très élevée"}


def _num(v):
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def _fmt(v: float) -> str:
    if v >= 100:
        return f"{v:,.0f}".replace(",", " ")
    return f"{v:.2f}".replace(".", ",")


def _main(d: dict) -> dict:
    return d["total"] if "total" in d else d


def _periods(d: dict) -> list[str]:
    return d.get("months") or d.get("days") or []


def _restore(d: dict) -> None:
    """Repart des valeurs brutes si le fichier a déjà été traité."""
    m = _main(d)
    if "brut" in m:
        m["eur_kg"], m["usd_kg"] = list(m["brut"]["eur_kg"]), list(m["brut"]["usd_kg"])
    else:
        m["brut"] = {"eur_kg": list(m["eur_kg"]), "usd_kg": list(m["usd_kg"])}
    for k in ("quality", "correction"):
        d.pop(k, None)
    for o in d.get("origins", []):
        o.pop("quality", None)


def _rates(d: dict) -> list:
    """Taux USD par EUR de chaque période, tiré des données elles-mêmes (prix en $ ÷ prix en €)."""
    m = _main(d)
    out = []
    for i in range(len(_periods(d))):
        r = None
        for obj in [m] + d.get("origins", []):
            e, u = _num(obj["eur_kg"][i]), _num(obj["usd_kg"][i])
            if e and u:
                r = u / e
                break
        out.append(r)
    return out


def _in_range(period: str, rg: dict) -> bool:
    p = period[:7]
    return rg["from"] <= p <= rg["to"] if len(p) == 7 else rg["from"][:4] <= p <= rg["to"][:4]


def product_for(sid: str, origin_label: str | None = None) -> dict | None:
    cfg = SERIES.get(sid)
    if not cfg:
        return None
    key = (cfg.get("origins") or {}).get(origin_label, cfg["product"]) if origin_label else cfg["product"]
    return {"key": key, **PRODUCTS[key]}


def tolerance(prod: dict | None) -> float:
    """Une matière rare ou produite par un seul pays connaît de vraies flambées : on élargit les seuils."""
    if not prod:
        return 1.0
    t = 1.0
    if (prod.get("rarity") or {}).get("level") in SEVERE_RARITY:
        t += 0.5
    if max((p["share"] for p in prod.get("producers", [])), default=0) >= 0.5:
        t += 0.5
    return t


# ---------------------------------------------------------------- correction des codes qui mélangent les produits

def correct_total(d: dict, prod: dict) -> dict | None:
    """Recalcule la moyenne sans les pays d'origine dont le prix est impossible pour le produit.

    valeur corrigée = valeur totale − valeur des origines impossibles ; idem pour le poids."""
    m, periods, rates = _main(d), _periods(d), _rates(d)
    removed: dict[str, dict] = {}
    changed = 0
    for i, p in enumerate(periods):
        te, tq = _num(m["eur_kg"][i]), _num(m["qty_kg"][i])
        if te is None or not tq:
            continue
        bad_v = bad_q = 0.0
        for o in d.get("origins", []):
            op = product_for(d["id"], o["label"]) or prod
            e, q = _num(o["eur_kg"][i]), _num(o["qty_kg"][i])
            if e is None or not q:
                continue
            lo, hi = op["bounds"]
            if e < lo or e > hi:
                bad_v += e * q
                bad_q += q
                r = removed.setdefault(o["label"], {"label": o["label"], "months": 0, "qty_kg": 0.0, "prices": []})
                r["months"] += 1
                r["qty_kg"] += q
                r["prices"].append(e)
        if not bad_q:
            continue
        q = tq - bad_q
        v = te * tq - bad_v
        new = v / q if q >= MIN_QTY_KG and v > 0 else None
        m["eur_kg"][i] = round(new, 2) if new else None
        m["usd_kg"][i] = round(new * rates[i], 2) if new and rates[i] else None
        changed += 1
    if not changed:
        return None
    parts = [f"{r['label']} ({_fmt(r['qty_kg'])} kg sur {r['months']} mois, autour de {_fmt(statistics.median(r['prices']))} €/kg)"
             for r in sorted(removed.values(), key=lambda r: -r["qty_kg"])]
    return {
        "months": changed,
        "origins": [{"label": r["label"], "months": r["months"], "qty_kg": round(r["qty_kg"]),
                     "median_eur_kg": round(statistics.median(r["prices"]), 2)} for r in removed.values()],
        "text": (f"Moyenne recalculée sur {changed} mois sans les déclarations dont le prix est impossible pour "
                 f"ce produit (moins de {_fmt(prod['bounds'][0])} €/kg ou plus de {_fmt(prod['bounds'][1])} €/kg) : "
                 + "; ".join(parts) + ". La moyenne brute reste affichée en gris."),
    }


# ---------------------------------------------------------------- contrôles point par point

def _rolling_median(vals: list, i: int, half: int) -> float | None:
    window = [v for v in vals[max(0, i - half): i + half + 1] if v is not None]
    window_wo = [v for k, v in enumerate(vals[max(0, i - half): i + half + 1], start=max(0, i - half)) if v is not None and k != i]
    return statistics.median(window_wo) if len(window) >= 5 and window_wo else None


def check_points(d: dict, prod: dict | None) -> list[dict]:
    m, periods = _main(d), _periods(d)
    flags: list[dict] = []
    for p in m.get("excluded") or []:  # déjà écartés à la collecte (petit volume atypique)
        flags.append({"period": p, "action": "écarté", "code": "petit_volume",
                      "text": "Très petit volume à un prix plus de 3 fois éloigné des mois voisins."})

    # 1. bornes physiques du produit : point retiré de la courbe
    if prod:
        lo, hi = prod["bounds"]
        for i, p in enumerate(periods):
            e = _num(m["eur_kg"][i])
            if e is None or lo <= e <= hi:
                continue
            m["eur_kg"][i] = m["usd_kg"][i] = None
            why = "inférieur" if e < lo else "supérieur"
            flags.append({"period": p, "action": "écarté", "code": "impossible", "eur_kg": e,
                          "text": (f"{_fmt(e)} €/kg : prix {why} à la borne de plausibilité "
                                   f"({_fmt(lo)} à {_fmt(hi)} €/kg) pour « {prod['name']} ». "
                                   + (prod.get("bounds_why") or ""))})

    # 2. fourchette de marché datée : point conservé mais signalé
    if prod:
        for rg in prod.get("ranges", []):
            for i, p in enumerate(periods):
                e = _num(m["eur_kg"][i])
                if e is None or not _in_range(p, rg):
                    continue
                if e < rg["lo"] * RANGE_LOW or e > rg["hi"] * RANGE_HIGH:
                    flags.append({"period": p, "action": "signalé", "code": "hors_fourchette", "eur_kg": e,
                                  "text": (f"{_fmt(e)} €/kg, loin de la fourchette du marché "
                                           f"({_fmt(rg['lo'])} à {_fmt(rg['hi'])} €/kg) : probablement une autre qualité "
                                           "ou un mélange de produits sous le même code.")})

    # 3. saut statistique robuste (médiane mobile et écart absolu médian sur le logarithme du prix)
    vals = [_num(v) for v in m["eur_kg"]]
    logs = [math.log(v) if v and v > 0 else None for v in vals]
    daily = "days" in d
    half = 7 if daily else 6
    devs = []
    meds = []
    for i, lv in enumerate(logs):
        med = _rolling_median(logs, i, half)
        meds.append(med)
        if lv is not None and med is not None:
            devs.append(abs(lv - med))
    if len(devs) >= 12:
        mad = statistics.median(devs) * 1.4826 or 0.01
        limit = Z_LIMIT * tolerance(prod)
        jump = math.log(MIN_JUMP) * tolerance(prod)
        qty = m.get("qty_kg") or []
        already = {f["period"] for f in flags}
        for i, (lv, med) in enumerate(zip(logs, meds)):
            if lv is None or med is None or periods[i] in already:
                continue
            dev = lv - med
            if abs(dev) / mad < limit or abs(dev) < jump:
                continue
            ratio = math.exp(dev)
            q = _num(qty[i]) if i < len(qty) else None
            qwin = [x for x in qty[max(0, i - half): i + half + 1] if _num(x)] if qty else []
            small = q is not None and qwin and q < statistics.median(qwin) / 5
            word = f"{ratio:.1f} fois plus élevé" if ratio > 1 else f"{1 / ratio:.1f} fois plus bas"
            if small:
                m["eur_kg"][i] = m["usd_kg"][i] = None
                flags.append({"period": periods[i], "action": "écarté", "code": "saut_petit_volume", "eur_kg": vals[i],
                              "text": f"Prix {word} que les périodes voisines, sur un volume 5 fois plus faible que d'habitude."})
            else:
                flags.append({"period": periods[i], "action": "signalé", "code": "saut", "eur_kg": vals[i],
                              "text": (f"Prix {word} que les périodes voisines. Le volume est normal : "
                                       "la variation peut être réelle (événement de marché) ou venir d'un changement de qualité.")})
    flags.sort(key=lambda f: f["period"])
    return flags


def check_origins(d: dict, prod: dict | None) -> None:
    """Signale, pour chaque pays d'origine, les mois à un prix impossible pour le produit attendu."""
    if not prod:
        return
    for o in d.get("origins", []):
        op = product_for(d["id"], o["label"]) or prod
        lo, hi = op["bounds"]
        bad = [p for p, e in zip(_periods(d), o["eur_kg"]) if _num(e) is not None and not lo <= e <= hi]
        n = sum(1 for e in o["eur_kg"] if _num(e) is not None)
        if bad:
            o["quality"] = {"implausible": bad, "share": round(len(bad) / n, 3) if n else None, "product": op["name"],
                            "text": f"{len(bad)} mois sur {n} à un prix impossible pour ce produit (hors de {_fmt(lo)} à {_fmt(hi)} €/kg)."}
        elif op["key"] != prod["key"]:
            o["quality"] = {"implausible": [], "share": 0, "product": op["name"], "text": f"Produit attendu : {op['name']}."}


# ---------------------------------------------------------------- score de confiance

def _recent(vals: list, n: int) -> list:
    return [v for v in vals[-n:] if _num(v) is not None]


def score_series(d: dict, prod: dict | None, flags: list[dict], late: bool) -> dict:
    m = _main(d)
    level = d.get("level", 3)
    score = BASE_SCORE.get(level, 65)
    reasons = [{"impact": 0, "text": {
        2: "Enchère officielle : prix de transactions réelles, publiés chaque jour.",
        3: "Prix moyen en douane (valeur ÷ poids) : fiable pour la tendance, mais mélange les qualités.",
        4: "Prix de gros relevé sur un marché et publié par un organisme officiel.",
        5: "Prix moyen à l'export déclaré par le pays producteur : mélange les qualités et les destinations.",
    }.get(level, "Prix moyen.")}]

    def hit(impact: int, text: str):
        nonlocal score
        score += impact
        reasons.append({"impact": impact, "text": text})

    cfg = SERIES.get(d["id"], {})
    if not prod:
        hit(-10, "Aucune fourchette de référence pour ce produit : seuls les contrôles statistiques s'appliquent.")
    if d.get("correction"):
        reasons.append({"impact": 0, "text": "Moyenne corrigée : les déclarations à un prix impossible pour ce produit sont retirées (détail plus bas)."})
    if cfg.get("mixed"):
        hit(-15, "Le code douanier regroupe plusieurs produits de prix très différents : la moyenne dépend du mélange du mois.")

    # dispersion des prix entre pays d'origine (24 derniers mois)
    meds = []
    for o in d.get("origins", []):
        v = _recent(o["eur_kg"], 24)
        if len(v) >= 3 and (o.get("share") or 0) >= 0.03:
            meds.append((statistics.median(v), o["label"]))
    if len(meds) >= 2:
        (lo, lo_l), (hi, hi_l) = min(meds), max(meds)
        ratio = hi / lo if lo else None
        if ratio and ratio > 10:
            hit(-20, f"Prix de 1 à {ratio:.0f} selon l'origine ({lo_l} ~{_fmt(lo)} €/kg, {hi_l} ~{_fmt(hi)} €/kg) : "
                     "ce ne sont pas les mêmes produits. Comparez les pays plutôt que la moyenne.")
        elif ratio and ratio > 4:
            hit(-8, f"Prix de 1 à {ratio:.0f} selon l'origine : qualités différentes selon les pays.")

    # volatilité (écart médian d'une période à l'autre)
    vals = [_num(v) for v in m["eur_kg"]][-36:]
    steps = [abs(math.log(b / a)) for a, b in zip(vals, vals[1:]) if a and b]
    if len(steps) >= 6:
        vol = statistics.median(steps)
        tol = tolerance(prod)
        if vol > 0.35 * tol:
            hit(-15, f"Très instable : {vol * 100:.0f} % de variation médiane d'une période à l'autre.")
        elif vol > 0.18 * tol:
            hit(-7, f"Instable : {vol * 100:.0f} % de variation médiane d'une période à l'autre.")

    # volumes
    q = _recent(m.get("qty_kg") or [], 24)
    if q and statistics.median(q) < 500 and "days" not in d:
        hit(-8, f"Petits volumes (médiane {_fmt(statistics.median(q))} kg par période) : quelques lots font la moyenne.")

    # points écartés ou signalés récemment
    periods = _periods(d)
    recent_p = set(periods[-36:])
    n_valid = max(1, sum(1 for v in m["brut"]["eur_kg"][-36:] if _num(v) is not None))
    out = sum(1 for f in flags if f["period"] in recent_p and f["action"] == "écarté")
    sig = sum(1 for f in flags if f["period"] in recent_p and f["action"] == "signalé")
    if out:
        hit(-min(30, round(60 * out / n_valid)), f"{out} période(s) écartée(s) sur les {len(recent_p)} dernières : prix impossibles ou atypiques.")
    if sig:
        hit(-min(15, round(30 * sig / n_valid)), f"{sig} période(s) signalée(s) sur les {len(recent_p)} dernières.")

    # dernier prix par rapport à la fourchette du marché
    last_i = next((i for i in range(len(periods) - 1, -1, -1) if _num(m["eur_kg"][i]) is not None), None)
    if prod and last_i is not None:
        for rg in prod.get("ranges", []):
            if _in_range(periods[last_i], rg):
                e = m["eur_kg"][last_i]
                if rg["lo"] * RANGE_LOW <= e <= rg["hi"] * RANGE_HIGH:
                    hit(+5, f"Dernier prix cohérent avec la fourchette du marché ({_fmt(rg['lo'])} à {_fmt(rg['hi'])} €/kg).")
                else:
                    hit(-12, f"Dernier prix ({_fmt(e)} €/kg) loin de la fourchette du marché ({_fmt(rg['lo'])} à {_fmt(rg['hi'])} €/kg).")
                break
    if late:
        hit(-10, "Données en retard sur le calendrier habituel de la source.")
    if last_i is None:
        hit(-40, "Aucun prix plausible récent.")

    score = max(0, min(100, score))
    grade = next(g for s, g in GRADES if score >= s)
    return {"score": score, "grade": grade, "reasons": reasons}


def product_info(prod: dict | None, d: dict) -> dict | None:
    if not prod:
        return None
    info = {"key": prod["key"], "name": prod["name"], "bounds": prod["bounds"], "bounds_why": prod.get("bounds_why"),
            "ranges": prod.get("ranges", []), "rarity": prod.get("rarity"), "producers": prod.get("producers"),
            "producers_text": prod.get("producers_text"), "producers_sources": prod.get("producers_sources"),
            "children": [{"key": c, **{k: PRODUCTS[c].get(k) for k in ("name", "description", "bounds", "ranges", "rarity")}}
                         for c in prod.get("children", [])]}
    shares = [p["share"] for p in prod.get("producers", [])]
    top = max(prod.get("producers", []), key=lambda p: p["share"], default=None)
    if top and top["share"] >= 0.5:
        info["concentration"] = f"Production concentrée : {top['country']} ≈ {round(top['share'] * 100)} % de l'offre mondiale."
    # concentration côté importations, mesurée dans les données (indice de Herfindahl sur les parts d'origine)
    os_ = [o.get("share") or 0 for o in d.get("origins", []) if not d.get("buyers")]
    if os_:
        hhi = sum(s * s for s in os_)
        info["import_hhi"] = round(hhi, 3)
    info["tolerance"] = tolerance(prod)
    return info


# ---------------------------------------------------------------- comparaisons entre sources

def cross_source(files: dict[str, dict], comparisons: list[dict]) -> dict[str, dict]:
    """Pour chaque série d'une comparaison : rapport de sa médiane (12 dernières périodes) à celle des autres sources."""
    out: dict[str, dict] = {}
    for c in comparisons:
        meds = {}
        for sid in c["series"]:
            d = files.get(sid)
            if not d:
                continue
            annual = d.get("frequency") == "annuelle"
            # une série annuelle : sa dernière année face aux 12 derniers mois des autres sources
            v = _recent(_main(d)["eur_kg"], 1 if annual else 12 if "months" in d else 250)
            if len(v) >= (1 if annual else 3):
                meds[sid] = statistics.median(v)
        if len(meds) < 2:
            continue
        for sid, v in meds.items():
            others = statistics.median([x for k, x in meds.items() if k != sid])
            ratio = v / others
            prev = out.get(sid)
            if prev is None or abs(math.log(ratio)) > abs(math.log(prev["ratio"])):
                out[sid] = {"comparison": c["id"], "name": c["name"], "ratio": round(ratio, 2)}
    return out


# ---------------------------------------------------------------- index et rapport

def _change(values: list, back: int):
    vals = [v for v in values if _num(v) is not None]
    if len(vals) <= back or not vals[-1 - back]:
        return None
    return round(vals[-1] / vals[-1 - back] - 1, 4)


def refresh_row(row: dict, d: dict) -> None:
    m = _main(d)
    periods = _periods(d)
    last_i = next((i for i in range(len(periods) - 1, -1, -1) if _num(m["eur_kg"][i]) is not None), None)
    row["price_period"] = periods[last_i] if last_i is not None else None
    row["eur_kg"] = next((v for v in reversed(m["eur_kg"]) if _num(v) is not None), None)
    row["usd_kg"] = next((v for v in reversed(m["usd_kg"]) if _num(v) is not None), None)
    row["change_1"] = _change(m["eur_kg"], 1)
    if "months" in d and d.get("frequency") != "annuelle":
        row["change_12"] = _change(m["eur_kg"], 12)
        row["spark"] = m["eur_kg"][-36:]
    elif d.get("frequency") == "annuelle":
        row["spark"] = m["eur_kg"][-12:]
    else:
        row["spark"] = m["eur_kg"][-60:]


def self_checks(files: dict[str, dict], index: list[dict]) -> list[dict]:
    """Auto-évaluation : contrôles qui doivent toujours être vrais après le traitement."""
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    bad_ref = []
    for k, p in PRODUCTS.items():
        lo, hi = p["bounds"]
        if not 0 < lo < hi:
            bad_ref.append(f"{k} : bornes invalides")
        for rg in p.get("ranges", []):
            if not (lo <= rg["lo"] < rg["hi"] <= hi):
                bad_ref.append(f"{k} : fourchette {rg['lo']}–{rg['hi']} hors des bornes {lo}–{hi}")
            if not rg.get("sources"):
                bad_ref.append(f"{k} : fourchette sans source")
    add("Références cohérentes (fourchettes sourcées, comprises dans les bornes)", not bad_ref, "; ".join(bad_ref) or "OK")

    outside = []
    for r in index:
        d = files.get(r["id"])
        prod = product_for(r["id"]) if d else None
        if prod and _num(r.get("eur_kg")) is not None and not prod["bounds"][0] <= r["eur_kg"] <= prod["bounds"][1]:
            outside.append(f"{r['id']} ({r['eur_kg']} €/kg)")
    add("Aucun prix affiché en tête de page hors des bornes de son produit", not outside, ", ".join(outside) or "OK")

    unmapped = sorted(r["id"] for r in index if r["id"] not in SERIES)
    add("Chaque série publiée a un produit de référence", not unmapped, ", ".join(unmapped) or "OK")

    tot = masked = 0
    for d in files.values():
        m = _main(d)
        tot += sum(1 for v in m["brut"]["eur_kg"] if _num(v) is not None)
        masked += sum(1 for f in (d.get("quality") or {}).get("flags", []) if f["action"] == "écarté" and f["code"] != "petit_volume")
    share = masked / tot if tot else 0
    add("Moins de 5 % des points écartés par les nouveaux contrôles (sinon les seuils sont trop stricts)", share < 0.05,
        f"{masked} points écartés sur {tot} ({share * 100:.1f} %)")

    iris = files.get("us-iris")
    if iris:
        v = next((x for x in reversed(_main(iris)["eur_kg"]) if _num(x) is not None), None)
        add("Iris : le dernier prix publié correspond bien à un extrait d'iris (≥ 300 €/kg)", v is not None and v >= 300,
            f"dernier prix corrigé : {v} €/kg")
    return checks


def write_report(files: dict[str, dict], checks: list[dict], cross: dict, write: bool, out_dir: Path = OUT) -> dict:
    series = []
    for sid, d in sorted(files.items()):
        q = d.get("quality") or {}
        flags = q.get("flags", [])
        series.append({
            "id": sid, "name": d["name"], "score": q.get("score"), "grade": q.get("grade"),
            "product": (q.get("product") or {}).get("name"),
            "masked": sum(1 for f in flags if f["action"] == "écarté"),
            "flagged": sum(1 for f in flags if f["action"] == "signalé"),
            "last_flags": flags[-3:], "reasons": [r for r in q.get("reasons", []) if r["impact"] < 0],
            "correction": (d.get("correction") or {}).get("text"), "cross": cross.get(sid),
        })
    series.sort(key=lambda s: (s["score"] if s["score"] is not None else 101))
    report = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
              "checks": checks, "series": series,
              "summary": {g: sum(1 for s in series if s["grade"] == g) for _, g in GRADES}}
    if write:
        (out_dir / "qualite.json").write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        lines = [f"# Rapport de plausibilité des prix ({report['generated_at'][:10]})", "",
                 "Généré par `collect/quality.py`. Les séries sont classées de la moins fiable à la plus fiable.", "",
                 "## Auto-évaluation", ""]
        lines += [f"- {'✅' if c['ok'] else '❌'} {c['name']} : {c['detail']}" for c in checks]
        lines += ["", "## Confiance par série", "", "| Série | Score | Confiance | Écartés | Signalés | Principale raison |",
                  "|---|---:|---|---:|---:|---|"]
        for s in series:
            main_reason = min(s["reasons"], key=lambda r: r["impact"])["text"] if s["reasons"] else ""
            lines.append(f"| {s['id']} | {s['score']} | {s['grade']} | {s['masked']} | {s['flagged']} | {main_reason.replace('|', '/')} |")
        corr = [s for s in series if s["correction"]]
        if corr:
            lines += ["", "## Moyennes corrigées", ""] + [f"- **{s['id']}** : {s['correction']}" for s in corr]
        far = [s for s in series if s["cross"] and not 1 / 3 <= s["cross"]["ratio"] <= 3]
        if far:
            lines += ["", "## Écarts entre sources (plus de 3 fois)", ""] + [
                f"- {s['id']} : {s['cross']['ratio']} fois la médiane des autres sources de « {s['cross']['name']} »" for s in far]
        md = ROOT / "qualite.md" if out_dir.resolve() == OUT.resolve() else out_dir / "qualite.md"
        md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def references_payload() -> dict:
    fams = {}
    for k, p in PRODUCTS.items():
        if p.get("family") in FAMILIES:
            fams.setdefault(p["family"], []).append({"key": k, **p})
    return {"families": [{"id": f, "name": FAMILIES[f], "products": fams[f]} for f in FAMILIES if f in fams]}


def apply(out_dir: Path = OUT, write: bool = True) -> dict:
    index_path = out_dir / "index.json"
    index_doc = json.loads(index_path.read_text(encoding="utf-8"))
    files: dict[str, dict] = {}
    for path in sorted(out_dir.glob("*.json")):
        if path.name in ("index.json", "qualite.json", "references.json"):
            continue
        d = json.loads(path.read_text(encoding="utf-8"))
        if "id" not in d or not _periods(d):
            continue
        files[d["id"]] = d
    late = {r["id"]: r.get("late", False) for r in index_doc["materials"]}

    for sid, d in files.items():
        _restore(d)
        prod = product_for(sid)
        if prod and sid in CORRECT_TOTAL:
            corr = correct_total(d, prod)
            if corr:
                d["correction"] = corr
        check_origins(d, prod)
        flags = check_points(d, prod)
        q = score_series(d, prod, flags, late.get(sid, False))
        d["quality"] = {**q, "flags": flags, "product": product_info(prod, d)}

    cross = cross_source(files, index_doc.get("comparisons", []))
    for sid, c in cross.items():
        q = files[sid]["quality"]
        q["cross"] = c
        if not 1 / 3 <= c["ratio"] <= 3:
            word = f"{c['ratio']:.1f} fois plus élevé" if c["ratio"] > 1 else f"{1 / c['ratio']:.1f} fois plus bas"
            q["reasons"].append({"impact": -10, "text": f"Prix {word} que les autres sources de la comparaison « {c['name']} »."})
            q["score"] = max(0, q["score"] - 10)
            q["grade"] = next(g for s, g in GRADES if q["score"] >= s)

    for r in index_doc["materials"]:
        d = files.get(r["id"])
        if not d:
            continue
        refresh_row(r, d)
        q = d["quality"]
        r["quality"] = {"score": q["score"], "grade": q["grade"],
                        "masked": sum(1 for f in q["flags"] if f["action"] == "écarté"),
                        "corrected": bool(d.get("correction"))}

    checks = self_checks(files, index_doc["materials"])
    report = write_report(files, checks, cross, write, out_dir)
    if write:
        for sid, d in files.items():
            (out_dir / f"{sid}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index_doc["quality_checks"] = [{"name": c["name"], "ok": c["ok"]} for c in checks]
        index_path.write_text(json.dumps(index_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (out_dir / "references.json").write_text(json.dumps(references_payload(), ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="contrôler sans réécrire les fichiers")
    args = ap.parse_args()
    report = apply(write=not args.check)
    for c in report["checks"]:
        print("OK " if c["ok"] else "ÉCHEC", c["name"], ":", c["detail"])
    print("Confiance :", report["summary"])
    if args.check and not all(c["ok"] for c in report["checks"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
