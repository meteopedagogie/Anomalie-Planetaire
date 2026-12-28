"""Prévisions mondiales d'ECMWF (données ouvertes, CC-BY 4.0) : température moyenne de la planète, jour par jour, jusqu'à 10 jours."""
import csv
import datetime as dt
import json
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import eccodes
import numpy as np
import requests

SITES = ("https://storage.googleapis.com/ecmwf-open-data/", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/")
MODELES = ("ifs", "aifs-single")
FICHIER = "donnees/previsions.csv"
JOURS = 10
_l = threading.local()


def prendre(chemin, octets=None, essais=8):
    s = _l.__dict__.setdefault("s", requests.Session())
    absents = set()
    for k in range(essais):
        site = SITES[k % len(SITES)]
        try:
            r = s.get(site + chemin, headers={"Range": f"bytes={octets[0]}-{octets[0] + octets[1] - 1}"} if octets else {}, timeout=60)
            if r.status_code == (206 if octets else 200):
                return r.content
            if r.status_code == 404:
                absents.add(site)
                if len(absents) == len(SITES):
                    return None
                continue
        except requests.RequestException:
            pass
        time.sleep(min(20, .5 * 2 ** (k // 2)) * random.uniform(.5, 1.5))
    return None


def moyenne_mondiale(jour, modele, heure):
    """Température moyenne de la planète (°C) à une échéance ; None si le fichier manque."""
    p = f"{jour:%Y%m%d}/00z/{modele}/0p25/oper/{jour:%Y%m%d}000000-{heure}h-oper-fc"
    i = prendre(p + ".index")
    x = next((x for x in map(json.loads, filter(None, (i or b"").decode().splitlines())) if x["param"] == "2t"), None)
    g = x and prendre(p + ".grib2", (x["_offset"], x["_length"]))
    if not g or g[:4] != b"GRIB" or g[-4:] != b"7777":
        return None
    h = eccodes.codes_new_from_message(g)
    v = eccodes.codes_get_values(h).reshape(eccodes.codes_get(h, "Nj"), -1).mean(axis=1)
    eccodes.codes_release(h)
    bords = np.clip(np.linspace(90, -90, len(v)) + np.array([[90], [-90]]) / (len(v) - 1), -90, 90)
    m = float(v @ (np.sin(np.radians(bords[0])) - np.sin(np.radians(bords[1]))) / 2) - 273.15
    return m if 5 < m < 25 else None


def lire():
    if not os.path.exists(FICHIER):
        return {}
    with open(FICHIER, encoding="utf-8") as f:
        return {(r["depart"], r["modele"], int(r["jour"])): float(r["temperature"]) for r in csv.DictReader(f)}


def completer(departs, fils=16):
    """Ajoute au fichier les départs absents : une moyenne par jour (0, 6, 12 et 18 h), jour 1 = jour du départ."""
    P = lire()
    T = [(d, m, h) for d in departs for m in MODELES if (str(d), m, 1) not in P or (str(d), m, JOURS) not in P for h in range(0, 24 * JOURS, 6)]
    with ThreadPoolExecutor(fils) as ex:
        V = dict(zip(T, ex.map(lambda t: moyenne_mondiale(*t), T)))
    for d in departs:
        for m in MODELES:
            for j in range(1, JOURS + 1):
                v = [V.get((d, m, 24 * (j - 1) + h)) for h in (0, 6, 12, 18)]
                if None not in v:
                    P[str(d), m, j] = sum(v) / 4
    os.makedirs("donnees", exist_ok=True)
    with open(FICHIER, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("depart", "modele", "jour", "temperature")] + [(*k, f"{v:.3f}") for k, v in sorted(P.items())])
    return P
