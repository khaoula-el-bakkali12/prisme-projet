# -*- coding: utf-8 -*-
"""Bibliographie et annexes."""

from outils import (chapeau, code, formule, h1, h2, numeros, para, puces,
                    tableau)
from registre import chapitre
from reportlab.lib.units import mm


@chapitre
def bibliographie(story):
    story += h1("", "Bibliographie")
    story += para(
        "[1] RENUKA DEVI S. M., « Reweighing Strategies for Relevance Feedback "
        "in CBIR », <i>International Journal of Advanced Research in Computer "
        "and Communication Engineering</i>, vol. 5, n° 3, 2016, p. 550-555."
    )
    story += para(
        "[2] ROCCHIO J. J., « Relevance Feedback in Information Retrieval », "
        "dans <i>The SMART Retrieval System: Experiments in Automatic Document "
        "Processing</i>, Prentice-Hall, 1971, p. 313-323."
    )
    story += para(
        "[3] HARALICK R. M., SHANMUGAM K., DINSTEIN I., « Textural Features "
        "for Image Classification », <i>IEEE Transactions on Systems, Man and "
        "Cybernetics</i>, vol. 3, n° 6, 1973, p. 610-621."
    )
    story += para(
        "[4] OJALA T., PIETIKÄINEN M., MÄENPÄÄ T., « Multiresolution "
        "Gray-Scale and Rotation Invariant Texture Classification with Local "
        "Binary Patterns », <i>IEEE Transactions on Pattern Analysis and "
        "Machine Intelligence</i>, vol. 24, n° 7, 2002, p. 971-987."
    )
    story += para(
        "[5] SMEULDERS A. W. M., WORRING M., SANTINI S., GUPTA A., JAIN R., "
        "« Content-Based Image Retrieval at the End of the Early Years », "
        "<i>IEEE Transactions on Pattern Analysis and Machine Intelligence</i>, "
        "vol. 22, n° 12, 2000, p. 1349-1380."
    )
    story += para(
        "[6] DATTA R., JOSHI D., LI J., WANG J. Z., « Image Retrieval: Ideas, "
        "Influences, and Trends of the New Age », <i>ACM Computing Surveys</i>, "
        "vol. 40, n° 2, 2008, p. 1-60."
    )
    story += para(
        "[7] GHIM-10K, jeu de données photographique en vingt catégories, "
        "diffusé sur Kaggle (<i>mcpython/ghim-10k</i>), 10 000 images."
    )
    story += para(
        "[8] Documentation officielle Flask, Flask-RESTful, Pillow et NumPy, "
        "consultée pendant le développement."
    )


@chapitre
def annexes(story):
    story += h1("", "Annexes")

    story += h2("Annexe A", "Routes de l'API")
    story += para(
        "Toutes les routes <i>/api/…</i> exigent une session ouverte et "
        "renvoient du JSON."
    )
    story += tableau(
        ["Méthode et route", "Rôle"],
        [
            ["GET /api/categories", "arborescence et compteurs"],
            ["POST /api/categories", "créer une catégorie (nom, parent)"],
            ["PATCH /api/categories/&lt;id&gt;", "renommer ou déplacer"],
            ["DELETE /api/categories/&lt;id&gt;", "supprimer, contenu remonté d'un niveau"],
            ["GET /api/images", "liste filtrée (catégorie, recherche, tri, page)"],
            ["POST /api/images", "envoi multipart de un ou plusieurs fichiers"],
            ["PATCH /api/images", "déplacer une sélection"],
            ["DELETE /api/images", "supprimer une sélection"],
            ["GET /api/images/&lt;id&gt;", "fiche complète"],
            ["PATCH /api/images/&lt;id&gt;", "renommer ou changer de catégorie"],
            ["DELETE /api/images/&lt;id&gt;", "supprimer une image"],
            ["GET /api/images/&lt;id&gt;/descriptors", "descripteurs (?refresh=1 pour recalculer)"],
            ["GET /api/images/&lt;id&gt;/similar", "recherche simple depuis cette image"],
            ["POST /api/images/&lt;id&gt;/transform", "créer une image transformée"],
            ["GET /api/images/&lt;id&gt;/file", "fichier original"],
            ["GET /api/images/&lt;id&gt;/thumb", "vignette 400 × 300"],
            ["GET /api/images/&lt;id&gt;/download", "téléchargement nommé"],
            ["GET /api/images/archive?ids=…", "archive ZIP d'une sélection"],
            ["POST /api/search", "recherche (image de la base ou fichier, poids, k)"],
            ["POST /api/search/feedback", "retour de pertinence (session, pertinents, non pertinents)"],
        ],
        [86 * mm, 70 * mm],
        "Tableau A.1 — Interface de programmation de l'application.",
    )

    story += h2("Annexe B", "Installation et commandes")
    story += code("""
# installation et lancement
pip install -r requirements.txt
python app.py                       # http://127.0.0.1:5000

# import du jeu de données (dossier local ou téléchargement Kaggle)
python scripts/import_dataset.py --email moi@exemple.fr --path C:/GHIM-10K --all
python scripts/import_dataset.py --email moi@exemple.fr --limit 60

# tests
python -m pytest -q

# rapport
python rapport/generer.py           # produit rapport/Rapport-Prisme.pdf
""")

    story += h2("Annexe C", "Correspondance entre le code et le sujet")
    story += tableau(
        ["Exigence du sujet", "Fichier principal"],
        [
            ["téléversement, téléchargement, suppression", "gallery/api.py, gallery/services.py"],
            ["catégories hiérarchiques", "gallery/models.py, gallery/api.py"],
            ["transformations d'images", "gallery/transforms.py"],
            ["descripteurs de couleur", "gallery/descriptors.py"],
            ["descripteurs de texture (GLCM, LBP)", "gallery/descriptors.py"],
            ["API Flask-RESTful", "gallery/api.py"],
            ["recherche simple", "gallery/search.py"],
            ["retour de pertinence (QVM)", "gallery/search.py"],
            ["pages accueil, services, documentation", "gallery/pages.py, templates/"],
            ["tests", "tests/test_app.py"],
        ],
        [74 * mm, 82 * mm],
        "Tableau C.1 — Localisation des fonctionnalités dans le code.",
    )
