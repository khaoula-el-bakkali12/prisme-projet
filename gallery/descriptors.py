"""Descripteurs visuels : couleur et texture.

Chaque descripteur produit deux choses :
  - un vecteur numerique, normalise pour que la distance entre deux images
    reste dans [0, 1] (utile pour combiner les blocs avec des poids) ;
  - une representation lisible, affichee dans la fiche de l'image.

Couleur : histogramme RGB (16 classes par canal), moments (moyenne, ecart-type,
asymetrie) et couleurs dominantes (k-means + histogramme grossier 4x4x4).
Texture : matrice de co-occurrence des niveaux de gris (4 directions) et
histogramme des motifs binaires locaux (LBP 8 voisins, 59 classes uniformes).
"""
from datetime import datetime

import numpy as np
from PIL import Image as PILImage

HIST_BINS = 16
GLCM_LEVELS = 32
# (dy, dx) : 0°, 45°, 90°, 135°
GLCM_DIRECTIONS = [(0, 1), (1, -1), (1, 0), (1, 1)]
GLCM_LABELS = ["0°", "45°", "90°", "135°"]
GLCM_PROPS = ["contrast", "correlation", "energy", "homogeneity", "dissimilarity"]
LBP_BINS = 59  # 58 motifs uniformes + 1 classe pour les autres
DOMINANT_COUNT = 5
DOMINANT_LEVELS = 4  # quantification 4x4x4 pour le vecteur des couleurs dominantes
MAX_SIDE = 512  # les descripteurs sont calcules sur une version reduite


def _rgb_array(image):
    return np.asarray(image.convert("RGB"), dtype=np.uint8)


def _uniform_map():
    """Associe chacun des 256 codes LBP a une classe (0..58)."""
    mapping = np.zeros(256, dtype=np.int64)
    next_code = 0
    for code in range(256):
        bits = [(code >> i) & 1 for i in range(8)]
        transitions = sum(bits[i] != bits[(i + 1) % 8] for i in range(8))
        if transitions <= 2:
            mapping[code] = next_code
            next_code += 1
        else:
            mapping[code] = 58
    return mapping


UNIFORM_MAP = _uniform_map()


def color_histogram(rgb):
    """Histogramme de couleur RGB, 16 classes par canal (48 valeurs)."""
    channels = [
        np.histogram(rgb[..., i], bins=HIST_BINS, range=(0, 256))[0] for i in range(3)
    ]
    hist = np.concatenate(channels).astype(float)
    total = hist.sum()
    return hist / total if total else hist


def color_moments(rgb):
    """Moments de couleur : moyenne, ecart-type et asymetrie par canal."""
    pixels = rgb.reshape(-1, 3).astype(float) / 255.0
    mean = pixels.mean(axis=0)
    std = pixels.std(axis=0)
    skew = ((pixels - mean) ** 3).mean(axis=0) / (std**3 + 1e-9)
    skew = np.clip(skew, -2.0, 2.0) / 4.0 + 0.5  # ramene dans [0, 1]

    display = {
        "mean": {ch: round(float(mean[i] * 255), 1) for i, ch in enumerate("rgb")},
        "std": {ch: round(float(std[i] * 255), 1) for i, ch in enumerate("rgb")},
        "skewness": {ch: round(float(skew[i] * 4 - 2), 2) for i, ch in enumerate("rgb")},
    }
    return np.concatenate([mean, std, skew]), display


def _kmeans(pixels, k, rng, iterations=12):
    """k-means simple, initialisation k-means++ (graine fixe : resultat stable)."""
    centers = [pixels[rng.integers(len(pixels))]]
    for _ in range(k - 1):
        distances = np.min(
            ((pixels[:, None, :] - np.array(centers)[None, :, :]) ** 2).sum(axis=2),
            axis=1,
        )
        total = distances.sum()
        if total <= 0:
            break
        centers.append(pixels[rng.choice(len(pixels), p=distances / total)])
    centers = np.array(centers, dtype=float)

    for _ in range(iterations):
        labels = np.argmin(
            ((pixels[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2), axis=1
        )
        for index in range(len(centers)):
            mask = labels == index
            if mask.any():
                centers[index] = pixels[mask].mean(axis=0)

    labels = np.argmin(
        ((pixels[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2), axis=1
    )
    weights = np.bincount(labels, minlength=len(centers)) / float(len(pixels))
    order = np.argsort(-weights)
    return centers[order], weights[order]


def dominant_colors(image, count=DOMINANT_COUNT):
    """Couleurs dominantes + signature quantifiee utilisee pour la recherche."""
    small = image.convert("RGB").copy()
    small.thumbnail((96, 96), PILImage.LANCZOS)
    pixels = np.asarray(small, dtype=np.float32).reshape(-1, 3)

    rng = np.random.default_rng(0)
    if len(pixels) > 2500:
        pixels = pixels[rng.choice(len(pixels), 2500, replace=False)]
    if len(pixels) == 0:
        return [], np.zeros(DOMINANT_LEVELS**3)

    centers, weights = _kmeans(pixels, min(count, len(pixels)), rng)

    palette, signature = [], np.zeros(DOMINANT_LEVELS**3)
    step = 256 // DOMINANT_LEVELS
    for center, weight in zip(centers, weights):
        rgb = [int(round(min(255, max(0, value)))) for value in center]
        if weight <= 0.01:
            continue
        palette.append(
            {"rgb": rgb, "hex": "#%02x%02x%02x" % tuple(rgb), "weight": round(float(weight), 4)}
        )
        cell = tuple(min(DOMINANT_LEVELS - 1, value // step) for value in rgb)
        index = cell[0] * DOMINANT_LEVELS**2 + cell[1] * DOMINANT_LEVELS + cell[2]
        signature[index] += float(weight)

    total = signature.sum()
    if total:
        signature /= total
    return palette, signature


def _glcm(gray, levels, dy, dx):
    height, width = gray.shape
    pairs_a = gray[0 : height - dy, max(0, -dx) : width - max(0, dx)]
    pairs_b = gray[dy:height, max(0, dx) : width - max(0, -dx)]
    if pairs_a.size == 0 or pairs_b.size == 0:
        return np.zeros((levels, levels))

    flat = pairs_a.astype(np.int64) * levels + pairs_b.astype(np.int64)
    matrix = np.bincount(flat.ravel(), minlength=levels * levels).reshape(levels, levels)
    matrix = matrix + matrix.T  # matrice symetrique
    total = matrix.sum()
    return matrix / total if total else matrix


def _glcm_properties(matrix):
    levels = matrix.shape[0]
    indexes = np.arange(levels)
    i, j = np.meshgrid(indexes, indexes, indexing="ij")
    diff = i - j

    mean_i = float((i * matrix).sum())
    mean_j = float((j * matrix).sum())
    std_i = float(np.sqrt(((i - mean_i) ** 2 * matrix).sum()))
    std_j = float(np.sqrt(((j - mean_j) ** 2 * matrix).sum()))

    denominator = std_i * std_j
    correlation = float(((i - mean_i) * (j - mean_j) * matrix).sum() / denominator) if denominator > 1e-9 else 0.0

    return {
        "contrast": float((diff**2 * matrix).sum()),
        "dissimilarity": float((np.abs(diff) * matrix).sum()),
        "homogeneity": float((matrix / (1.0 + diff**2)).sum()),
        "energy": float(np.sqrt((matrix**2).sum())),
        "correlation": correlation,
    }


def glcm_features(gray):
    """Caracteristiques de texture issues de la matrice de co-occurrence."""
    quantized = np.floor(gray.astype(np.float32) / 256 * GLCM_LEVELS)
    quantized = np.clip(quantized, 0, GLCM_LEVELS - 1).astype(np.int64)

    raw = {prop: [] for prop in GLCM_PROPS}
    vector = []
    for prop in GLCM_PROPS:
        for dy, dx in GLCM_DIRECTIONS:
            value = _glcm_properties(_glcm(quantized, GLCM_LEVELS, dy, dx))[prop]
            raw[prop].append(round(value, 4))
            # normalisation : chaque propriete reste dans [0, 1]
            if prop == "contrast":
                vector.append(value / ((GLCM_LEVELS - 1) ** 2))
            elif prop == "dissimilarity":
                vector.append(value / (GLCM_LEVELS - 1))
            elif prop == "correlation":
                vector.append((value + 1.0) / 2.0)
            else:
                vector.append(value)

    raw["directions"] = GLCM_LABELS
    return raw, np.clip(np.array(vector, dtype=float), 0.0, 1.0)


def lbp_histogram(gray):
    """Histogramme LBP uniforme (8 voisins, 59 classes), normalise."""
    g = gray.astype(np.int16)
    center = g[1:-1, 1:-1]
    codes = np.zeros(center.shape, dtype=np.uint8)
    neighbours = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    height, width = g.shape
    for bit, (dy, dx) in enumerate(neighbours):
        shifted = g[1 + dy : height - 1 + dy, 1 + dx : width - 1 + dx]
        codes |= ((shifted >= center).astype(np.uint8) << bit)

    hist = np.bincount(UNIFORM_MAP[codes.ravel()], minlength=LBP_BINS).astype(float)
    total = hist.sum()
    return hist / total if total else hist


def compute_descriptors(image):
    """Calcule tous les descripteurs d'une image (PIL) et renvoie vecteurs + affichage."""
    rgb_image = image.convert("RGB")
    work = rgb_image.copy()
    work.thumbnail((MAX_SIDE, MAX_SIDE), PILImage.LANCZOS)

    rgb = _rgb_array(work)
    gray = np.asarray(work.convert("L"), dtype=np.uint8)

    hist = color_histogram(rgb)
    moments, moments_display = color_moments(rgb)
    palette, dominant_vector = dominant_colors(work)
    glcm_raw, glcm_vector = glcm_features(gray)
    lbp = lbp_histogram(gray)

    vectors = {
        "color_histogram": hist.tolist(),
        "color_moments": moments.tolist(),
        "dominant_colors": dominant_vector.tolist(),
        "glcm": glcm_vector.tolist(),
        "lbp": lbp.tolist(),
    }
    display = {
        "histogram": {
            channel: hist[index * HIST_BINS : (index + 1) * HIST_BINS].tolist()
            for index, channel in enumerate("rgb")
        },
        "histogram_bins": HIST_BINS,
        "moments": moments_display,
        "dominant": palette,
        "glcm": glcm_raw,
        "glcm_levels": GLCM_LEVELS,
        "lbp": {"bins": LBP_BINS, "histogram": lbp.tolist()},
        "image_size": [image.width, image.height],
        "analyzed_size": [work.width, work.height],
        "computed_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    return {"vectors": vectors, "display": display}


def block_lengths():
    """Longueur de chaque bloc de descripteurs (utile aux tests et a l'affichage)."""
    return {
        "color_histogram": 3 * HIST_BINS,
        "color_moments": 9,
        "dominant_colors": DOMINANT_LEVELS**3,
        "glcm": len(GLCM_PROPS) * len(GLCM_DIRECTIONS),
        "lbp": LBP_BINS,
    }
