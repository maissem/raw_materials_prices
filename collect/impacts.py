"""Comment un événement touche une matière : exposition calculée à partir des données, et sensibilité mesurée.

Trois outils :
1. exposition(série, pays) : part de la série qui vient de ces pays d'origine (importations de l'UE ou des
   États-Unis, 24 derniers mois), ou 100 % quand la série porte sur un seul pays (exportations, miroir, Inde) ;
2. règles pour les événements mondiaux : une matière n'est reliée à la fermeture de la mer Rouge que si
   l'essentiel de ses importations européennes vient de pays dont la route vers l'Europe passe par là ;
   à El Niño que si l'essentiel vient de pays où El Niño provoque d'habitude une sécheresse ; au pétrole
   seulement si l'historique montre une sensibilité nette au prix du Brent ;
3. sensibilite(...) : corrélation, sur tout l'historique, entre la variation du prix d'une matière et celle
   du Brent (ou l'indice El Niño), avec un seuil prudent pour éviter les faux liens.
"""

import math

import numpy as np
import pandas as pd

# Codes pays du Census américain → codes ISO à 2 lettres (ceux d'Eurostat)
CENSUS_ISO = {
    "5600": "ID", "5330": "IN", "7880": "MG", "7890": "KM", "2050": "GT", "2150": "HN", "2450": "HT",
    "3510": "BR", "3570": "AR", "5700": "CN", "5420": "LK", "5520": "VN", "5490": "TH", "5570": "MY",
    "5590": "SG", "6040": "PG", "7780": "UG", "7790": "KE", "7850": "MU", "4870": "BG", "4890": "TR",
    "7290": "EG", "7140": "MA", "6021": "AU", "2470": "DO", "2489": "GD", "2010": "MX", "4279": "FR",
    "4759": "IT", "4700": "ES", "4120": "GB", "4210": "NL", "4280": "DE", "4419": "CH", "3550": "UY",
    "5350": "PK", "2110": "SV", "2230": "CR", "3370": "CL", "3530": "PY", "7230": "TN", "1220": "CA",
    "4039": "NO", "4190": "IE",
}
# Mot de l'identifiant de série → pays, pour les séries qui portent sur un seul pays
ID_COUNTRY = {"madagascar": "MG", "indonesie": "ID", "inde": "IN", "guatemala": "GT", "comores": "KM",
              "bresil": "BR", "argentine": "AR", "chine": "CN", "bulgarie": "BG", "haiti": "HT",
              "cochin": "IN", "encheres": "IN"}
COUNTRY_FR = {"ID": "Indonésie", "IN": "Inde", "MG": "Madagascar", "KM": "Comores", "GT": "Guatemala",
              "HN": "Honduras", "HT": "Haïti", "BR": "Brésil", "AR": "Argentine", "CN": "Chine",
              "LK": "Sri Lanka", "VN": "Viêt Nam", "TH": "Thaïlande", "MY": "Malaisie", "SG": "Singapour",
              "PG": "Papouasie-Nouvelle-Guinée", "UG": "Ouganda", "KE": "Kenya", "TZ": "Tanzanie",
              "MU": "Maurice", "AE": "Émirats arabes unis", "BG": "Bulgarie", "TR": "Turquie", "EG": "Égypte"}

# Pays dont la route maritime vers l'Europe passe normalement par la mer Rouge et le canal de Suez
# (Asie du Sud et du Sud-Est, océan Indien, Afrique de l'Est). Fait géographique.
EAST_OF_SUEZ = {"MG", "KM", "IN", "ID", "LK", "CN", "VN", "TH", "MY", "SG", "PG", "UG", "KE", "TZ", "MU", "PK"}

# Pays où El Niño provoque d'habitude une sécheresse ou une mousson plus faible, avec la source.
ENSO_DRY = {
    "ID": "sécheresse en Indonésie", "IN": "mousson plus faible en Inde",
    "GT": "sécheresse dans le « corridor sec » d'Amérique centrale", "HN": "sécheresse dans le « corridor sec » d'Amérique centrale",
}
ENSO_SOURCES = [
    {"nom": "NOAA, Climate Prediction Center : effets habituels d'El Niño",
     "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/impacts/enso.html", "date": "2026-10"},
    {"nom": "FAO, FIDA et PAM : El Niño et le corridor sec d'Amérique centrale",
     "url": "https://www.fao.org/americas/news/news-detail/eventos-climaticos-extremos/en", "date": "2026-05-14"},
]

MIN_EXPOSURE = 0.10   # en dessous, la série n'est pas reliée à un événement qui touche un pays
RULE_EXPOSURE = 0.50  # règles mondiales : la moitié au moins de la série doit être exposée


def _iso(code: str) -> str:
    return code if len(code) == 2 else CENSUS_ISO.get(code, code)


def is_eu(sid: str) -> bool:
    return not sid.startswith(("us-", "export-", "miroir-")) and "cochin" not in sid and "encheres" not in sid


def country_shares(d: dict) -> dict[str, float]:
    """Part de chaque pays d'origine dans la série (les 6 premiers, 24 derniers mois)."""
    sid = d["id"]
    if d.get("origins") and not d.get("buyers"):
        out: dict[str, float] = {}
        for o in d["origins"]:
            if o.get("share") is not None:
                out[_iso(str(o["code"]))] = out.get(_iso(str(o["code"])), 0) + float(o["share"])
        return out
    for tok in sid.split("-"):
        if tok in ID_COUNTRY:
            return {ID_COUNTRY[tok]: 1.0}
    return {}


def exposure(shares: dict[str, float], countries) -> tuple[float, list[str]]:
    hit = sorted(((c, s) for c, s in shares.items() if c in set(countries)), key=lambda x: -x[1])
    return round(sum(s for _, s in hit), 4), [c for c, _ in hit]


def _names(codes: list[str]) -> str:
    return ", ".join(COUNTRY_FR.get(c, c) for c in codes)


def rule_links(rule: str, series: dict[str, dict], sens_oil: dict[str, dict]) -> list[dict]:
    """Séries reliées à un événement mondial selon sa règle, avec l'explication chiffrée."""
    links = []
    for sid, d in series.items():
        shares = country_shares(d)
        if rule == "mer-rouge":
            if not is_eu(sid):  # route vers l'Europe : seules les importations de l'UE sont concernées
                continue
            e, who = exposure(shares, EAST_OF_SUEZ)
            if e >= RULE_EXPOSURE:
                links.append({"serie": sid, "exposition": e, "pays": who, "canal": "transport", "sens": "hausse",
                              "sens_source": "mecanisme", "delai": [1, 6],
                              "pourquoi": f"{round(e * 100)} % des importations de l'UE viennent de pays dont la route vers l'Europe "
                                          f"passe par la mer Rouge ({_names(who)}) : trajets plus longs, fret et assurance plus chers."})
        elif rule == "el-nino":
            e, who = exposure(shares, ENSO_DRY)
            if e >= RULE_EXPOSURE:
                why = "; ".join(sorted({ENSO_DRY[c] for c in who}))
                links.append({"serie": sid, "exposition": e, "pays": who, "canal": "récolte", "sens": "hausse",
                              "sens_source": "mecanisme", "delai": [6, 18],
                              "pourquoi": f"{round(e * 100)} % de la série vient de pays où El Niño provoque d'habitude une baisse des pluies "
                                          f"({why}) : récoltes plus faibles 6 à 18 mois plus tard."})
        elif rule == "petrole":
            s = sens_oil.get(sid)
            if s and s.get("lien") == "net":
                links.append({"serie": sid, "exposition": None, "pays": [], "canal": "énergie et transport",
                              "sens": "hausse" if s["r"] > 0 else "baisse", "sens_source": "historique",
                              "delai": [s["decalage"], s["decalage"] + 6],
                              "pourquoi": f"Sur l'historique, le prix suit le Brent avec {s['decalage']} mois de décalage "
                                          f"(corrélation {s['r']:+.2f}, {s['n']} mois)."})
    return links


# --- sensibilité mesurée sur tout l'historique ---

def _full(s: pd.Series) -> pd.Series:
    """Série mensuelle sur un index continu (mois manquants = vides), pour que diff(k) compare bien k mois d'écart."""
    s = s[~s.index.duplicated()].dropna().sort_index()
    idx = pd.period_range(s.index[0], s.index[-1], freq="M").astype(str)
    return s.reindex(idx)


def _logchg(s: pd.Series, k: int) -> pd.Series:
    s = _full(s)
    s = s.where(s > 0)
    return np.log(s).diff(k)


def _significant(r: float, n: int, window: int, tests: int) -> bool:
    """Seuil prudent : les fenêtres se chevauchent (n effectif = n / fenêtre) et plusieurs décalages sont essayés."""
    n_eff = max(n / window, 1)
    z = 1.96 + 0.5 * math.log(tests)  # correction grossière pour les essais multiples
    return n_eff >= 10 and abs(r) >= max(0.25, z / math.sqrt(n_eff))


def oil_sensitivity(price: pd.Series, brent: pd.Series, window: int = 6, lags=range(0, 7)) -> dict | None:
    """Corrélation entre la variation du prix sur `window` mois et celle du Brent, décalée de 0 à 6 mois."""
    price, brent = price.dropna(), brent.dropna()
    if len(price) < 48:
        return None
    y = _logchg(price, window)
    x0 = _logchg(brent, window)
    best = None
    for lag in lags:
        x = x0.copy()
        x.index = [str(pd.Period(m, "M") + lag) for m in x.index]
        df = pd.concat([y.rename("y"), x.rename("x")], axis=1, join="inner").dropna()
        if len(df) < 48:
            continue
        r = float(df["x"].corr(df["y"]))
        if math.isnan(r):
            continue
        if best is None or abs(r) > abs(best["r"]):
            beta = float(np.polyfit(df["x"], df["y"], 1)[0])
            best = {"r": round(r, 2), "decalage": lag, "n": len(df), "elasticite": round(beta, 2)}
    if not best:
        return None
    best["lien"] = "net" if _significant(best["r"], best["n"], window, len(lags)) else "non détecté"
    return best


def enso_sensitivity(price: pd.Series, oni: pd.Series, horizon: int = 12) -> dict | None:
    """Le prix monte-t-il dans les 12 mois qui suivent un El Niño ? Corrélation entre l'indice ONI d'un mois
    et la variation du prix sur les 12 mois suivants, et hausse moyenne après les mois d'El Niño modéré ou plus."""
    price = price.dropna()
    if len(price) < 60:
        return None
    fwd = _logchg(price, horizon).shift(-horizon)
    df = pd.concat([oni.rename("x"), fwd.rename("y")], axis=1, join="inner").dropna()
    if len(df) < 60:
        return None
    r = float(df["x"].corr(df["y"]))
    nino = df[df["x"] >= 1.0]["y"]
    rest = df[df["x"] < 0.5]["y"]
    out = {"r": round(r, 2), "n": len(df),
           "apres_el_nino": round(float(np.expm1(nino.mean())), 3) if len(nino) >= 6 else None,
           "autres_mois": round(float(np.expm1(rest.mean())), 3) if len(rest) >= 6 else None}
    out["lien"] = "net" if _significant(r, len(df), horizon, 1) else "non détecté"
    return out
