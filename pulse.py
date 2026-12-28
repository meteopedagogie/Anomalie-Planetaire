"""Température mondiale de l'air et des océans (Copernicus, Climate Pulse) : valeur du jour, écart à la normale, rang et records."""
import csv
import datetime as dt
import io
import os
import time
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import requests

from graphiques import tracer, tracer_mois

B = "https://sites.ecmwf.int/data/climatepulse/data/series/era5_daily_series_"
SERIES = [("Air, monde entier", "2t_global", "2t", 1940, "air", "Température mondiale de l'air", "à 2 mètres, monde entier"), ("Océans, 60°S-60°N", "sst_60S-60N_ocean", "sst", 1979, "oceans", "Température de surface des océans", "de 60°S à 60°N")]
# Écart entre 1850-1900 et 1991-2020, mois par mois (°C) : différence des deux anomalies publiées dans les bulletins mensuels de Copernicus.
# Février et juin sont précisés au millième pour retomber sur les valeurs publiées après arrondi.
PREINDUSTRIEL = [.96, .957, .95, .91, .87, .828, .80, .80, .81, .85, .89, .93]
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def decalages():
    """{(mois, jour): décalage}, sans marche d'escalier d'un mois à l'autre : droites entre les milieux de mois, calées pour que la moyenne de chaque mois redonne PREINDUSTRIEL."""
    J = [dt.date(2023, 1, 1) + dt.timedelta(k) for k in range(365)]
    milieux = [(dt.date(2023, m, 1) - J[0]).days + ((dt.date(2023 + m // 12, m % 12 + 1, 1) - dt.date(2023, m, 1)).days - 1) / 2 for m in range(1, 13)]
    base = np.array([np.interp(range(365), milieux, ligne, period=365) for ligne in np.eye(12)]).T
    par_mois = np.array([base[[j.month == m for j in J]].mean(axis=0) for m in range(1, 13)])
    v = base @ np.linalg.solve(par_mois, PREINDUSTRIEL)
    D = {(j.month, j.day): float(x) for j, x in zip(J, v)}
    D[2, 29] = (D[2, 28] + D[3, 1]) / 2
    return D


def fr(d, annee=True):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}" + (f" {d.year}" if annee else "")


def nb(v, signe=False):
    v = Decimal(str(round(v, 5))).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return f"{v:{'+' if signe else ''}.2f}".replace(".", ",").replace("-", "−")


def rang(r):
    return "**le plus chaud**" if r == 1 else f"{r}e plus chaud"


def lire(fichier, colonne, debut):
    """{date: (température, écart, statut)}, contrôlé : début attendu, aucun jour manquant, valeurs plausibles."""
    for essai in range(5):
        try:
            r = requests.get(B + fichier + ".csv", timeout=60)
            r.raise_for_status()
            break
        except requests.RequestException:
            if essai == 4:
                raise
            time.sleep(30)
    r.encoding = "utf-8"
    L = csv.DictReader(io.StringIO("\n".join(l for l in r.text.splitlines() if not l.startswith("#"))))
    S = {dt.date.fromisoformat(l["date"]): (float(l[colonne]), float(l["ano_91-20"]), l["status"]) for l in L if l[colonne]}
    a, b = min(S), max(S)
    if a != dt.date(debut, 1, 1) or len(S) != (b - a).days + 1 or not all(5 < v[0] < 30 for v in S.values()):
        raise SystemExit(f"{fichier} : série incomplète ou anormale, rien n'est publié")
    return S


def etude(S, d):
    """Rang et records du jour d, comparés seulement aux jours précédents."""
    v = S[d][0]
    P = {j: x[0] for j, x in S.items() if j < d}

    def maxi(f):
        z = [(x, j) for j, x in P.items() if f(j)]
        return max(z) if z else None
    memes = [x for j, x in P.items() if (j.month, j.day) == (d.month, d.day)]
    rec = [(nom, m) for nom, m in (("absolu", maxi(lambda j: True)), (f"pour un mois {'d’' if MOIS[d.month - 1][0] in 'ao' else 'de '}{MOIS[d.month - 1]}", maxi(lambda j: j.month == d.month)),
                                  (f"pour un {fr(d, False)}", maxi(lambda j: (j.month, j.day) == (d.month, d.day)))) if m]
    return 1 + sum(x > v for x in memes), rec, [(n, m) for n, m in rec if v > m[0]]


def moyenne(S, d, debut):
    """Moyenne du début de la période à d, et rang parmi les mêmes périodes des autres années."""
    M = {}
    for a in range(min(S).year, d.year + 1):
        z = [x[0] for j, x in S.items() if j.year == a and (debut.month, debut.day) <= (j.month, j.day) <= (d.month, d.day)]
        M[a] = sum(z) / len(z)
    e = [x[1] for j, x in S.items() if debut <= j <= d]
    return M[d.year], sum(e) / len(e), 1 + sum(m > M[d.year] for m in M.values())


def mensuel(S, an):
    """[(mois, écart moyen, record précédent, année du record, rang, partiel)] ; un mois en cours est comparé aux mêmes jours des autres années."""
    d, T = max(S), []
    for m in range(1, 13):
        J = [j for j in S if j.year == an and j.month == m]
        if not J:
            continue
        fin = max(J).day
        partiel = (max(J) + dt.timedelta(1)).month == m
        E = {}
        for j, v in S.items():
            if j.month == m and j.year <= an and (not partiel or j.day <= fin):
                E.setdefault(j.year, []).append(v[1])
        E = {a: sum(z) / len(z) for a, z in E.items()}
        ar = max((a for a in E if a < an), key=E.get)
        T.append((m, E[an], E[ar], ar, 1 + sum(x > E[an] for x in E.values()), partiel))
    return T


def annuel(S, an):
    """(écart de l'année, record annuel précédent, son année, rang, partiel) ; le rang d'une année en cours compare les mêmes jours, le record porte sur l'année entière."""
    fin = max(j for j in S if j.year == an)
    E, P = {}, {}
    for j, v in S.items():
        if j.year <= an:
            E.setdefault(j.year, []).append(v[1])
            if (j.month, j.day) <= (fin.month, fin.day):
                P.setdefault(j.year, []).append(v[1])
    E, P = ({a: sum(z) / len(z) for a, z in d.items()} for d in (E, P))
    ar = max((a for a in E if a < an), key=E.get)
    return E[an], E[ar], ar, 1 + sum(x > P[an] for x in P.values()), fin != dt.date(an, 12, 31)


def table_mensuelle(S, fichier):
    Z = {}
    for j, v in S.items():
        Z.setdefault((j.year, j.month), []).append(v[1])
    with open(fichier, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["annee"] + MOIS] + [[a] + [f"{sum(Z[a, m]) / len(Z[a, m]):.3f}" if (a, m) in Z else "" for m in range(1, 13)]
                                                      for a in range(min(S).year, max(S).year + 1)])


def rubrique_mois(S, brut, court, titre_, zone, debut):
    """S : écarts à 1850-1900 pour l'air, à 1991-2020 pour les océans ; brut : toujours à 1991-2020."""
    d, md, M = max(S), [], {}
    for an in ([d.year, d.year - 1] if d.month == 1 else [d.year]):
        T = mensuel(S, an)
        fin = max(j for j in S if j.year == an)
        A = annuel(S, an)
        note = f"En cours, jusqu'au {fr(fin, False)}" if A[4] else ""
        pre = court == "air"
        ref = "l'ère préindustrielle (1850-1900)" if pre else "la normale 1991-2020"
        tracer_mois(T, an, f"{titre_} : anomalies mensuelles en {an}", f"Écart moyen de chaque mois{' et de l’année' if pre else ''} à {ref}, {zone}, records depuis {debut}", f"{court}_mois_{an}", nb, note,
                    f"Source : C3S/ECMWF, ERA5 (Climate Pulse), données jusqu'au {fr(fin)}", 1.5 if pre else None,
                    ("an", *A) if pre else None)
        md += [f"### Anomalies par mois en {an}", "", f"![Anomalies mensuelles {an}](images/{court}_mois_{an}.png)", "",
               f"| Mois | {'Écart à 1850-1900 | ' if pre else ''}Écart à 1991-2020 | Rang depuis {debut} | Record précédent |", "|---|---|---|---|" + ("---|" if pre else "")]
        md += [f"| {MOIS[m - 1].capitalize()}{f' (du 1er au {fin.day})' if p else ''} | **{nb(e, True)} °C** | {f'{nb(b[1], True)} °C | ' if pre else ''}{rang(k)} | {nb(x, True)} °C en {a} |" for (m, e, x, a, k, p), b in zip(T, mensuel(brut, an))] + [""]
        if pre:
            md[-1:] = [f"| **Année {an}**{f' (au {fr(fin, False)})' if A[4] else ''} | **{nb(A[0], True)} °C** | {nb(annuel(brut, an)[0], True)} °C | {rang(A[3])} | "
                       f"{nb(A[1], True)} °C en {A[2]} |", ""]
            md += ["Écart à 1850-1900 : estimation, avec les décalages mensuels de Copernicus, pour chaque jour, chaque mois et l'année. Un jour ou un mois au-dessus de 1,5 °C ne signifie pas que l'accord de Paris est dépassé : "
                   "son seuil porte sur une moyenne de long terme.", ""]
    return md


def main():
    md, tout, D = ["# Température de la planète", ""], [], decalages()
    os.makedirs("donnees", exist_ok=True)
    for nom, fichier, col, debut, court, titre_, zone in SERIES:
        brut = S = lire(fichier, col, debut)
        table_mensuelle(brut, f"donnees/{court}_anomalies_mensuelles.csv")
        pre = court == "air"
        if pre:  # l'air est comparé à l'ère préindustrielle, les océans à 1991-2020
            S = {j: (t, e + D[j.month, j.day], z) for j, (t, e, z) in brut.items()}
            table_mensuelle(S, "donnees/air_anomalies_mensuelles_preindustriel.csv")
        ref = "à l'ère préindustrielle (1850-1900)" if pre else "à la normale 1991-2020"
        colonne, ligne = ("Écart à 1850-1900", "Moyenne 1850-1900 (estimée)") if pre else ("Écart à la normale", "Normale 1991-2020")
        d = max(S)
        v, e, statut = S[d]
        r, rec, battus = etude(S, d)
        md += [f"## {nom} : {fr(d)}", "", f"**{nb(v)} °C**, soit **{nb(e, True)} °C** par rapport {ref}" + (f" et **{nb(brut[d][1], True)} °C** par rapport à la normale 1991-2020" if pre else "")
               + (" (valeur provisoire)" if statut != "FINAL" else "") + ".", "",
               f"C'est {rang(r) if r == 1 else 'le ' + rang(r)} des {fr(d, False)} depuis {debut}.", ""]
        if battus:
            md += [f"🔴 **Record {battus[0][0]}** : l'ancien était de {nb(battus[0][1][0])} °C, le {fr(battus[0][1][1])}.", ""]
        tracer(S, False, titre_ + " en {an}", f"Moyenne quotidienne {zone}, comparée aux années précédentes depuis {debut}", f"{court}_temperature", nb, fr, ligne)
        tracer(S, True, titre_ + (" en {an} : écart à l'ère préindustrielle" if pre else " en {an} : écart à la normale"), f"Écart quotidien à la moyenne {'1850-1900' if pre else '1991-2020'} du même jour, {zone}, depuis {debut}", f"{court}_ecart", nb, fr, ligne)
        md += [f"![{titre_}](images/{court}_temperature.png)", "", f"![{titre_} : écart {ref}](images/{court}_ecart.png)", ""]
        if pre:
            try:  # une panne des prévisions ne doit pas bloquer le reste de la page
                from simulation import rubrique
                md += rubrique(S, nb, fr, rang, MOIS)
            except Exception as x:
                print(f"::warning::Simulation non publiée : {x!r}")
        md += ["| Période | Température | " + colonne + " | " + ("Écart à 1991-2020 | " if pre else "") + "Rang depuis " + str(debut) + " |", "|---|---|---|---|" + ("---|" if pre else "")]
        for titre, deb in ((f"{MOIS[d.month - 1].capitalize()}, du 1er au {d.day}", d.replace(day=1)), (f"{d.year}, du 1er janvier au {fr(d, False)}", d.replace(month=1, day=1))):
            m, a, k = moyenne(S, d, deb)
            md.append(f"| {titre} | {nb(m)} °C | {nb(a, True)} °C | {f'{nb(moyenne(brut, d, deb)[1], True)} °C | ' if pre else ''}{rang(k)} |")
        md += ["", "| Record à battre | Valeur | Date |", "|---|---|---|"]
        md += [f"| {n.capitalize()} | {nb(m[0])} °C | {fr(m[1])} |" for n, m in rec] + [""]
        md += rubrique_mois(S, brut, court, titre_, zone, debut)
        B_ = []
        for k in range(30):
            j = d - dt.timedelta(k)
            b = etude(S, j)[2]
            if b:
                B_.append(f"| {fr(j)} | {nb(S[j][0])} °C | {b[0][0].capitalize()} | {nb(b[0][1][0])} °C, {fr(b[0][1][1])} |")
        md += [f"**Jours records sur les 30 derniers : {len(B_)}**" + (" (les 10 plus récents ci-dessous)" if len(B_) > 10 else ""), ""]
        if B_:
            md += ["| Jour | Valeur | Record | Ancien record |", "|---|---|---|---|"] + B_[:10] + [""]
        for j in sorted(S)[-400:]:
            tout.append([fichier, j, *brut[j][:2], f"{S[j][1]:.3f}" if pre else "", S[j][2]])
        print(nom, d, v, e, statut, "rang", r, "records 30 j", len(B_))
    md += ["---", "", "Source : Copernicus Climate Change Service (C3S)/ECMWF, ERA5, [Climate Pulse](https://pulse.climate.copernicus.eu/). "
           "Données disponibles avec environ deux jours de retard.", "", "**Réalisation : @MeteoPedagogie** <img src='logo/logo-meteo-pedagogie.png' alt='Logo Météo Pédagogie' height='28' align='absmiddle'>"]
    os.makedirs("donnees", exist_ok=True)
    with open("donnees/400_derniers_jours.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["serie", "date", "temperature", "ecart_1991_2020", "ecart_1850_1900", "statut"]] + tout)
    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
