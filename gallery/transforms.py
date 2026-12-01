# Module des transformations d'image (recadrage, redimensionnement, rotation,
# niveaux de gris, symetrie) realisees avec Pillow a partir de parametres utilisateur.
"""Transformations appliquees aux images existantes.

Chaque operation renvoie une nouvelle image (l'original n'est pas modifie)
et un libelle court, utilise pour nommer la copie.
"""
from PIL import Image as PILImage


# Lit un parametre numerique, leve ValueError s'il est invalide, puis le borne
# dans [minimum, maximum] (les valeurs hors limites sont ramenees, pas refusees).
def _number(params, key, default, minimum, maximum):
    try:
        value = float(params.get(key, default))
    except (TypeError, ValueError):
        raise ValueError(f"valeur invalide pour « {key} »") from None
    if value != value:  # NaN
        raise ValueError(f"valeur invalide pour « {key} »")
    return max(minimum, min(maximum, value))


# Recadrage : x, y, width et height sont exprimes en pourcentage des dimensions.
def _crop(image, params):
    x = _number(params, "x", 0, 0, 99)
    y = _number(params, "y", 0, 0, 99)
    width_percent = _number(params, "width", 100, 1, 100)
    height_percent = _number(params, "height", 100, 1, 100)

    # Conversion en pixels ; le bord droit/bas est borne a la taille de l'image
    left = int(image.width * x / 100)
    top = int(image.height * y / 100)
    right = min(image.width, int(left + image.width * width_percent / 100))
    bottom = min(image.height, int(top + image.height * height_percent / 100))

    # Refus d'une zone de moins de 16 px de cote (inexploitable pour les descripteurs)
    if right - left < 16 or bottom - top < 16:
        raise ValueError("zone de recadrage trop petite")
    return image.crop((left, top, right, bottom))


# Redimensionnement proportionnel : echelle en % (10 a 400), 8 px minimum par cote.
def _resize(image, params):
    scale = _number(params, "scale", 100, 10, 400)
    width = max(8, int(round(image.width * scale / 100)))
    height = max(8, int(round(image.height * scale / 100)))
    return image.resize((width, height), PILImage.LANCZOS)


# Rotation d'un angle en degres ; expand=True agrandit le canevas pour ne rien couper.
def _rotate(image, params):
    angle = _number(params, "angle", 90, -360, 360)
    # Coins vides : transparents pour une image RGBA, blancs sinon
    background = (255, 255, 255, 0) if image.mode == "RGBA" else (255, 255, 255)
    # Pillow tourne dans le sens antihoraire : l'angle est inverse pour tourner en sens horaire
    return image.rotate(-angle, expand=True, resample=PILImage.BICUBIC, fillcolor=background)


# Niveaux de gris, reconvertis en RGB pour garder un format homogene (params ignores).
def _grayscale(image, params):
    return image.convert("L").convert("RGB")


# Symetrie miroir horizontale (gauche/droite) ou verticale (haut/bas).
def _flip(image, params):
    direction = (params.get("direction") or "horizontal").lower()
    if direction not in ("horizontal", "vertical"):
        raise ValueError("direction de symetrie inconnue")
    method = PILImage.FLIP_LEFT_RIGHT if direction == "horizontal" else PILImage.FLIP_TOP_BOTTOM
    return image.transpose(method)


# Registre des operations disponibles : nom -> (fonction, libelle ajoute au nom de la copie)
OPERATIONS = {
    "crop": (_crop, "recadrée"),
    "resize": (_resize, "redimensionnée"),
    "rotate": (_rotate, "pivotée"),
    "grayscale": (_grayscale, "en niveaux de gris"),
    "flip": (_flip, "symétrie"),
}


# Point d'entree public : recherche l'operation par son nom (insensible a la casse)
# et l'execute ; une operation inconnue leve ValueError.
def apply_operation(image, op, params=None):
    """Applique une transformation nommee et renvoie (image, libelle)."""
    operation = OPERATIONS.get((op or "").strip().lower())
    if operation is None:
        raise ValueError(f"transformation inconnue ({op})")
    function, label = operation
    return function(image, params or {}), label
