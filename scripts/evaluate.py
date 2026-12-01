# Script d'evaluation hors ligne : simule un utilisateur qui juge les
# resultats selon la categorie, mesure la precision de la recherche au fil des
# iterations de retour de pertinence et ecrit les resultats (CSV, SVG, texte).
"""Evaluation de la recherche simple et du retour de pertinence (QVM).

Reprend le protocole de l'article « Reweighing Strategies for Relevance
Feedback in CBIR » : pour chaque requete, un utilisateur simule juge les
« scope » images retournees (pertinente = meme categorie que la requete,
non pertinente sinon), le vecteur de requete est modifie par Query Vector
Modification, puis la recherche est relancee. On mesure la precision a
chaque iteration (iteration 1 = recherche simple, sans retour).

    python scripts/evaluate.py --email moi@exemple.fr
    python scripts/evaluate.py --email moi@exemple.fr --queries 10 --scope 25 --iterations 7

Sorties (dossier --out, par defaut evaluation/) :
  - precision_iterations.csv / .svg : precision moyenne par iteration ;
  - precision_rang.csv / .svg       : precision@n (n = 1..scope) a la premiere
                                       et a la derniere iteration ;
  - resume.txt                       : parametres et tableau recapitulatif.

La verite terrain est la categorie de l'image (une categorie par dossier
avec scripts/import_dataset.py). Les images transformees (copies issues
d'une autre image) et les images non classees sont ignorees.
"""
import argparse
import csv
import os
import random
import sys

import numpy as np

# racine du projet ajoutee au chemin pour pouvoir importer le paquet gallery
# quand le script est lance directement
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from gallery import create_app  # noqa: E402
from gallery.extensions import db  # noqa: E402
from gallery.models import Photo, User  # noqa: E402
from gallery.search import (  # noqa: E402
    ALPHA,
    BETA,
    BLOCKS,
    DEFAULT_WEIGHTS,
    GAMMA,
    load_index,
    modify_query,
    rank,
)


# Extrait de l'index complet les seules images evaluables (classees, non
# transformees), en conservant l'alignement ids / lignes des matrices.
def sub_index(index, keep_ids):
    """Restreint l'index aux images retenues pour l'evaluation."""
    keep = set(keep_ids)
    rows = [position for position, photo_id in enumerate(index["ids"]) if photo_id in keep]
    return {
        "ids": [index["ids"][row] for row in rows],
        "blocks": {block: index["blocks"][block][rows] for block in BLOCKS},
    }


# Reconstitue le dictionnaire {bloc: vecteur} d'une image a partir de sa ligne.
def vector_at(index, row):
    return {block: index["blocks"][block][row] for block in BLOCKS}


# Execute une requete sur plusieurs iterations ; renvoie, pour chaque
# iteration, la liste de booleens « resultat pertinent ? » dans l'ordre du rang.
def run_query(index, rows, labels, query_id, args):
    """Simule une session de retour de pertinence ; renvoie les listes jugees."""
    query_label = labels[query_id]
    query = vector_at(index, rows[query_id])
    rounds = []
    for iteration in range(args.iterations):
        # l'image requete est exclue pour ne pas se trouver elle-meme
        results = rank(index, query, DEFAULT_WEIGHTS, k=args.scope, exclude={query_id})
        # utilisateur simule : pertinent = meme categorie que la requete
        hits = [labels[item["id"]] == query_label for item in results]
        rounds.append(hits)
        if iteration == args.iterations - 1:
            break  # derniere iteration : pas de retour a calculer

        # repartition des resultats juges en pertinents / non pertinents
        relevant = [vector_at(index, rows[item["id"]]) for item, hit in zip(results, hits) if hit]
        irrelevant = []
        if not args.no_negative:
            irrelevant = [
                vector_at(index, rows[item["id"]]) for item, hit in zip(results, hits) if not hit
            ]
        if not relevant and not irrelevant:
            # rien a apprendre : les tours suivants sont identiques
            rounds.extend([hits] * (args.iterations - 1 - iteration))
            break
        query = modify_query(query, relevant, irrelevant, args.alpha, args.beta, args.gamma)
    return rounds


# --------------------------------------------------------------------------- #
# graphiques SVG (aucune dependance supplementaire)
# --------------------------------------------------------------------------- #
COLORS = ["#2563eb", "#dc2626", "#059669", "#d97706"]  # une couleur par serie


# Ecrit un graphique en courbes au format SVG, genere a la main sous forme de
# texte ; series est une liste de couples (nom, valeurs alignees sur x_values).
def line_chart(path, title, x_label, y_label, x_values, series):
    width, height = 640, 400
    left, right, top, bottom = 64, 24, 48, 56  # marges autour de la zone de trace
    plot_w, plot_h = width - left - right, height - top - bottom

    # axe des ordonnees (en %) arrondi a la dizaine, avec une marge, borne a [0, 100]
    all_values = [value for _, values in series for value in values]
    y_min = max(0.0, np.floor(min(all_values) / 10) * 10 - 10)
    y_max = min(100.0, np.ceil(max(all_values) / 10) * 10 + 5)
    x_min, x_max = min(x_values), max(x_values)

    # conversion des coordonnees de donnees en pixels (axe y inverse en SVG)
    def sx(x):
        return left + (x - x_min) / ((x_max - x_min) or 1) * plot_w

    def sy(y):
        return top + plot_h - (y - y_min) / ((y_max - y_min) or 1) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width / 2}" y="26" text-anchor="middle" font-size="15" font-weight="bold">{title}</text>',
    ]
    # grille horizontale et graduations tous les 10 %
    for tick in np.arange(y_min, y_max + 0.1, 10):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{tick:.0f}</text>')
    # au plus une douzaine d'etiquettes sur l'axe x pour rester lisible
    step = max(1, len(x_values) // 12)
    for x in x_values[::step]:
        parts.append(f'<text x="{sx(x):.1f}" y="{top + plot_h + 18}" text-anchor="middle">{x}</text>')
    parts.append(
        f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#111827"/>'
    )
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#111827"/>')
    parts.append(f'<text x="{left + plot_w / 2}" y="{height - 14}" text-anchor="middle">{x_label}</text>')
    parts.append(
        f'<text x="18" y="{top + plot_h / 2}" text-anchor="middle" '
        f'transform="rotate(-90 18 {top + plot_h / 2})">{y_label}</text>'
    )

    # pour chaque serie : courbe, points et entree de legende
    for number, (name, values) in enumerate(series):
        color = COLORS[number % len(COLORS)]
        points = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(x_values, values))
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        for x, y in zip(x_values, values):
            parts.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3" fill="{color}"/>')
        legend_y = top + 14 + number * 18
        parts.append(
            f'<line x1="{left + plot_w - 170}" y1="{legend_y - 4}" x2="{left + plot_w - 150}" '
            f'y2="{legend_y - 4}" stroke="{color}" stroke-width="2"/>'
        )
        parts.append(f'<text x="{left + plot_w - 144}" y="{legend_y}">{name}</text>')

    parts.append("</svg>")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(parts))


# --------------------------------------------------------------------------- #
# Point d'entree : lit les options, selectionne les requetes, lance la
# simulation puis calcule et enregistre les mesures de precision.
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", required=True, help="compte dont la galerie est evaluee")
    parser.add_argument("--queries", type=int, default=10, help="requetes tirees par categorie (defaut 10)")
    parser.add_argument("--scope", type=int, default=25, help="images retournees par iteration (defaut 25)")
    parser.add_argument("--iterations", type=int, default=7, help="iterations, la 1re sans retour (defaut 7)")
    parser.add_argument("--alpha", type=float, default=ALPHA)
    parser.add_argument("--beta", type=float, default=BETA)
    parser.add_argument("--gamma", type=float, default=GAMMA)
    parser.add_argument("--no-negative", action="store_true", help="n'utiliser que les images pertinentes")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", default=os.path.join(BASE, "evaluation"))
    args = parser.parse_args()
    if args.iterations < 1 or args.scope < 1 or args.queries < 1:
        sys.exit("--iterations, --scope et --queries doivent etre positifs.")

    app = create_app()
    with app.app_context():
        user = User.query.filter_by(email=args.email.lower()).first()
        if user is None:
            sys.exit("Aucun compte avec cette adresse.")

        # verite terrain : images classees et originales (source_id nul)
        photos = (
            db.session.query(Photo.id, Photo.category_id)
            .filter(Photo.user_id == user.id, Photo.category_id.isnot(None), Photo.source_id.is_(None))
            .all()
        )
        labels = {photo_id: category_id for photo_id, category_id in photos}
        index = sub_index(load_index(user.id), labels)
        # correspondance id -> ligne de l'index ; les images sans descripteurs
        # (absentes de l'index) sont retirees des etiquettes
        rows = {photo_id: row for row, photo_id in enumerate(index["ids"])}
        labels = {photo_id: labels[photo_id] for photo_id in rows}

        # une categorie d'une seule image ne peut avoir aucun resultat pertinent
        by_category = {}
        for photo_id, category_id in labels.items():
            by_category.setdefault(category_id, []).append(photo_id)
        by_category = {key: ids for key, ids in by_category.items() if len(ids) >= 2}
        if not by_category:
            sys.exit("Il faut des images classees (au moins deux par categorie) avec descripteurs.")

        # tirage reproductible (graine fixe) de --queries requetes par categorie
        rng = random.Random(args.seed)
        queries = []
        for category_id in sorted(by_category):
            ids = sorted(by_category[category_id])
            queries.extend(rng.sample(ids, min(args.queries, len(ids))))

        print(
            f"{len(index['ids'])} images, {len(by_category)} categories, {len(queries)} requetes, "
            f"scope={args.scope}, {args.iterations} iterations"
        )
        all_rounds = []
        for number, query_id in enumerate(queries, 1):
            all_rounds.append(run_query(index, rows, labels, query_id, args))
            if number % 20 == 0 or number == len(queries):
                print(f"  {number}/{len(queries)} requetes")

    hits = np.array(all_rounds, dtype=float)  # requetes x iterations x scope
    # precision par iteration : part de resultats pertinents, moyennee sur les requetes
    precision_iter = hits.mean(axis=(0, 2)) * 100
    # precision@n : pertinents cumules parmi les n premiers, divises par n
    ranks = np.arange(1, hits.shape[2] + 1)
    precision_at_n = np.cumsum(hits, axis=2) / ranks * 100  # requetes x iterations x n
    first_curve = precision_at_n[:, 0, :].mean(axis=0)
    last_curve = precision_at_n[:, -1, :].mean(axis=0)

    # export des mesures en CSV
    os.makedirs(args.out, exist_ok=True)
    iterations = list(range(1, args.iterations + 1))
    with open(os.path.join(args.out, "precision_iterations.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["iteration", "precision_pourcent"])
        for iteration, value in zip(iterations, precision_iter):
            writer.writerow([iteration, round(float(value), 2)])
    with open(os.path.join(args.out, "precision_rang.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["n", "precision_iteration_1", f"precision_iteration_{args.iterations}"])
        for n, first, last in zip(ranks, first_curve, last_curve):
            writer.writerow([int(n), round(float(first), 2), round(float(last), 2)])

    # graphiques SVG correspondants
    line_chart(
        os.path.join(args.out, "precision_iterations.svg"),
        f"Précision moyenne par itération (scope = {args.scope})",
        "itération (1 = recherche simple)",
        "précision (%)",
        iterations,
        [("QVM", [float(value) for value in precision_iter])],
    )
    line_chart(
        os.path.join(args.out, "precision_rang.svg"),
        "Précision@n",
        "n (rang)",
        "précision (%)",
        [int(n) for n in ranks],
        [
            ("recherche simple", [float(value) for value in first_curve]),
            (f"QVM, itération {args.iterations}", [float(value) for value in last_curve]),
        ],
    )

    # resume texte : parametres utilises et tableau de precision par iteration
    lines = [
        "Evaluation - Query Vector Modification",
        f"images : {len(index['ids'])}, categories : {len(by_category)}, requetes : {len(queries)}",
        f"scope : {args.scope}, iterations : {args.iterations}",
        f"alpha = {args.alpha}, beta = {args.beta}, gamma = {args.gamma}"
        + (" (images non pertinentes ignorees)" if args.no_negative else ""),
        "poids des descripteurs : " + ", ".join(f"{k}={v}" for k, v in DEFAULT_WEIGHTS.items()),
        "",
        "iteration  precision (%)",
    ]
    lines += [f"{iteration:>9}  {value:6.1f}" for iteration, value in zip(iterations, precision_iter)]
    summary = "\n".join(lines)
    with open(os.path.join(args.out, "resume.txt"), "w", encoding="utf-8") as handle:
        handle.write(summary + "\n")
    print()
    print(summary)
    print(f"\nFichiers ecrits dans {args.out}")


if __name__ == "__main__":
    main()
