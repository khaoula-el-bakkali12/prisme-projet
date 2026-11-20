# -*- coding: utf-8 -*-
"""Chapitre 2 — Fondements théoriques de la recherche d'images par le contenu."""

from outils import (chapeau, code, formule, h1, h2, numeros, para, puces,
                    tableau)
from registre import chapitre
from reportlab.lib.units import mm


@chapitre
def fondements(story):
    story += h1(2, "Fondements théoriques")
    story += chapeau(
        "Ce chapitre pose les notions sur lesquelles repose l'application : "
        "principe général du CBIR, descripteurs de couleur et de texture, "
        "mesures de similarité, puis retour de pertinence par modification du "
        "vecteur de requête, tel que présenté dans le papier de Renuka Devi "
        "(2016) fourni avec le sujet."
    )

    story += h2("2.1", "Principe du CBIR")
    story += para(
        "Un système de recherche d'images par le contenu transforme chaque "
        "image en un vecteur de nombres — le descripteur — puis compare le "
        "vecteur de la requête à ceux de la base. Le schéma est toujours le "
        "même : extraction hors ligne des descripteurs de la base, extraction "
        "à la volée de celui de l'image requête, calcul des distances, tri "
        "croissant et retour des <i>k</i> images les plus proches. À ce "
        "schéma de base s'ajoute ici une boucle : l'utilisateur juge les "
        "résultats, et le vecteur de requête est corrigé avant un nouveau "
        "classement."
    )
    story += para(
        "Un descripteur utilisable doit réunir trois qualités parfois "
        "contradictoires : être <b>compact</b> pour que la comparaison reste "
        "rapide sur des milliers d'images ; être <b>discriminant</b>, c'est-à-"
        "dire séparer des images visuellement différentes ; être "
        "<b>invariant</b> aux variations qui ne changent pas le contenu "
        "perçu — translation, rotation légère, changement d'échelle. Aucun "
        "descripteur ne satisfait parfaitement ces trois exigences, d'où "
        "l'intérêt de combiner plusieurs points de vue."
    )

    story += h2("2.2", "Descripteurs de couleur")
    story += para(
        "La couleur est le descripteur le plus simple et le plus robuste aux "
        "transformations géométriques : un déplacement de l'image ne modifie "
        "pas la distribution de ses couleurs. Trois représentations "
        "complémentaires sont calculées."
    )
    story += puces([
        "<b>Histogramme global.</b> Chaque canal R, V, B est découpé en 16 "
        "intervalles, soit 48 valeurs. L'histogramme décrit la distribution "
        "des couleurs mais ignore leur position spatiale.",
        "<b>Moments statistiques.</b> Moyenne, écart-type et asymétrie de "
        "chaque canal, soit 9 valeurs. Ils résument la teinte moyenne, la "
        "dispersion et l'équilibre clair/obscur de l'image.",
        "<b>Couleurs dominantes.</b> Un k-moyennes en trois dimensions réduit "
        "les pixels à cinq couleurs représentatives, complétées par une "
        "signature spatiale 4 × 4 × 4 qui conserve une idée de la répartition "
        "des teintes dans le cadre.",
    ])
    story += para(
        "L'histogramme et la signature se comparent avec la distance du "
        "chi-deux, particulièrement adaptée aux distributions ; les moments "
        "se comparent avec la distance euclidienne."
    )
    story += formule(
        "d²(H₁, H₂) = ½ · Σ<sub>i</sub> (h₁(i) − h₂(i))² / (h₁(i) + h₂(i))",
        "Distance du chi-deux entre deux histogrammes normalisés.",
    )

    story += h2("2.3", "Descripteurs de texture")
    story += para(
        "La texture décrit l'organisation locale des intensités : un mur de "
        "briques, une pelouse et un ciel uniforme peuvent partager une "
        "couleur moyenne tout en étant très différents. Deux familles sont "
        "utilisées, toutes deux calculées sur l'image en niveaux de gris."
    )
    story += para(
        "<b>Matrice de co-occurrence (GLCM).</b> Pour une direction donnée et "
        "une distance de un pixel, on compte la fréquence des couples de "
        "niveaux de gris voisins. Quatre mesures classiques sont extraites de "
        "cette matrice, dans quatre directions (0°, 45°, 90°, 135°), soit "
        "vingt valeurs :"
    )
    story += formule(
        "Contraste = Σ (i − j)² P(i, j) &nbsp;·&nbsp; Énergie = Σ P(i, j)²<br/>"
        "Corrélation = Σ (i − μ<sub>i</sub>)(j − μ<sub>j</sub>) P(i, j) / "
        "(σ<sub>i</sub> σ<sub>j</sub>) &nbsp;·&nbsp; "
        "Homogénéité = Σ P(i, j) / (1 + |i − j|)",
        "Mesures de Haralick extraites de la matrice de co-occurrence.",
    )
    story += para(
        "<b>Motif binaire local (LBP).</b> Pour chaque pixel, on compare son "
        "intensité à celle de ses huit voisins sur un cercle de rayon un ; on "
        "obtient un code de huit bits. La variante « uniforme » regroupe les "
        "codes comportant au plus deux transitions 0/1 en 58 classes, "
        "auxquelles s'ajoutent les codes non uniformes regroupés en une "
        "classe : l'histogramme final compte 59 valeurs. Le LBP est robuste "
        "aux variations monotones d'éclairage et décrit finement les micro-"
        "structures."
    )

    story += h2("2.4", "Normalisation et combinaison des descripteurs")
    story += para(
        "Les blocs n'ont ni la même dimension ni la même échelle : une "
        "distance du chi-deux sur 48 valeurs n'est pas comparable à une "
        "distance euclidienne sur 20 valeurs. Deux précautions sont donc "
        "prises. D'abord, chaque distance est calculée séparément par bloc. "
        "Ensuite, chaque distance est ramenée dans l'intervalle [0, 1] par "
        "normalisation min-max sur l'ensemble des images de la base, puis "
        "pondérée. La similarité globale d'une image <i>x</i> à la requête "
        "<i>q</i> s'écrit alors :"
    )
    story += formule(
        "S(q, x) = Σ<sub>b</sub> w<sub>b</sub> · (1 − d̃<sub>b</sub>(q, x))",
        "Somme pondérée des similarités par bloc, avec Σ w<sub>b</sub> = 1.",
    )
    story += para(
        "Les poids <i>w<sub>b</sub></i> sont réglés expérimentalement au "
        "chapitre 5 : la texture s'est révélée plus discriminante que la "
        "couleur sur le jeu de données utilisé."
    )

    story += h2("2.5", "Retour de pertinence et modification du vecteur")
    story += para(
        "La recherche simple ne peut pas deviner l'intention de "
        "l'utilisateur : parmi les images retournées, certaines sont "
        "pertinentes, d'autres non. Le retour de pertinence exploite ce "
        "jugement pour déplacer la requête dans l'espace des descripteurs. La "
        "méthode retenue est la <b>modification du vecteur de requête</b>, "
        "une variante de la formule de Rocchio utilisée en recherche "
        "d'information."
    )
    story += para(
        "Le papier étudié note <i>X<sup>j</sup></i> le vecteur de requête au "
        "tour <i>j</i>, <i>R</i> l'ensemble des images jugées pertinentes et "
        "<i>N</i> celui des images jugées non pertinentes. Le vecteur du tour "
        "suivant s'obtient par :"
    )
    story += formule(
        "X<sup>j+1</sup> = α · X<sup>j</sup> + β · moy(R) − γ · moy(N)",
        "Équation (2) du papier : modification du vecteur de requête.",
    )
    story += para(
        "Les trois coefficients jouent des rôles distincts : α conserve la "
        "requête initiale et évite les dérives, β rapproche la requête du "
        "centre des images pertinentes, γ l'éloigne de celui des images "
        "rejetées. Les valeurs retenues, α = 1,0, β = 0,6 et γ = 0,25, sont "
        "celles du papier ; elles donnent plus de poids à l'attraction qu'à la "
        "répulsion, ce qui est prudent lorsque l'utilisateur ne signale que "
        "quelques images non pertinentes."
    )
    story += para(
        "Après modification, le vecteur doit rester dans le domaine valide de "
        "chaque bloc : les histogrammes sont ramenés à des valeurs positives "
        "de somme un, les autres blocs sont écrêtés dans [0, 1]. Chaque tour "
        "réutilise le vecteur du tour précédent, ce qui permet un affinage "
        "progressif sans réinitialiser la recherche."
    )
    story += tableau(
        ["Symbole", "Rôle", "Valeur retenue"],
        [
            ["X<sup>j</sup>", "vecteur de requête courant", "descripteur de l'image requête"],
            ["moy(R)", "centre des images pertinentes", "jugements de l'utilisateur"],
            ["moy(N)", "centre des images non pertinentes", "jugements de l'utilisateur"],
            ["α", "inertie de la requête", "1,0"],
            ["β", "attraction vers les pertinentes", "0,6"],
            ["γ", "répulsion des non pertinentes", "0,25"],
        ],
        [22 * mm, 78 * mm, 56 * mm],
        "Tableau 2.1 — Paramètres de la modification du vecteur de requête.",
    )

    story += h2("2.6", "Jeu de données GHIM-10K")
    story += para(
        "Les expériences utilisent GHIM-10K, un jeu de 10 000 photographies "
        "réparties en vingt catégories de 500 images : animaux, bâtiments, "
        "fleurs, paysages, plats, portraits, véhicules, etc. Chaque catégorie "
        "sert de vérité terrain : si la requête est une image de la catégorie "
        "« fleurs », les images retournées devraient majoritairement "
        "appartenir à cette catégorie. Cette convention permet de calculer "
        "automatiquement une précision, sans jugement humain, et donc de "
        "comparer objectivement plusieurs pondérations."
    )
