"""Deux graphiques par série : températures de l'année et écarts à la normale, comparés à toutes les années précédentes."""
import datetime as dt
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from signature import signer as signer_logo

for q in ("Regular", "Bold"):
    fm.fontManager.addfont(f"polices/Inter-{q}.otf")
plt.rcParams["font.family"] = "Inter"
ENCRE, GRIS, ROUGE = "#1b2733", "#5b6773", "#d5301f"
AUTRES = ("#1f5fa8", "#e08a00")
MOIS = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()
DEBUTS = [dt.date(2024, m, 1).timetuple().tm_yday for m in range(1, 13)]


def signer(fig, source):
    fig.text(.98, .047, source, fontsize=14.5, fontweight="bold", color=ENCRE, ha="right")
    signer_logo(fig, .98, .017, "Réalisation : @MeteoPedagogie", fontsize=14.5, fontweight="bold", color=ENCRE, ha="right")


def x(d):
    return dt.date(2024, d.month, d.day).timetuple().tm_yday


def tracer(S, ecart, titre, sous_titre, fichier, nb, date_fr, reference):
    dernier = max(S)
    an, k = dernier.year, 1 if ecart else 0
    annees = range(min(S).year, an)
    moy = {a: sum(S[j][0] for j in S if j.year == a) for a in annees}
    nbj = {a: sum(1 for j in S if j.year == a) for a in annees}
    chaudes = sorted(annees, key=lambda a: -moy[a] / nbj[a])[:2]
    L = {a: [] for a in [*annees, an]}
    for j in sorted(S):
        L[j.year].append((x(j), S[j][k]))
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.065, .125, .915, .665])
    for n, a in enumerate(a for a in annees if a not in chaudes):
        ax.plot(*zip(*L[a]), color="#c3cad1", lw=.7, zorder=1, label=f"{min(S).year}-{an - 1}, chaque année" if n == 0 else None)
    if ecart:
        ax.axhline(0, color=ENCRE, lw=1.8, ls=(0, (5, 3)), zorder=3, label=reference)
    else:
        N = {}
        for j in sorted(S)[-731:]:
            N[x(j)] = S[j][0] - S[j][1]
        ax.plot(*zip(*sorted(N.items())), color=ENCRE, lw=1.8, ls=(0, (5, 3)), zorder=3, label=reference)
    for a, c in zip(sorted(chaudes, reverse=True), AUTRES):
        ax.plot(*zip(*L[a]), color=c, lw=2, zorder=4, label=str(a))
    ax.plot(*zip(*L[an]), color=ROUGE, lw=3.6, zorder=6, label=str(an), solid_capstyle="round")
    X, Y = L[an][-1]
    ax.plot([X], [Y], "o", ms=12, color=ROUGE, mec="white", mew=2, zorder=7)
    ax.annotate(f"{date_fr(dernier, False)}\n{nb(Y, bool(ecart))} °C", (X, Y), xytext=(14, 0), textcoords="offset points", va="center",
                fontsize=17, fontweight="bold", color=ENCRE, linespacing=1.3, zorder=8, bbox=dict(fc="white", ec="none", alpha=.85, pad=2))
    ax.set_xlim(1, 408)
    ax.set_xticks(DEBUTS + [367], [])
    ax.set_xticks([d + 15 for d in DEBUTS], MOIS, minor=True, fontsize=16, color=GRIS)
    ax.tick_params(axis="x", which="both", length=0, pad=8)
    ax.tick_params(axis="y", length=0, labelsize=16, labelcolor=GRIS, pad=8)
    pas = ax.get_yticks()
    dec = 1 if abs(pas[1] - pas[0]) < .95 else 0
    ax.yaxis.set_major_formatter(lambda v, _: (f"{v:+.{dec}f}" if ecart and abs(v) > 1e-9 else f"{abs(v) if abs(v) < 1e-9 else v:.{dec}f}").replace(".", ",").replace("-", "−") + " °C")
    ax.grid(axis="y", color="#e6eaee", lw=1)
    ax.set_axisbelow(True)
    for c in ("top", "right", "left"):
        ax.spines[c].set_visible(False)
    ax.spines["bottom"].set_color("#c3cad1")
    fig.text(.02, .935, titre.format(an=an), fontsize=31, fontweight="bold", color=ENCRE)
    fig.text(.02, .89, sous_titre, fontsize=18, color=GRIS)
    h, l = ax.get_legend_handles_labels()
    ordre = sorted(range(len(l)), key=lambda i: (l[i] != str(an), not l[i].isdigit(), l[i] != reference, l[i]))
    leg = fig.legend([h[i] for i in ordre], [l[i] for i in ordre], loc="upper left", bbox_to_anchor=(.012, .872), ncols=5, frameon=False,
                     fontsize=16, labelcolor=ENCRE, handlelength=1.8, columnspacing=1.8)
    for q in leg.get_lines():
        q.set_linewidth(max(q.get_linewidth(), 2))
    signer(fig, f"Source : C3S/ECMWF, ERA5 (Climate Pulse), données jusqu'au {date_fr(dernier)}")
    os.makedirs("images", exist_ok=True)
    fig.savefig(f"images/{fichier}.png")
    plt.close(fig)


def tracer_mois(T, an, titre, sous_titre, fichier, nb, note, source, seuil=None, annee=None):
    """T : [(mois 1-12, écart, record précédent, année du record, rang, partiel)] ; annee : la même chose pour l'année entière, tracée à part à droite"""
    ANNEE = 13.6
    if annee:
        T = [*T, (ANNEE, *annee[1:])]
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([.065, .125, .915, .665])
    haut = max(max(t[1], t[2]) for t in T)
    bas = min(0, min(min(t[1], t[2]) for t in T))
    for m, e, r, ar, rang, partiel in T:
        ax.bar(m, e, width=.72, color="#f0a79f" if partiel else ROUGE, zorder=2)
        ax.plot([m - .4, m + .4], [r, r], color=ENCRE, lw=3, zorder=4, solid_capstyle="butt")
        # année du record : au-dessus du trait, ou juste dessous et dans la barre quand il est battu
        battu = e > r > haut * .2
        ax.text(m, r - haut * .02 if battu else max(e, r, 0) + haut * .02, f"{ar}\n{nb(r, True)}" if m == ANNEE else str(ar), ha="center", va="top" if battu else "bottom",
                fontsize=17.5 if m == ANNEE else 14, fontweight="bold" if m == ANNEE else "normal", linespacing=1.25,
                color="white" if battu and not partiel else ENCRE if battu or m == ANNEE else GRIS, zorder=5)
        dedans = e > haut * .2
        ax.text(m, haut * .03 if dedans else max(e, r, 0) + haut * .08, nb(e, True), ha="center", va="bottom", fontsize=17.5 if annee else 19, fontweight="bold",
                color="white" if dedans and not partiel else ENCRE, zorder=5)
    ax.axhline(0, color=ENCRE, lw=1.5, zorder=3)
    if seuil:
        ax.axhline(seuil, color=AUTRES[0], lw=2.5, ls=(0, (4, 2.5)), zorder=3)
    ax.set_xlim(.4, ANNEE + .6 if annee else 12.6)
    ax.set_ylim(bas * 1.15, haut * 1.12)
    ax.set_xticks([*range(1, 13), *([ANNEE] if annee else [])], [*MOIS, *([f"Année {an}"] if annee else [])], fontsize=17, color=GRIS)
    if annee:
        ax.get_xticklabels()[-1].set(fontweight="bold", color=ENCRE)
    ax.tick_params(length=0, pad=8)
    ax.tick_params(axis="y", labelsize=16, labelcolor=GRIS)
    ax.yaxis.set_major_formatter(lambda v, _: ("0" if abs(v) < 1e-9 else f"{v:+.1f}").replace(".", ",").replace("-", "−") + " °C")
    ax.grid(axis="y", color="#e6eaee", lw=1)
    ax.set_axisbelow(True)
    for c in ("top", "right", "left", "bottom"):
        ax.spines[c].set_visible(False)
    fig.text(.02, .935, titre, fontsize=31, fontweight="bold", color=ENCRE)
    fig.text(.02, .89, sous_titre, fontsize=18, color=GRIS)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    h = [Patch(color=ROUGE, label=str(an))] + ([Patch(color="#f0a79f", label=note)] if note else []) + [Line2D([], [], color=ENCRE, lw=3, label=f"Record avant {an}, avec son année")]
    if seuil:
        h.append(Line2D([], [], color=AUTRES[0], lw=2.5, ls=(0, (4, 2.5)), label=f"{seuil:.1f} °C".replace(".", ",")))
    fig.legend(handles=h, loc="upper left", bbox_to_anchor=(.012, .872), ncols=4, frameon=False, fontsize=16, labelcolor=ENCRE, handlelength=1.6, columnspacing=1.8)
    signer(fig, source)
    os.makedirs("images", exist_ok=True)
    fig.savefig(f"images/{fichier}.png")
    plt.close(fig)


def _cadre(titre, sous_titre, source, gauche=.065):
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([gauche, .125, .98 - gauche, .665])
    for c in ("top", "right", "left"):
        ax.spines[c].set_visible(False)
    ax.spines["bottom"].set_color("#c3cad1")
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=8, labelsize=16, labelcolor=GRIS)
    fig.text(.02, .935, titre, fontsize=31, fontweight="bold", color=ENCRE)
    fig.text(.02, .89, sous_titre, fontsize=18, color=GRIS)
    signer(fig, source)
    return fig, ax


def _degres(dec, signe):
    return lambda v, _: ("0" if signe and abs(v) < 1e-9 else f"{v:{'+' if signe else ''}.{dec}f}").replace(".", ",").replace("-", "−") + " °C"


def tracer_simulation(obs, sim, record, ecart, titre, sous_titre, fichier, nb, date_fr, source):
    """obs : [(date, valeur)] ; sim : [(date, valeur, marge)] ; record : [(date, valeur)]"""
    fig, ax = _cadre(titre, sous_titre, source)
    ax.plot(*zip(*record), color=AUTRES[0], lw=2, zorder=3, label="Record précédent de chaque jour")
    D, V = [obs[-1][0]] + [s[0] for s in sim], [obs[-1][1]] + [s[1] for s in sim]
    G = [0] + [s[2] for s in sim]
    ax.fill_between(D, [v - g for v, g in zip(V, G)], [v + g for v, g in zip(V, G)], color=ROUGE, alpha=.16, lw=0, zorder=2, label="Marge d'erreur")
    ax.plot(D, V, color=ROUGE, lw=3.2, ls=(0, (2.2, 1.2)), zorder=5, label="Simulation")
    ax.plot(*zip(*obs), color=ROUGE, lw=3.6, zorder=6, label="Mesuré", solid_capstyle="round")
    ax.plot(*obs[-1], "o", ms=12, color=ROUGE, mec="white", mew=2, zorder=7)
    ax.annotate(f"{date_fr(obs[-1][0], False)}\n{nb(obs[-1][1], ecart)} °C", obs[-1], xytext=(-6, 22), textcoords="offset points", ha="right", va="bottom",
                fontsize=17, fontweight="bold", color=ENCRE, linespacing=1.3, zorder=8)
    ax.annotate(f"{date_fr(sim[-1][0], False)}\n{nb(sim[-1][1], ecart)} °C", (sim[-1][0], sim[-1][1]), xytext=(12, 0), textcoords="offset points", va="center",
                fontsize=17, fontweight="bold", color=ENCRE, linespacing=1.3, zorder=8)
    ax.set_xlim(obs[0][0], sim[-1][0] + dt.timedelta(5))
    T = [d for d, *_ in obs + sim if d.day in (1, 10, 20)]
    ax.set_xticks(T, [date_fr(d, False) for d in T])
    bas, haut = ax.get_ylim()
    ax.set_ylim(bas, haut + (haut - bas) * .08)
    pas = ax.get_yticks()
    ax.yaxis.set_major_formatter(_degres(1 if abs(round((pas[1] - pas[0]) * 10) - (pas[1] - pas[0]) * 10) < 1e-6 else 2, ecart))
    ax.grid(axis="y", color="#e6eaee", lw=1)
    h, l = ax.get_legend_handles_labels()
    o = [l.index(q) for q in ("Mesuré", "Simulation", "Marge d'erreur", "Record précédent de chaque jour")]
    fig.legend([h[i] for i in o], [l[i] for i in o], loc="upper left", bbox_to_anchor=(.012, .872), ncols=4, frameon=False, fontsize=16, labelcolor=ENCRE, handlelength=2.2, columnspacing=1.8)
    fig.savefig(f"images/{fichier}.png")
    plt.close(fig)


def tracer_fin_de_mois(e, marge, an, passe, titre, sous_titre, nb, source):
    """e : écart attendu ; passe : [(écart, année)] les plus chauds"""
    fig, ax = _cadre(titre, sous_titre, source, .17)
    L = sorted([(v, str(a), False) for v, a in passe] + [(e, f"{an} (attendu)", True)])
    for i, (v, n, est) in enumerate(L):
        c = ROUGE if est else "#7d8894"
        if est:
            ax.plot([v - marge, v + marge], [i, i], color=c, lw=18, alpha=.25, solid_capstyle="butt")
        ax.plot(v, i, "o", ms=20 if est else 15, color=c, mec="white", mew=2, zorder=5)
        ax.annotate(f"{nb(v, True)} °C", (v, i), xytext=(0, 17), textcoords="offset points", ha="center", fontsize=22 if est else 17, fontweight="bold",
                    color=c if est else ENCRE, bbox=dict(fc="white", ec="none", pad=1.5), zorder=4)
    bas, haut = min(L[0][0], e - marge), max(L[-1][0], e + marge)
    ax.set_xlim(bas - .06, haut + .06)
    ax.set_ylim(-.6, len(L) - .3)
    pas = ax.get_xticks()
    ax.xaxis.set_major_formatter(_degres(1 if abs(round((pas[1] - pas[0]) * 10) - (pas[1] - pas[0]) * 10) < 1e-6 else 2, True))
    ax.grid(axis="x", color="#e6eaee", lw=1)
    ax.set_yticks(range(len(L)), [n for _, n, _ in L])
    for q, (_, _, est) in zip(ax.get_yticklabels(), L):
        q.set(fontsize=18, color=ROUGE if est else ENCRE, fontweight="bold" if est else "normal")
    fig.savefig("images/air_fin_de_mois.png")
    plt.close(fig)
