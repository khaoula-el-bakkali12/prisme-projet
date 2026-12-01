# Module de recherche par le contenu (CBIR) : construit un index en memoire des
# descripteurs de chaque utilisateur, classe les images par distance ponderee
# et applique le retour de pertinence (modification du vecteur de requete).
"""Recherche d'images similaires.

Deux modes :
  - recherche simple : distance ponderee entre le vecteur de la requete et
    ceux de la base ;
  - recherche avec retour de pertinence : le vecteur de requete est modifie
    (Query Vector Modification / Rocchio) a partir des images designees
    comme pertinentes ou non pertinentes par l'utilisateur.

Les vecteurs de chaque bloc sont normalises dans [0, 1] : les distances sont
donc comparables entre elles, ce qui permet de ponderer les blocs.
"""
import json
import threading

import numpy as np
from sqlalchemy import func

from .extensions import db
from .models import Photo, PhotoFeature

# Liste ordonnee des blocs de descripteurs stockes pour chaque image.
BLOCKS = ["color_histogram", "color_moments", "dominant_colors", "glcm", "lbp"]
# Blocs de type histogramme (valeurs positives de somme 1) : compares avec la
# distance du chi-2 au lieu de la distance euclidienne.
HISTOGRAM_BLOCKS = {"color_histogram", "dominant_colors", "lbp"}

# Libelles affiches dans l'interface pour chaque bloc.
BLOCK_LABELS = {
    "color_histogram": "Histogramme de couleur",
    "color_moments": "Moments de couleur",
    "dominant_colors": "Couleurs dominantes",
    "glcm": "Texture (co-occurrence)",
    "lbp": "Texture (LBP)",
}

# Poids par defaut, choisis par mesure sur GHIM-10K (200 requetes, precision@10) :
# sur ces photos, la texture separe mieux les categories que la couleur.
DEFAULT_WEIGHTS = {
    "color_histogram": 0.15,
    "color_moments": 0.05,
    "dominant_colors": 0.05,
    "glcm": 0.35,
    "lbp": 0.40,
}

# Parametres de modification du vecteur de requete (cf. papier : Rocchio)
ALPHA = 1.0  # poids du vecteur courant
BETA = 0.6  # poids du centre des images pertinentes
GAMMA = 0.25  # poids du centre des images non pertinentes


# Valide les poids envoyes par le client : chaque bloc recoit une valeur
# bornee dans [0, 1], et un jeu de poids invalide ou tout a zero est remplace
# par les poids par defaut.
def sanitize_weights(weights):
    """Ramene les poids dans [0, 1] et retombe sur les valeurs par defaut si besoin."""
    if not isinstance(weights, dict):
        return dict(DEFAULT_WEIGHTS)
    cleaned = {}
    for block in BLOCKS:
        # un bloc absent ou une valeur non numerique prend son poids par defaut
        try:
            value = float(weights.get(block, DEFAULT_WEIGHTS[block]))
        except (TypeError, ValueError):
            value = DEFAULT_WEIGHTS[block]
        cleaned[block] = max(0.0, min(1.0, value))
    # tous les poids a zero rendraient la distance indefinie
    if sum(cleaned.values()) <= 0:
        return dict(DEFAULT_WEIGHTS)
    return cleaned


# Index garde en memoire : relire 10 000 vecteurs JSON a chaque recherche
# prendrait plusieurs secondes. L'index est reconstruit des que la base change.
_CACHE = {}  # cle (base, utilisateur) -> (signature, index)
_CACHE_LOCK = threading.Lock()  # protege le cache entre les threads du serveur
_CACHE_MAX_USERS = 8  # au-dela, le cache est vide pour limiter la memoire


# Cle du cache : l'URL de la base est incluse pour ne pas melanger les index
# de deux bases differentes (par exemple pendant les tests).
def _cache_key(user_id):
    return (str(db.engine.url), user_id)


# Calcule une signature de la galerie (nombre d'images, dernier id, derniere
# date d'ajout) : si elle change, l'index en cache est perime.
def _signature(user_id):
    """Empreinte bon marche de l'etat de la galerie (colonnes indexees)."""
    count, last_id, last_created = (
        db.session.query(
            func.count(Photo.id),
            func.max(Photo.id),
            func.max(Photo.created_at),
        )
        .filter(Photo.user_id == user_id)
        .one()
    )
    return (count, last_id, last_created)


# Retire du cache l'index d'un utilisateur pour forcer sa reconstruction.
def invalidate_index(user_id):
    """A appeler quand des descripteurs sont recalcules sans nouvelle image."""
    with _CACHE_LOCK:
        _CACHE.pop(_cache_key(user_id), None)


# Renvoie l'index d'un utilisateur : depuis le cache si la signature n'a pas
# change, sinon en le reconstruisant depuis la base.
def load_index(user_id):
    """Index des descripteurs d'un utilisateur, mis en cache."""
    key = _cache_key(user_id)
    signature = _signature(user_id)
    with _CACHE_LOCK:
        cached = _CACHE.get(key)
        if cached is not None and cached[0] == signature:
            return cached[1]

    # construction hors du verrou : elle peut etre longue et ne doit pas
    # bloquer les recherches des autres utilisateurs
    index = _build_index(user_id)
    with _CACHE_LOCK:
        # strategie d'eviction simple : on vide tout quand le cache est plein
        if len(_CACHE) >= _CACHE_MAX_USERS:
            _CACHE.clear()
        _CACHE[key] = (signature, index)
    return index


# Construit l'index : la liste des identifiants d'images et, pour chaque bloc,
# une matrice numpy (une ligne par image) prete pour un calcul vectorise.
def _build_index(user_id):
    """Charge les descripteurs de toutes les images d'un utilisateur."""
    rows = (
        db.session.query(Photo.id, PhotoFeature.vectors)
        .join(PhotoFeature, PhotoFeature.photo_id == Photo.id)
        .filter(Photo.user_id == user_id)
        .all()
    )
    parsed = [json.loads(vectors) for _, vectors in rows]
    # la ligne i de chaque matrice correspond a index["ids"][i]
    index = {"ids": [photo_id for photo_id, _ in rows], "blocks": {}}
    for block in BLOCKS:
        if parsed:
            index["blocks"][block] = np.array([item[block] for item in parsed], dtype=float)
        else:
            index["blocks"][block] = np.zeros((0, 0))  # galerie vide
    return index


# Distances entre le vecteur de requete et toutes les lignes de la matrice
# d'un bloc, toutes ramenees dans [0, 1] pour pouvoir etre ponderees.
def _block_distances(matrix, query, block):
    query = np.asarray(query, dtype=float)
    if matrix.size == 0:
        return np.zeros(0)
    if block in HISTOGRAM_BLOCKS:
        # distance du chi-2, ramenee dans [0, 1] (histogrammes normalises)
        return np.clip(0.5 * (((matrix - query) ** 2) / (matrix + query + 1e-9)).sum(axis=1), 0, 1)
    # autres blocs (valeurs dans [0, 1]) : distance euclidienne divisee par
    # sqrt(dimension), sa valeur maximale possible
    return np.clip(
        np.linalg.norm(matrix - query, axis=1) / np.sqrt(matrix.shape[1]), 0, 1
    )


# Recherche simple : combine les distances par bloc en une moyenne ponderee et
# renvoie les k images les plus proches (hors identifiants exclus).
def rank(index, query, weights=None, k=24, exclude=()):
    """Classe les images de l'index par distance croissante a la requete."""
    weights = sanitize_weights(weights)
    ids = index["ids"]
    if not ids:
        return []

    excluded = set(exclude or ())
    distances = np.zeros(len(ids))
    total_weight = 0.0
    for block in BLOCKS:
        weight = weights.get(block, 0.0)
        if weight <= 0:
            continue  # bloc desactive : inutile de calculer ses distances
        distances += weight * _block_distances(index["blocks"][block], query[block], block)
        total_weight += weight
    # normalisation : la distance finale reste dans [0, 1] quels que soient les poids
    if total_weight > 0:
        distances /= total_weight

    # parcours par distance croissante, en sautant les images exclues
    # (typiquement l'image requete elle-meme) jusqu'a obtenir k resultats
    order = np.argsort(distances)
    results = []
    for position in order:
        photo_id = ids[int(position)]
        if photo_id in excluded:
            continue
        results.append({"id": photo_id, "distance": float(distances[int(position)])})
        if len(results) >= k:
            break
    return results


# Retour de pertinence (Rocchio) : deplace le vecteur de requete vers le
# centre des images pertinentes et l'eloigne de celui des non pertinentes.
def modify_query(query, relevant, irrelevant, alpha=ALPHA, beta=BETA, gamma=GAMMA):
    """Query Vector Modification.

        q' = alpha * q + beta * moyenne(pertinentes) - gamma * moyenne(non pertinentes)

    Le resultat est divise par la somme des coefficients effectivement
    utilises (alpha + beta - gamma) : sans cela, les blocs non histogrammes
    (moments, co-occurrence) seraient multiplies par 1,35 a chaque tour et
    satureraient a 1, loin de toutes les images de la base. Il est ensuite
    ramene dans le domaine valide de chaque bloc : les histogrammes restent
    positifs et de somme 1, les autres blocs restent dans [0, 1].
    """
    # seuls les termes reellement presents comptent dans la normalisation
    norm = alpha + (beta if relevant else 0.0) - (gamma if irrelevant else 0.0)
    if norm <= 0:
        norm = 1.0  # securite si gamma est trop grand par rapport a alpha

    modified = {}
    for block, values in query.items():
        current = np.asarray(values, dtype=float)
        updated = alpha * current
        if relevant:
            updated = updated + beta * np.mean(
                [np.asarray(item[block], dtype=float) for item in relevant], axis=0
            )
        if irrelevant:
            updated = updated - gamma * np.mean(
                [np.asarray(item[block], dtype=float) for item in irrelevant], axis=0
            )

        # le terme negatif peut produire des valeurs < 0 : on les ramene a 0
        updated = np.clip(updated / norm, 0.0, None)
        if block in HISTOGRAM_BLOCKS:
            # renormalisation en somme 1 ; si tout est nul, on garde la requete courante
            total = updated.sum()
            updated = updated / total if total > 0 else current
        else:
            updated = np.clip(updated, 0.0, 1.0)
        modified[block] = updated
    return modified


# Charge les vecteurs des images designees lors du retour de pertinence ; le
# filtre sur user_id empeche d'utiliser les images d'un autre utilisateur.
def vectors_of(photo_ids, user_id):
    """Recupere les vecteurs de plusieurs images appartenant a l'utilisateur."""
    if not photo_ids:
        return []
    rows = (
        db.session.query(PhotoFeature.vectors)
        .join(Photo, Photo.id == PhotoFeature.photo_id)
        .filter(Photo.user_id == user_id, Photo.id.in_(photo_ids))
        .all()
    )
    return [json.loads(vectors) for (vectors,) in rows]
