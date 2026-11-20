# -*- coding: utf-8 -*-
"""Chapitre 5 — Évaluation."""

from outils import (chapeau, code, formule, h1, h2, numeros, para, puces,
                    tableau)
from registre import chapitre
from reportlab.lib.units import mm


@chapitre
def evaluation(story):
    story += h1(5, "Résultats et évaluation")
    story += chapeau(
        "Les mesures qui suivent ont toutes été produites sur le jeu GHIM-10K "
        "réellement importé dans l'application, soit 10 000 images réparties "
        "en vingt catégories de 500."
    )

    story += h2("5.1", "Protocole")
    story += para(
        "La vérité terrain est la catégorie d'appartenance. Pour chaque "
        "catégorie, dix images tirées au hasard servent de requêtes, soit "
        "200 requêtes au total. On mesure la <b>précision@10</b> : la part "
        "des dix images retournées qui appartiennent à la même catégorie que "
        "la requête. Une recherche aléatoire donnerait environ 0,05 % "
        "(une image de la catégorie sur 10 000) ; un système parfait "
        "donnerait 100 %. La mesure est volontairement sévère : deux "
        "photographies de fleurs différentes peuvent être jugées similaires "
        "par un humain sans appartenir à la même catégorie."
    )

    story += h2("5.2", "Influence de la pondération")
    story += para(
        "Cinq blocs de descripteurs sont combinés. Plutôt que de fixer les "
        "poids à l'intuition, plusieurs réglages ont été comparés ; le "
        "tableau donne la précision@10 moyenne sur les 200 requêtes."
    )
    story += tableau(
        ["Pondération (histogramme / moments / dominantes / GLCM / LBP)",
         "Précision@10"],
        [
            ["texture privilégiée — 0,15 / 0,05 / 0,05 / 0,35 / 0,40 <b>(retenue)</b>",
             "44,2 %"],
            ["texture seule (GLCM et LBP)", "40,0 %"],
            ["équilibrée — 0,20 / 0,15 / 0,15 / 0,25 / 0,25", "37,6 %"],
            ["couleur dominante", "37,5 %"],
            ["couleur seule (histogramme et moments)", "26,7 %"],
        ],
        [122 * mm, 34 * mm],
        "Tableau 5.1 — Précision@10 selon la pondération des descripteurs.",
    )
    story += para(
        "Le résultat est net : sur GHIM-10K, la texture discrimine mieux que "
        "la couleur. Cela s'explique par la composition du jeu, où beaucoup "
        "de catégories se distinguent par la structure — bâtiments, "
        "véhicules, portraits — plutôt que par une teinte dominante, et où "
        "les images d'une même catégorie présentent des palettes très "
        "variées. La pondération retenue améliore la précision de près de "
        "7 points par rapport à une pondération équilibrée."
    )

    story += h2("5.3", "Apport du retour de pertinence")
    story += para(
        "Le retour de pertinence a été évalué en simulant un utilisateur "
        "cohérent : il juge pertinentes les cinq premières images retournées "
        "qui appartiennent réellement à la catégorie de la requête, et non "
        "pertinentes les autres. Un tour de modification du vecteur est "
        "ensuite appliqué, puis la recherche est relancée. Sur 167 "
        "simulations exploitables, la précision@10 passe de <b>51,6 %</b> à "
        "<b>54,7 %</b>."
    )
    story += tableau(
        ["Étape", "Précision@10"],
        [
            ["recherche simple, requêtes simulées", "51,6 %"],
            ["après un tour de retour de pertinence (QVM)", "54,7 %"],
        ],
        [122 * mm, 34 * mm],
        "Tableau 5.2 — Effet d'un tour de modification du vecteur de requête.",
    )
    story += para(
        "Le gain reste modéré, ce qui est attendu avec un seul tour et des "
        "jugements simulés ; le papier rapporte un passage de 42,6 % à "
        "52,8 % en sept tours dans un cadre comparable. L'intérêt de "
        "l'approche est surtout qu'elle ne demande aucun réentraînement : "
        "quelques clics suffisent à corriger la requête, et le vecteur "
        "corrigé reste interprétable comme un descripteur d'image."
    )

    story += h2("5.4", "Performances")
    story += tableau(
        ["Opération", "Mesure"],
        [
            ["poids des images et des vignettes", "356 Mo et 239 Mo"],
            ["premier classement (chargement de l'index)", "7,46 s"],
            ["classement suivant (index en mémoire)", "0,14 s"],
            ["calcul du classement seul", "0,06 s"],
            ["affichage d'une page de 48 vignettes", "0,14 s"],
        ],
        [96 * mm, 60 * mm],
        "Tableau 5.3 — Temps mesurés sur 10 000 images.",
    )
    story += para(
        "Le coût du premier appel est intégralement dû au chargement des "
        "vecteurs depuis SQLite ; la comparaison elle-même est négligeable. "
        "C'est ce qui justifie le choix d'un index en mémoire plutôt que "
        "d'une indexation inversée, inutile à cette échelle."
    )

    story += h2("5.5", "Tests automatisés")
    story += para(
        "Quinze tests couvrent l'API et les pages. Ils s'exécutent sur une "
        "base temporaire et vérifient, entre autres, l'inscription et la "
        "connexion, le refus d'accès sans session, l'envoi multiple, la "
        "création et la suppression de catégories, la suppression par lot, "
        "les cinq transformations, le calcul et la relecture des "
        "descripteurs, la recherche simple, un tour de retour de pertinence, "
        "et l'accessibilité des pages publiques."
    )
    story += code("""
$ python -m pytest -q
...............                                                          [100%]
15 passed in 16.19s
""")

    story += h2("5.6", "Discussion")
    story += para(
        "Les résultats confirment la démarche : des descripteurs simples, "
        "calculés sans bibliothèque spécialisée, suffisent à retrouver des "
        "images visuellement proches et à progresser avec un retour de "
        "pertinence. Ils rappellent aussi les limites d'une évaluation par "
        "catégories : la précision@10 mesure l'accord avec une étiquette, pas "
        "la satisfaction d'un utilisateur. Une image de la catégorie "
        "« paysages » peut être un excellent résultat pour une requête "
        "« montagne » sans que l'étiquette le dise, et inversement."
    )
