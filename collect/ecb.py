"""Taux de change de référence de la Banque centrale européenne (réutilisation libre, source à citer)."""

import io
import time

import pandas as pd
import requests

API = "https://data-api.ecb.europa.eu/service/data/EXR/{freq}.{cur}.EUR.SP00.A"


def rates(currency: str, freq: str = "M", start: str = "2002-01") -> pd.Series:
    """Combien de `currency` pour 1 euro. freq = « M » (moyenne mensuelle) ou « D » (quotidien)."""
    for attempt in range(4):  # l'API de la BCE renvoie parfois une erreur 503 passagère
        r = requests.get(
            API.format(freq=freq, cur=currency),
            params={"startPeriod": start, "format": "csvdata"},
            timeout=120,
        )
        if r.status_code == 200:
            break
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), usecols=["TIME_PERIOD", "OBS_VALUE"])
    return df.set_index("TIME_PERIOD")["OBS_VALUE"].astype(float)
