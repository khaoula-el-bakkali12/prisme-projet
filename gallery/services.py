"""Operations sur les fichiers images : ouverture, stockage, suppression."""
import io
import json
import os
import uuid
from datetime import datetime

from flask import current_app
from PIL import Image as PILImage, ImageOps

from .descriptors import compute_descriptors
from .extensions import db
from .models import Photo, PhotoFeature

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
# garde-fou : evite d'ouvrir des images decompressees demesurees
MAX_PIXELS = 45_000_000


def load_image(stream, filename=""):
    """Ouvre un fichier recu et le normalise (orientation EXIF, mode couleur)."""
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

    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "P"):
        return image.convert("RGBA")
    return image.convert("RGB")


def _has_transparency(image):
    if image.mode != "RGBA":
        return False
    return image.getchannel("A").getextrema()[0] < 250


def _save_thumbnail(image, destination):
    thumb = image.copy()
    thumb.thumbnail((560, 560), PILImage.LANCZOS)
    if thumb.mode == "RGBA":
        background = PILImage.new("RGB", thumb.size, (255, 255, 255))
        background.paste(thumb, mask=thumb.split()[-1])
        thumb = background
    thumb.convert("RGB").save(destination, "JPEG", quality=84, optimize=True)


def store_photo(user, image, name, category_id=None, source=None, origin=None):
    """Enregistre une image sur disque, calcule ses descripteurs et cree la fiche."""
    stem = uuid.uuid4().hex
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


def open_photo(photo):
    """Relit une image stockee depuis le disque."""
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], photo.filename)
    with open(path, "rb") as handle:
        return load_image(io.BytesIO(handle.read()), photo.filename)


def compute_and_store_features(photo, image=None):
    if image is None:
        image = open_photo(photo)
    data = compute_descriptors(image)

    feature = db.session.get(PhotoFeature, photo.id)
    if feature is None:
        feature = PhotoFeature(photo_id=photo.id)
        db.session.add(feature)
    feature.vectors = json.dumps(data["vectors"])
    feature.display = json.dumps(data["display"])
    feature.updated_at = datetime.utcnow()
    return feature


def ensure_features(photo):
    """Renvoie les descripteurs de l'image, en les calculant si besoin."""
    feature = db.session.get(PhotoFeature, photo.id)
    if feature is None:
        feature = compute_and_store_features(photo)
        db.session.commit()
    return feature


def delete_photo(photo):
    """Supprime la fiche, ses descripteurs et les fichiers associes."""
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

    if photo.feature is not None:
        db.session.delete(photo.feature)
    db.session.delete(photo)
