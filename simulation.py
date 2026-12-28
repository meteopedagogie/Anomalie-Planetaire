"""Simulation des 10 prochains jours et anomalie attendue en fin de mois.

Moyenne de quatre prévisions d'ECMWF (IFS, AIFS et leurs deux ensembles de 50 scénarios), chacune corrigée de son écart moyen avec ERA5 sur les 30 derniers jours vérifiés, échéance par échéance.
Les marges (2 écarts types) viennent des erreurs du même calcul refait sur toutes les anciennes prévisions de donnees/previsions.csv.
"""
import calendar
import csv
import datetime as dt
import os

import numpy as np

import ecmwf
from graphiques import tracer_fin_de_mois, tracer_simulation

UN = dt.timedelta(1)


class Archive:
    def __init__(self, P, S):
        self.P = {(dt.date.fromisoformat(d), m, j): v for (d, m, j), v in P.items()}
        self.S = S
        self.departs = sorted(d for d in {k[0] for k in self.P} if all((d, m, j) in self.P for m in ecmwf.MODELES for j in range(1, ecmwf.JOURS + 1)))
        self.err = {}
        for (r, m, j), v in self.P.items():
            q = r + (j - 1) * UN
            if q in S:
                self.err.setdefault((m, j), []).append((q, v - S[q][0]))

    def simule(self, r, fin):
        """{date: température} après « fin », avec les départs jusqu'à r et les seules erreurs déjà connues à cette date."""
        R, biais = {}, {}
        for q in [d for d in self.departs if r - 4 * UN <= d <= r]:  # les départs récents remplacent les anciens
            for j in range(1, ecmwf.JOURS + 1):
                v = []
                for m in ecmwf.MODELES:
                    if (m, j) not in biais:
                        e = [x for d, x in self.err.get((m, j), []) if fin - 30 * UN < d <= fin]
                        biais[m, j] = np.mean(e) if len(e) >= 4 else None
                    if (q, m, j) in self.P and biais[m, j] is not None:
                        v.append(self.P[q, m, j] - biais[m, j])
                if len(v) == len(ecmwf.MODELES) and q + (j - 1) * UN > fin:
                    R[q + (j - 1) * UN] = (float(np.mean(v)), j)
        return R

    def fin_de_mois(self, r, fin):
        """(année, mois, température moyenne attendue, jours simulés), dès que la simulation atteint la fin du mois ; sinon None."""
        a, m = (fin + UN).year, (fin + UN).month
        J = [dt.date(a, m, k) for k in range(1, calendar.monthrange(a, m)[1] + 1)]
        R = self.simule(r, fin)
        if any(j > fin and j not in R for j in J):
            return None
        return a, m, sum(self.S[j][0] if j <= fin else R[j][0] for j in J) / len(J), sum(j > fin for j in J)

    def epreuve(self, retard):
        """Erreurs passées : par échéance en jours, et sur la moyenne du mois selon le nombre de jours simulés."""
        E, M, der = {}, {}, max(self.S)
        for r in self.departs:
            fin = r - retard * UN
            if fin not in self.S or fin >= der:
                continue
            for d, (v, j) in self.simule(r, fin).items():
                if d in self.S:
                    E.setdefault((d - r).days, []).append(v - self.S[d][0])
            x = self.fin_de_mois(r, fin)
            if x and dt.date(x[0], x[1], calendar.monthrange(*x[:2])[1]) <= der:
                a, m, v, n = x
                vrai = np.mean([self.S[dt.date(a, m, k)][0] for k in range(1, calendar.monthrange(a, m)[1] + 1)])
                M.setdefault(n, []).append(v - vrai)
        return E, M


def ecart_type(x):
    return float(np.sqrt(np.mean(np.square(x))))


def rubrique(S, nb, fr, rang, MOIS):
    """S : {date: (température, écart à 1850-1900, statut)}. Renvoie les lignes de la page."""
    fin, auj = max(S), dt.datetime.now(dt.timezone.utc).date()
    P = ecmwf.completer([auj - k * UN for k in range(6)])
    A = Archive(P, S)
    r = max(A.departs)
    if (auj - r).days > 2:
        raise RuntimeError(f"prévisions trop anciennes : {r}")
    R = A.simule(r, fin)
    E, M = A.epreuve(max(1, (r - fin).days))
    dates = sorted(R)
    if dates != [fin + (k + 1) * UN for k in range(len(dates))]:
        raise RuntimeError("simulation incomplète")
    marge, m0 = {}, 0
    for d in dates:  # la marge ne diminue jamais avec l'échéance
        k = (d - r).days
        m0 = max(m0, 2 * ecart_type([x for q in (k - 1, k, k + 1) for x in E.get(q, [])]))
        marge[d] = m0
    normale = {(j.month, j.day): v[0] - v[1] for j, v in sorted(S.items())[-1500:]}
    N = lambda d: normale[d.month, d.day]
    rec = lambda d: max((v[0], j.year) for j, v in S.items() if (j.month, j.day) == (d.month, d.day) and j < d)
    X = [d for d in (fin - k * UN for k in range(30, -1, -1))]
    source = f"Source : C3S/ECMWF, ERA5 et prévisions ECMWF (IFS, AIFS et ensembles) du {fr(r)}"
    for ecart, titre, fichier in ((True, "Température mondiale : l'écart à l'ère préindustrielle, 10 jours à l'avance", "air_simulation_ecart"),
                                  (False, "Température mondiale de l'air : la simulation à 10 jours", "air_simulation_temperature")):
        b = (lambda d: N(d)) if ecart else (lambda d: 0)
        tracer_simulation([(d, S[d][0] - b(d)) for d in X], [(d, R[d][0] - b(d), marge[d]) for d in dates], [(d, rec(d)[0] - b(d)) for d in X + dates], ecart, titre,
                          ("Écart quotidien à la moyenne 1850-1900" if ecart else "Moyenne quotidienne à 2 mètres, monde entier") + f", simulation jusqu'au {fr(dates[-1])}", fichier, nb, fr, source)
    md = ["### Simulation des 10 prochains jours", "", "![Simulation de l'écart à 1850-1900](images/air_simulation_ecart.png)", "",
          "![Simulation de la température](images/air_simulation_temperature.png)", ""]
    x = A.fin_de_mois(r, fin)
    if x:
        a, m, v, n = x
        jm = calendar.monthrange(a, m)[1]
        nm = np.mean([N(dt.date(a, m, k)) for k in range(1, jm + 1)])
        e = v - nm
        z = next(z for z in (1, 2, 3, 4, 5) if len([1 for q in range(n - z, n + z + 1) for _ in M.get(q, [])]) >= 12 or z == 5)
        me = max(.02, 2 * ecart_type([y for q in range(n - z, n + z + 1) for y in M.get(q, [])]))
        H = {}
        for j, w in S.items():
            if j.month == m and j.year < a:
                H.setdefault(j.year, []).append(w[1])
        H = sorted(((float(np.mean(w)), y) for y, w in H.items()), reverse=True)
        k = 1 + sum(w > e for w, _ in H)
        prep = "d'" if MOIS[m - 1][0] in "ao" else "de "
        tracer_fin_de_mois(e, me, a, H[:5], f"{MOIS[m - 1].capitalize()} {a} : l'anomalie attendue en fin de mois",
                           f"Écart à 1850-1900, {jm - n} jours mesurés et {n} simulés, marge de ± {nb(me)} °C", nb, source)
        md += [f"### Fin {prep}{MOIS[m - 1]} {a} : ce que la simulation permet d'anticiper", "", "![Anomalie attendue en fin de mois](images/air_fin_de_mois.png)", "",
               f"**{nb(e, True)} °C** par rapport à 1850-1900 (± {nb(me)} °C), soit {nb(v)} °C : ce serait {rang(k) if k == 1 else 'le ' + rang(k)} des mois {prep}{MOIS[m - 1]} depuis {min(S).year}. "
               f"Record {'précédent' if k == 1 else 'actuel'} : {nb(H[0][0], True)} °C en {H[0][1]}. Calcul avec {jm - n} jours mesurés et {n} jours simulés.", ""]
        f, L = "donnees/projection_mois.csv", {}
        tete = ["date", "annee", "mois", "ecart_1850_1900", "marge", "temperature", "jours_simules"]
        if os.path.exists(f):
            with open(f, encoding="utf-8") as h:
                L = {q["date"]: [q[c] for c in tete] for q in csv.DictReader(h)}
        L[str(r)] = [r, a, m, f"{e:.3f}", f"{me:.3f}", f"{v:.3f}", n]
        with open(f, "w", newline="", encoding="utf-8") as h:
            csv.writer(h).writerows([tete] + [L[q] for q in sorted(L)])
        print("Fin de mois", a, m, round(e, 3), "+/-", round(me, 3), "rang", k, "record", H[0])
    md += ["| Jour | Température | Écart à 1850-1900 | Marge | Record à battre ce jour-là |", "|---|---|---|---|---|"]
    md += [f"| {fr(d)} | {nb(R[d][0])} °C | {'**' if R[d][0] > rec(d)[0] else ''}{nb(R[d][0] - N(d), True)} °C{'**' if R[d][0] > rec(d)[0] else ''} | ± {nb(marge[d])} °C | {nb(rec(d)[0])} °C en {rec(d)[1]} |" for d in dates]
    md += ["", f"En gras : au-dessus du record du jour. 102 simulations d'ECMWF du {fr(r)} : les modèles IFS et AIFS, et leurs ensembles de 50 scénarios chacun, corrigés de leur écart récent avec ERA5. "
           f"La marge vient des erreurs constatées sur {len(A.departs)} anciennes prévisions. Données ouvertes ECMWF, licence CC-BY 4.0.", ""]
    print("Simulation du", r, "ERA5 au", fin, {str(d)[5:]: (round(R[d][0], 2), round(marge[d], 2)) for d in dates})
    print("Erreur du mois selon les jours simulés", {n: (len(x), round(ecart_type(x), 3)) for n, x in sorted(M.items())})
    return md
