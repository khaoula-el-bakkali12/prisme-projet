# Prisme

<img src="static/img/prisme.svg" alt="Logo Prisme" width="56" height="56">

*Galerie et recherche d'images par le contenu.*

Gestion d'une galerie de photos avec recherche par le contenu visuel.
Application Flask (pages HTML) + API REST Flask-RESTful + calcul local des
descripteurs de couleur et de texture.

## Installation

```bash
pip install -r requirements.txt
python app.py              # FLASK_DEBUG=1 python app.py pour le mode debug
```

L'application est disponible sur <http://127.0.0.1:5000>. La base SQLite et les
fichiers sont créés au premier lancement dans le dossier `instance/`
(`galerie.db`, `images/`, `thumbs/`).

Créer un compte depuis la page d'inscription, puis importer des images.

## Pages

| Adresse | Contenu | Accès |
| --- | --- | --- |
| `/` | accueil : présentation, bandeau d'images, méthode | public |
| `/services` | les six services et un aperçu de l'API | public |
| `/documentation` | installation, descripteurs, recherche, API, jeu de données | public |
| `/galerie` | catalogue interactif : grille, catalogue, visionneuse | connecté |
| `/image/<id>` | fiche : descripteurs et transformations | connecté |
| `/recherche` | recherche simple et retour de pertinence | connecté |
| `/connexion`, `/inscription` | comptes | public |

## Fonctionnalités

- **Compte** : inscription, connexion, déconnexion. Chaque compte ne voit que
  ses propres images et catégories.
- **Images** : envoi par sélection ou glisser-déposer (plusieurs fichiers d'un
  coup), téléchargement à l'unité ou par archive ZIP, suppression à l'unité ou
  par lot.
- **Catégories** : arborescence libre (sous-catégories), renommage, suppression.
  Supprimer une catégorie fait remonter ses images et sous-catégories d'un
  niveau. La liste des images est filtrée par catégorie et ses descendantes.
- **Transformations** : recadrage (en pourcentage), changement d'échelle,
  rotation, niveaux de gris, symétrie. Chaque transformation crée une nouvelle
  image, l'originale reste intacte.
- **Descripteurs** : calculés à l'import, affichés dans la fiche de l'image
  (palette, histogrammes, moments, matrice de co-occurrence, LBP).
- **Recherche** : recherche simple par image de référence, puis affinage par
  retour de pertinence.

## Descripteurs

| Bloc | Contenu | Distance |
| --- | --- | --- |
| `color_histogram` | histogramme RGB, 16 classes par canal (48 valeurs) | χ² |
| `color_moments` | moyenne, écart-type, asymétrie par canal (9 valeurs) | euclidienne |
| `dominant_colors` | palette k-means (5 couleurs) + signature 4×4×4 | χ² |
| `glcm` | contraste, corrélation, énergie, homogénéité, dissemblance × 4 directions (20 valeurs) | euclidienne |
| `lbp` | histogramme LBP uniforme 8 voisins (59 classes) | χ² |

Tous les blocs sont normalisés dans `[0, 1]` pour être combinés avec des poids
modifiables depuis la page de recherche (poids par défaut dans
`gallery/search.py`).

Les poids par défaut ont été réglés par mesure sur GHIM-10K : dix images de
chaque catégorie servent de requêtes (200 requêtes), et la précision@10 est la
part des dix images retournées qui appartiennent à la même catégorie que la
requête.

| Pondération | Précision@10 |
| --- | --- |
| texture privilégiée (retenue : 0,15 / 0,05 / 0,05 / 0,35 / 0,40) | 44,2 % |
| texture et couleur équilibrées | 37,6 % |
| couleur dominante | 37,5 % |
| couleur seule | 26,7 % |

Le calcul se fait avec numpy et Pillow, sans dépendance à OpenCV ou
scikit-image : `gallery/descriptors.py`.

## Retour de pertinence — Query Vector Modification

Après une première recherche, l'utilisateur marque les images pertinentes et,
s'il le souhaite, celles qui ne le sont pas. Le vecteur de requête est alors
modifié (formule de Rocchio), puis la recherche est relancée :

```
q' = (α·q + β·moyenne(P) − γ·moyenne(N)) / (α + β − γ)
```

avec `q` le vecteur courant, `P` l'ensemble des images pertinentes, `N` celui
des images non pertinentes, et `α = 1,0`, `β = 0,6`, `γ = 0,25`. La division par la somme des coefficients utilisés (β ou γ
seulement si le groupe correspondant est fourni) garde le vecteur à la même
échelle que les images de la base : sans elle, les blocs de moments et de
co-occurrence seraient multipliés par 1,35 à chaque tour. Le résultat est
ensuite ramené dans le domaine valide de chaque bloc : les histogrammes restent
positifs et de somme 1, les autres blocs restent dans `[0, 1]`.

Chaque tour réutilise le vecteur modifié du tour précédent (voir
`gallery/search.py` et `POST /api/search/feedback`). L'état de la recherche est
conservé côté serveur dans la table `search_sessions`.

Depuis la fiche d'une image, le bouton « Affiner avec le retour de
pertinence » ouvre la recherche avec cette image comme requête
(`/recherche?image=<id>`). Le sélecteur d'image de référence se filtre par
catégorie et par nom, avec pagination.

## Évaluation

```bash
python scripts/evaluate.py --email moi@exemple.fr --scope 25 --iterations 7
```

Reprend le protocole de l'article : pour chaque requête (10 par catégorie par
défaut), un utilisateur simulé juge les `scope` images retournées (pertinente
= même catégorie), le vecteur est modifié par QVM et la recherche relancée.
Le script écrit dans `evaluation/` la précision par itération et la
précision@n (CSV + graphiques SVG) et un résumé. `--no-negative` n'utilise
que les images pertinentes ; `--alpha`, `--beta`, `--gamma` changent les
coefficients. Le chapitre 5 du rapport reprend automatiquement ces résultats
à la génération suivante.

## Performances

L'index des descripteurs est gardé en mémoire et reconstruit dès que la galerie
change : environ 7 s pour 10 000 images au premier appel, puis 0,15 s, et 0,06 s
par classement.

## Jeu de données GHIM-10K

```bash
python scripts/import_dataset.py --email moi@exemple.fr --password motdepasse --limit 60
```

Le script télécharge le jeu avec `kagglehub` (clé Kaggle requise), crée une
catégorie par sous-dossier et importe les images en calculant leurs
descripteurs. `--limit` borne le nombre d'images par dossier, `--all` importe
tout. Les images déjà importées sont ignorées, l'import est donc reprenable.

Un dossier local quelconque peut aussi être importé :

```bash
python scripts/import_dataset.py --email moi@exemple.fr --path C:/photos --all
```

## API

Toutes les routes `/api/...` exigent une session ouverte.

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/api/categories` | arborescence et compteurs |
| POST | `/api/categories` | créer une catégorie (`name`, `parent_id`) |
| PATCH | `/api/categories/<id>` | renommer ou déplacer |
| DELETE | `/api/categories/<id>` | supprimer |
| GET | `/api/images` | liste (`category_id`, `recursive`, `q`, `sort`, `page`) |
| POST | `/api/images` | envoi multipart (`files`) |
| PATCH | `/api/images` | déplacer une sélection |
| DELETE | `/api/images` | supprimer une sélection |
| GET | `/api/images/<id>` | fiche |
| PATCH | `/api/images/<id>` | renommer, changer de catégorie |
| DELETE | `/api/images/<id>` | supprimer |
| GET | `/api/images/<id>/descriptors` | descripteurs (`?refresh=1` pour recalculer) |
| POST | `/api/descriptors` | calcul des descripteurs d'une ou plusieurs images : fichiers multipart (`files`, non ajoutés à la galerie) et/ou `ids` de la galerie ; `include_vectors`, `refresh` |
| GET | `/api/images/<id>/similar` | recherche simple depuis cette image |
| POST | `/api/images/<id>/transform` | créer une image transformée |
| GET | `/api/images/<id>/file` `/thumb` `/download` | fichiers |
| GET | `/api/images/archive?ids=1,2` | archive ZIP |
| POST | `/api/search` | recherche (`image_id` ou fichier, `weights`, `k`) |
| POST | `/api/search/feedback` | retour de pertinence (`session_id`, `relevant`, `irrelevant`) |

## Structure

```
app.py                   point d'entrée
gallery/
  __init__.py            fabrique d'application
  models.py              utilisateurs, catégories, images, descripteurs, sessions
  descriptors.py         calcul des descripteurs couleur et texture
  search.py              distances, index, modification du vecteur de requête
  services.py            stockage des fichiers et vignettes
  transforms.py          recadrage, échelle, rotation, gris, symétrie
  api.py                 ressources Flask-RESTful + envoi des fichiers
  auth.py, pages.py      connexion et pages HTML
templates/               gabarits Jinja
static/css, static/js    interface
scripts/import_dataset.py  import GHIM-10K ou dossier local
scripts/evaluate.py        précision par itération du retour de pertinence
tests/test_app.py        tests de l'API
rapport/                 générateur du rapport académique (PDF)
```

## Rapport

```bash
python rapport/generer.py
```

Produit `rapport/Rapport-Prisme.pdf` : page de garde, sommaire automatique,
sept chapitres, bibliographie et trois annexes (21 pages, signets PDF). Les
mentions de la page de garde (établissement, auteur, encadrant, filière,
année) se règlent dans le dictionnaire `CONFIG`, au début de
`rapport/outils.py`. Le texte des chapitres est réparti dans `rapport/ch2.py`
à `rapport/ch7.py`.

## Tests

```bash
python -m pytest -q
```
