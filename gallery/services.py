# Couche de services de la galerie : validation et lecture des images recues,
# ecriture sur disque (original + miniature), calcul des descripteurs et
# suppression propre d'une image et de ses references.
"""Operations sur les fichiers images : ouverture, stockage, suppression."""
import io
import json
import os
import uuid

from flask import current_app
from PIL import Image as PILImage, ImageOps

from .descriptors import compute_descriptors
from .extensions import db
from .models import Photo, PhotoFeature, SearchSession, utcnow

# extensions de fichiers acceptees a l'import
SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
# garde-fou : evite d'ouvrir des images decompressees demesurees
MAX_PIXELS = 45_000_000


# Ouvre et valide une image (format, taille minimale/maximale) puis la
# normalise ; toute erreur est convertie en ValueError avec un message lisible.
def load_image(stream, filename=""):
    """Ouvre un fichier recu et le normalise (orientation EXIF, mode couleur)."""
    # sans nom de fichier, on laisse Pillow decider si le contenu est lisible
    extension = os.path.splitext(filename or "")[1].lower()
    if extension and extension not in SUPPORTED:
        raise ValueError(f"format non pris en charge ({extension})")

    try:
        image = PILImage.open(stream)
        image.load()  # force le decodage : un fichier tronque leve ici
    except Exception as exc:  # noqa: BLE001 - message utilisateur unique
        raise ValueError("fichier image illisible") from exc

    if image.width * image.height > MAX_PIXELS:
        raise ValueError("image trop grande")
    if image.width < 8 or image.height < 8:
        raise ValueError("image trop petite")

    # applique la rotation indiquee par l'EXIF (photos prises en portrait)
    image = ImageOps.exif_transpose(image)
    # les modes pouvant porter de la transparence passent en RGBA, les autres en RGB
    if image.mode in ("RGBA", "LA", "P"):
        return image.convert("RGBA")
    return image.convert("RGB")


# Indique si l'image contient de vrais pixels transparents : un canal alpha
# presque entierement opaque (minimum >= 250) est considere comme opaque.
def _has_transparency(image):
    if image.mode != "RGBA":
        return False
    return image.getchannel("A").getextrema()[0] < 250


# Cree une miniature JPEG (560 px maximum, proportions conservees).
def _save_thumbnail(image, destination):
    thumb = image.copy()
    thumb.thumbnail((560, 560), PILImage.LANCZOS)
    # le JPEG ne gere pas la transparence : on compose sur un fond blanc
    if thumb.mode == "RGBA":
        background = PILImage.new("RGB", thumb.size, (255, 255, 255))
        background.paste(thumb, mask=thumb.split()[-1])
        thumb = background
    thumb.convert("RGB").save(destination, "JPEG", quality=84, optimize=True)


# Persiste une nouvelle image : fichier original, miniature, fiche Photo et
# descripteurs. Le commit est laisse a l'appelant (import par lots possible).
def store_photo(user, image, name, category_id=None, source=None, origin=None):
    """Enregistre une image sur disque, calcule ses descripteurs et cree la fiche."""
    # nom de fichier aleatoire : evite les collisions et ne revele pas le nom d'origine
    stem = uuid.uuid4().hex
    # PNG seulement si la transparence doit etre conservee, JPEG sinon (plus leger)
    transparent = _has_transparency(image)
    extension = ".png" if transparent else ".jpg"
    filename = stem + extension
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)

    if transparent:
        image.save(path, "PNG", optimize=True)
        content_type = "image/png"
    else:
        image.convert("RGB").save(path, "JPEG", quality=92, optimize=True)
        content_type = "image/jpeg"

    thumb_name = stem + "_t.jpg"
    _save_thumbnail(image, os.path.join(current_app.config["THUMB_FOLDER"], thumb_name))

    descriptors = compute_descriptors(image)
    photo = Photo(
        user_id=user.id,
        category_id=category_id,
        name=(name or "Sans titre").strip()[:200],
        filename=filename,
        thumb=thumb_name,
        width=image.width,
        height=image.height,
        size=os.path.getsize(path),
        content_type=content_type,
        source_id=source.id if source else None,
        origin=origin,
    )
    db.session.add(photo)
    db.session.flush()  # l'identifiant est necessaire pour la table des descripteurs
    db.session.add(
        PhotoFeature(
            photo_id=photo.id,
            vectors=json.dumps(descriptors["vectors"]),
            display=json.dumps(descriptors["display"]),
        )
    )
    return photo


# Recharge une image deja stockee en repassant par load_image (memes controles).
def open_photo(photo):
    """Relit une image stockee depuis le disque."""
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], photo.filename)
    with open(path, "rb") as handle:
        return load_image(io.BytesIO(handle.read()), photo.filename)


# (Re)calcule les descripteurs d'une image et cree ou met a jour la ligne
# PhotoFeature correspondante (sans commit).
def compute_and_store_features(photo, image=None):
    # l'image peut etre fournie si elle est deja en memoire, sinon on la relit
    if image is None:
        image = open_photo(photo)
    data = compute_descriptors(image)

    feature = db.session.get(PhotoFeature, photo.id)
    if feature is None:  # premiere analyse de cette image
        feature = PhotoFeature(photo_id=photo.id)
        db.session.add(feature)
    feature.vectors = json.dumps(data["vectors"])
    feature.display = json.dumps(data["display"])
    feature.updated_at = utcnow()
    return feature


# Calcul paresseux : les descripteurs ne sont calcules (et enregistres) que
# s'ils manquent.
def ensure_features(photo):
    """Renvoie les descripteurs de l'image, en les calculant si besoin."""
    feature = db.session.get(PhotoFeature, photo.id)
    if feature is None:
        feature = compute_and_store_features(photo)
        db.session.commit()
    return feature


# Supprime une image : fichiers sur disque, references depuis d'autres lignes,
# descripteurs puis fiche (le commit est laisse a l'appelant).
def delete_photo(photo):
    """Supprime la fiche, ses descripteurs et les fichiers associes."""
    # suppression de l'original puis de la miniature
    for config_key, value in (
        ("UPLOAD_FOLDER", photo.filename),
        ("THUMB_FOLDER", photo.thumb),
    ):
        if not value:
            continue
        path = os.path.join(current_app.config[config_key], value)
        try:
            os.remove(path)
        except OSError:
            pass  # fichier deja absent : la fiche doit quand meme partir

    # les copies transformees et les recherches ne pointent plus vers l'image
    Photo.query.filter_by(source_id=photo.id).update({"source_id": None}, synchronize_session=False)
    SearchSession.query.filter_by(query_photo_id=photo.id).update(
        {"query_photo_id": None}, synchronize_session=False
    )

    if photo.feature is not None:
        db.session.delete(photo.feature)
    db.session.delete(photo)
