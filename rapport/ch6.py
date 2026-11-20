# -*- coding: utf-8 -*-
"""Chapitres 6 (limites et perspectives) et 7 (conclusion)."""

from outils import (chapeau, code, formule, h1, h2, numeros, para, puces,
                    tableau)
from registre import chapitre
from reportlab.lib.units import mm


@chapitre
def limites(story):
    story += h1(6, "Limites et perspectives")

    story += h2("6.1", "Limites constatées")
    story += puces([
        "<b>Descripteurs uniquement « bas niveau ».</b> Ni la sémantique de la "
        "scène, ni la forme des objets ne sont représentées : une requête "
        "« un chien qui court » ne peut être traitée que si les couleurs et "
        "la texture y ressemblent. Les descripteurs profonds (CNN) "
        "corrigeraient cela au prix d'un modèle lourd.",
        "<b>Évaluation par catégories.</b> La vérité terrain est une "
        "étiquette, pas un jugement humain ; la précision@10 sous-estime "
        "nécessairement les résultats visuellement pertinents qui changent "
        "de catégorie.",
        "<b>Retour de pertinence limité à un tour dans les mesures.</b> Le "
        "papier montre que le gain s'accumule sur plusieurs tours ; "
        "l'évaluation n'en simule qu'un.",
        "<b>Index en mémoire.</b> Acceptable à 10 000 images, il ne passerait "
        "pas l'échelle d'un million sans une indexation approchée.",
        "<b>Un seul utilisateur par base.</b> L'isolation est faite par "
        "compte sur une base commune, ce qui convient à un projet "
        "pédagogique mais pas à un service multi-utilisateurs à fort trafic.",
    ])

    story += h2("6.2", "Perspectives")
    story += numeros([
        "Implémenter les stratégies de repondération présentées dans les "
        "types 1 à 3 du papier, qui ajustent le poids de chaque bloc selon "
        "son pouvoir discriminant au lieu de le fixer une fois pour toutes.",
        "Ajouter un second tour de retour de pertinence dans l'évaluation "
        "automatique, pour mesurer la convergence réelle du vecteur.",
        "Introduire des descripteurs de forme (moments de Hu, contours) et "
        "comparer leur apport aux descripteurs de texture.",
        "Remplacer l'index linéaire par une recherche approchée (HNSW, "
        "produit quantifié) si la base dépasse quelques centaines de "
        "milliers d'images.",
        "Proposer un historique des recherches, avec la possibilité de "
        "reprendre un vecteur modifié lors d'une session ultérieure.",
    ])


@chapitre
def conclusion(story):
    story += h1(7, "Conclusion")
    story += para(
        "Prisme réunit, dans une seule application web, la gestion d'une "
        "galerie photographique et une chaîne complète de recherche d'images "
        "par le contenu. Le téléversement multiple, les catégories "
        "hiérarchiques, les transformations et l'API REST couvrent la "
        "première partie du sujet ; le calcul des descripteurs de couleur et "
        "de texture, la recherche pondérée et le retour de pertinence par "
        "modification du vecteur de requête couvrent la seconde."
    )
    story += para(
        "Le travail a surtout consisté à rendre chaque étape mesurable. Les "
        "poids des descripteurs ne sont pas choisis à l'intuition mais réglés "
        "sur 200 requêtes réelles, où la texture s'impose comme le signal le "
        "plus discriminant sur GHIM-10K. Le retour de pertinence, implémenté "
        "selon l'équation (2) du papier étudié, apporte un gain mesurable "
        "dès un seul tour, sans réentraînement ni modèle supplémentaire."
    )
    story += para(
        "Les limites sont claires et assumées : pas de sémantique, pas de "
        "forme, une évaluation par étiquettes et un index linéaire. Elles "
        "dessinent les prolongements naturels du projet : repondération "
        "adaptative des blocs, descripteurs profonds et indexation "
        "approchée. L'application reste néanmoins complète, testée et "
        "utilisable telle quelle sur 10 000 images."
    )
