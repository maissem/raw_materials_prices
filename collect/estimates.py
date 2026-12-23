"""Prix estimés par les rendements (`yields.py`), dans les deux sens, et comparaison aux prix observés.

    prix de l'extrait         = prix de la matière première × kilos nécessaires ÷ part de la matière dans le prix
    prix de la matière première = prix de l'extrait × part de la matière dans le prix ÷ kilos nécessaires

Le rendement ne donne que le coût matière : le résultat est donc toujours une fourchette, jamais un prix unique.
Ces estimations sont affichées à part ; elles ne modifient ni les séries ni leur score de confiance.
Prix en €/kg ; pour une série du site, moyenne des 12 derniers mois publiés, pondérée par les quantités.

    python collect/estimates.py     # recalcule site/data/estimations.json, sans réseau
"""

from __future__ import annotations

import datetime as dt
import json

import verify
from yields import DEFAULT_SHARE, DEFAULT_SHARE_WHY, SHARE_SOURCES, TRANSFORMATIONS

MONTHS_AVERAGED = 12


def _round(v: float) -> float:
    return float(f"{v:.3g}")


def product_range(raw: dict, kg: list[float], share: list[float]) -> dict:
    """Fourchette de prix de l'extrait, et coût de la seule matière première dans le cas le plus favorable."""
    return {"lo": _round(raw["lo"] * kg[0] / share[1]), "hi": _round(raw["hi"] * kg[1] / share[0]),
            "material_cost": _round(raw["lo"] * kg[0])}


def raw_range(product: dict, kg: list[float], share: list[float]) -> dict:
    """Fourchette de prix de la matière première."""
    return {"lo": _round(product["lo"] * share[0] / kg[1]), "hi": _round(product["hi"] * share[1] / kg[0])}


def compare(estimate: dict, price: dict) -> str:
    """Place un prix observé par rapport à une fourchette estimée."""
    if price["hi"] < estimate.get("material_cost", 0):
        return "sous le coût matière"
    if price["hi"] < estimate["lo"]:
        return "en dessous"
    if price["lo"] > estimate["hi"]:
        return "au-dessus"
    return "cohérent"


def observed(ref: dict, eur_usd: float) -> dict | None:
    """Prix observé en €/kg, d'une série du site ou d'une cotation. None si la série n'est pas publiée."""
    if "series" not in ref:
        rate = eur_usd if ref["cur"] == "USD" else 1
        return {"label": ref["label"], "lo": _round(ref["lo"] / rate), "hi": _round(ref["hi"] / rate),
                "to": ref["date"], "source": ref["source"]}
    prices = verify.monthly(ref["series"], None)
    if not prices:
        return None
    months = sorted(prices)[-MONTHS_AVERAGED:]
    mean = _round(sum(prices[m][0] * prices[m][1] for m in months) / sum(prices[m][1] for m in months))
    return {"label": verify.load(ref["series"])["name"], "series": ref["series"], "lo": mean, "hi": mean,
            "from": months[0], "to": months[-1]}


def _side(estimate: dict | None, base: dict | None, prices: list[dict]) -> dict:
    """Estimation d'un côté de la transformation, avec la comparaison à chaque prix observé."""
    return {"estimate": estimate, "based_on": base["label"] if base else None,
            "observed": [{**p, **({"status": compare(estimate, p)} if estimate else {})} for p in prices]}


def estimate(t: dict, eur_usd: float) -> dict:
    kg, share = t["kg"], t.get("share", DEFAULT_SHARE)
    raws, products = ([p for p in (observed(r, eur_usd) for r in t[k]) if p] for k in ("raw_prices", "product_prices"))
    raw, product = (raws or [None])[0], (products or [None])[0]
    return {
        "id": t["id"], "matiere": t["matiere"], "raw": t["raw"], "product": t["product"], "kg": kg,
        "share": share, "share_why": t.get("share_why", DEFAULT_SHARE_WHY),
        "sources": t["sources"] + [s for s in SHARE_SOURCES if "share" not in t and s not in t["sources"]], "comment": t.get("comment"),
        "product_side": _side(product_range(raw, kg, share) if raw else None, raw, products),
        "raw_side": _side(raw_range(product, kg, share) if product else None, product, raws),
    }


def build() -> list[dict]:
    eur_usd = verify.load("index")["eur_usd"]
    items = [estimate(t, eur_usd) for t in TRANSFORMATIONS]
    (verify.OUT / "estimations.json").write_text(json.dumps({
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
        "eur_usd": eur_usd, "items": items,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return items


if __name__ == "__main__":
    for item in build():
        for label, side in ((item["product"], item["product_side"]), (item["raw"], item["raw_side"])):
            e = side["estimate"]
            text = f"{e['lo']} à {e['hi']} €/kg (d'après : {side['based_on']})" if e else "pas d'estimation"
            print(f"{label} : {text}")
            for p in side["observed"]:
                print(f"    {p.get('status', 'non comparé'):22} {p['lo']} à {p['hi']}  {p['label']}")
