# -*- coding: utf-8 -*-
"""Chapitre 3 — Conception de l'application."""

from outils import (chapeau, code, formule, h1, h2, numeros, para, puces,
                    tableau)
from registre import chapitre
from reportlab.lib.units import mm


@chapitre
def conception(story):
    story += h1(3, "Conception de l'application")
    story += chapeau(
        "Ce chapitre décrit les besoins retenus, l'architecture en couches, le "
        "modèle de données et les choix techniques qui structurent le code."
    )

    story += h2("3.1", "Besoins fonctionnels")
    story += para(
        "Les exigences du sujet ont été découpées en tâches vérifiables, "
        "chacune donnant lieu à un test automatisé ou à une vérification "
        "manuelle. Le tableau ci-dessous met en regard l'exigence et la "
        "réponse apportée."
    )
    story += tableau(
        ["Exigence", "Réponse apportée dans l'application"],
        [
            ["Téléverser une ou plusieurs images",
             "envoi multiple par sélection ou glisser-déposer, un fichier = une fiche"],
            ["Télécharger, supprimer",
             "téléchargement à l'unité, archive ZIP d'une sélection, suppression unitaire ou par lot"],
            ["Hiérarchie de catégories",
             "arborescence libre, déplacement, renommage, compteurs récursifs"],
            ["Créer de nouvelles images par transformation",
             "recadrage, changement d'échelle, rotation, niveaux de gris, symétrie ; chaque transformation crée une image"],
            ["API REST Flask / Flask-RESTful",
             "ressources <i>catégories</i>, <i>images</i>, <i>descripteurs</i>, <i>recherche</i>"],
            ["Descripteurs de couleur",
             "histogramme 48 valeurs, moments 9 valeurs, dominantes k-moyennes"],
            ["Descripteurs de texture",
             "GLCM 20 valeurs (4 mesures × 4 directions), LBP uniforme 59 classes"],
            ["Recherche simple",
             "image requête déposée ou choisie dans la galerie, classement pondéré"],
            ["Recherche avec retour de pertinence",
             "sélection des images pertinentes et non pertinentes, QVM, tours successifs"],
        ],
        [62 * mm, 94 * mm],
        "Tableau 3.1 — Couverture des exigences du sujet.",
    )

    story += h2("3.2", "Architecture en couches")
    story += para(
        "L'application suit une séparation stricte entre la présentation, "
        "l'interface de programmation et les traitements. Les pages HTML ne "
        "calculent aucun descripteur : elles appellent l'API, qui appelle les "
        "services. Ce choix rend chaque couche testable isolément et permet "
        "de remplacer l'interface sans toucher aux algorithmes."
    )
    story += puces([
        "<b>Présentation</b> — gabarits Jinja (accueil, services, "
        "documentation, galerie, fiche image, recherche) et scripts "
        "JavaScript qui consomment l'API en JSON.",
        "<b>API REST</b> — ressources Flask-RESTful : catégories, images, "
        "descripteurs, transformations, recherche et retour de pertinence. "
        "Toutes les routes exigent une session ouverte.",
        "<b>Services</b> — quatre modules sans dépendance à Flask : "
        "<i>descriptors</i> (calcul des vecteurs), <i>search</i> (distances, "
        "index, QVM), <i>transforms</i> (opérations d'image), "
        "<i>services</i> (stockage, vignettes, noms de fichiers).",
        "<b>Persistance</b> — base SQLite pour les métadonnées et "
        "descripteurs, système de fichiers pour les originaux et les "
        "vignettes.",
    ])
    story += code("""
  Navigateur
  ├── pages Jinja  ......... accueil, services, documentation
  ├── galerie / recherche .. fetch JSON
  │
  ▼
  Flask  ──►  API Flask-RESTful  ──►  services
                                     ├── descriptors.py  (couleur, texture)
                                     ├── search.py       (index, QVM)
                                     ├── transforms.py   (5 opérations)
                                     └── services.py     (fichiers)
                                            │
                                            ▼
                              SQLite (métadonnées) + fichiers
""")

    story += h2("3.3", "Modèle de données")
    story += para(
        "Cinq tables suffisent. Les descripteurs sont stockés sous forme de "
        "texte JSON : cela évite de figer le schéma lorsqu'on ajoute un bloc "
        "de descripteurs, et le coût de lecture reste négligeable puisque "
        "l'index de recherche est chargé une fois en mémoire."
    )
    story += tableau(
        ["Table", "Rôle", "Colonnes principales"],
        [
            ["users", "comptes", "courriel, nom, empreinte du mot de passe"],
            ["categories", "arborescence", "nom, parent_id (auto-référence)"],
            ["images", "fiches", "nom, fichier, vignette, catégorie, dimensions, poids"],
            ["descriptors", "vecteurs", "image_id, contenu JSON, date de calcul"],
            ["search_sessions", "état des recherches", "utilisateur, vecteur courant, tour, historique"],
        ],
        [30 * mm, 44 * mm, 82 * mm],
        "Tableau 3.2 — Tables de la base SQLite.",
    )

    story += h2("3.4", "Organisation du code")
    story += code("""
app.py                  point d'entrée (serveur de développement)
gallery/
  __init__.py           fabrique d'application, configuration
  models.py             utilisateurs, catégories, images, descripteurs
  descriptors.py        couleur et texture, calcul pur numpy
  search.py             distances, index mémoire, QVM
  transforms.py         recadrage, échelle, rotation, gris, symétrie
  services.py           stockage des fichiers et des vignettes
  api.py                ressources Flask-RESTful
  auth.py, pages.py     connexion et pages HTML
templates/              gabarits Jinja
static/css, static/js   interface (grille, catalogue, visionneuse)
scripts/import_dataset.py  import GHIM-10K ou dossier local
tests/test_app.py       tests de l'API et des pages
""")
    story += para(
        "Les sous-dossiers engendrés à l'exécution (<i>instance</i> avec la "
        "base et les images, <i>__pycache__</i>, <i>.pytest_cache</i>) ne "
        "font pas partie du dossier rendu : ils se recréent au premier "
        "lancement, et l'import du jeu de données est rejouable par le script "
        "fourni."
    )

    story += h2("3.5", "Choix techniques")
    story += puces([
        "<b>Pas d'OpenCV ni de scikit-image.</b> Les descripteurs sont "
        "calculés avec numpy et Pillow uniquement : le code reste lisible, "
        "s'installe sans binaire externe et illustre réellement les "
        "algorithmes plutôt que d'appeler une fonction opaque.",
        "<b>SQLite.</b> Aucun serveur de base à installer ; le fichier "
        "unique suffit pour 10 000 images et rend la sauvegarde triviale.",
        "<b>Index en mémoire.</b> Les 10 000 vecteurs sont chargés une fois "
        "(environ 7 s à froid) puis réutilisés ; ce coût serait inacceptable "
        "à chaque requête.",
        "<b>JavaScript sans framework.</b> La galerie, le catalogue et la "
        "visionneuse tiennent en quelques centaines de lignes, sans étape de "
        "compilation ni dépendance front-end.",
    ])
