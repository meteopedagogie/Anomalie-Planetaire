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
MODELES = ("ifs", "aifs-single", "ifs-ens", "aifs-ens")  # les deux derniers : moyenne de 50 scénarios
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


def reperer(t):
    """Emplacement des champs de température à 2 m d'une échéance : un seul pour IFS et AIFS, un par scénario pour les ensembles."""
    jour, modele, heure = t
    ens = modele.endswith("-ens")
    dossier = modele.removesuffix("-ens") if modele == "ifs-ens" else modele
    p = f"{jour:%Y%m%d}/00z/{dossier}/0p25/{'enfo' if ens else 'oper'}/{jour:%Y%m%d}000000-{heure}h-{'enfo-ef' if modele == 'ifs-ens' else 'enfo-pf' if ens else 'oper-fc'}"
    L = [x for x in map(json.loads, filter(None, (prendre(p + ".index") or b"").decode().splitlines())) if x["param"] == "2t" and (not ens or x["type"] == "pf")]
    return [(t, p + ".grib2", x["_offset"], x["_length"]) for x in (L if ens else L[:1])]


def moyenne_mondiale(q):
    """Température moyenne de la planète (°C) d'un champ ; None si le fichier manque ou est abîmé."""
    g = prendre(q[1], q[2:])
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


def completer(departs, fils=32):
    """Ajoute au fichier les départs absents : une moyenne par jour (0, 6, 12 et 18 h), jour 1 = jour du départ."""
    P = lire()
    T = [(d, m, h) for d in departs for m in MODELES if (str(d), m, 1) not in P or (str(d), m, JOURS) not in P for h in range(0, 24 * JOURS, 6)]
    with ThreadPoolExecutor(fils) as ex:
        Q = [q for L in ex.map(reperer, T) for q in L]
        V = {}
        for q, v in zip(Q, ex.map(moyenne_mondiale, Q)):
            if v is not None:
                V.setdefault(q[0], []).append(v)
    V = {t: sum(v) / len(v) for t, v in V.items() if len(v) >= (45 if t[1].endswith("-ens") else 1)}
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
