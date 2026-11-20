"""API REST de la galerie, ecrite avec Flask-RESTful.

Toutes les routes sont protegees : l'utilisateur est identifie par sa session
et ne voit que ses propres images et categories.

    GET    /api/categories                 arborescence + compteurs
    POST   /api/categories                 creer une categorie
    PATCH  /api/categories/<id>            renommer / deplacer
    DELETE /api/categories/<id>            supprimer (les images remontent)

    GET    /api/images                     liste (filtre categorie, tri, page)
    POST   /api/images                     envoi d'une ou plusieurs images
    PATCH  /api/images                     deplacer une selection
    DELETE /api/images                     supprimer une selection
    GET    /api/images/<id>                fiche
    PATCH  /api/images/<id>                renommer / ranger
    DELETE /api/images/<id>                supprimer
    GET    /api/images/<id>/descriptors    descripteurs calcules
    GET    /api/images/<id>/similar        images proches (recherche simple)
    POST   /api/images/<id>/transform      nouvelle image transformee
    GET    /api/images/<id>/file           fichier (affichage)
    GET    /api/images/<id>/thumb          vignette
    GET    /api/images/<id>/download       telechargement
    GET    /api/images/archive?ids=1,2,3   archive zip

    POST   /api/search                     recherche simple
    POST   /api/search/feedback            retour de pertinence (Rocchio)
"""
import io
import json
import os
import zipfile

from flask import (
    Blueprint,
    current_app,
    abort as http_abort,
    request,
    send_file,
    session as http_session,
    url_for,
)
from flask_restful import Api, Resource, abort
from sqlalchemy import func
from werkzeug.exceptions import HTTPException

from .descriptors import compute_descriptors
from .extensions import db
from .models import Category, Photo, PhotoFeature, SearchSession, User
from .search import (
    BLOCK_LABELS,
    DEFAULT_WEIGHTS,
    invalidate_index,
    load_index,
    modify_query,
    rank,
    sanitize_weights,
    vectors_of,
)
from .services import (
    compute_and_store_features,
    delete_photo,
    ensure_features,
    load_image,
    open_photo,
    store_photo,
)
from .transforms import apply_operation

api_bp = Blueprint("api", __name__)
api = Api(api_bp)


# --------------------------------------------------------------------------- #
# verification de la session
# --------------------------------------------------------------------------- #
def _user():
    user_id = http_session.get("user_id")
    return db.session.get(User, user_id) if user_id else None


@api_bp.before_request
def _require_login():
    if _user() is None:
        return {"error": "Authentification requise."}, 401


@api_bp.errorhandler(HTTPException)
def _http_error(error):
    return {"error": error.description}, error.code


# --------------------------------------------------------------------------- #
# representations JSON
# --------------------------------------------------------------------------- #
def _photo_json(photo):
    return {
        "id": photo.id,
        "name": photo.name,
        "category_id": photo.category_id,
        "width": photo.width,
        "height": photo.height,
        "size": photo.size,
        "source_id": photo.source_id,
        "created_at": photo.created_at.strftime("%Y-%m-%d %H:%M"),
        "url": url_for("api.photo_file", photo_id=photo.id),
        "thumb": url_for("api.photo_thumb", photo_id=photo.id),
        "download": url_for("api.photo_download", photo_id=photo.id),
    }


def _category_json(category):
    return {
        "id": category.id,
        "name": category.name,
        "parent_id": category.parent_id,
    }


def _category_tree(user_id):
    """Arborescence des categories + nombre d'images par categorie."""
    categories = (
        Category.query.filter_by(user_id=user_id).order_by(func.lower(Category.name)).all()
    )
    counts = dict(
        db.session.query(Photo.category_id, func.count(Photo.id))
        .filter(Photo.user_id == user_id)
        .group_by(Photo.category_id)
        .all()
    )

    nodes = {
        category.id: {
            "id": category.id,
            "name": category.name,
            "parent_id": category.parent_id,
            "photo_count": counts.get(category.id, 0),
            "children": [],
        }
        for category in categories
    }
    roots = []
    for category in categories:
        node = nodes[category.id]
        parent = nodes.get(category.parent_id) if category.parent_id else None
        if parent is None:
            roots.append(node)
        else:
            parent["children"].append(node)

    return {
        "tree": roots,
        "total": sum(counts.values()),
        "uncategorized": counts.get(None, 0),
    }


def _result_json(results):
    if not results:
        return []
    photos = {
        photo.id: photo
        for photo in Photo.query.filter(Photo.id.in_([item["id"] for item in results])).all()
    }
    payload = []
    for item in results:
        photo = photos.get(item["id"])
        if photo is None:
            continue
        distance = max(0.0, min(1.0, item["distance"]))
        payload.append(
            {
                "image": _photo_json(photo),
                "distance": round(distance, 4),
                "score": round((1.0 - distance) * 100, 1),
            }
        )
    return payload


# --------------------------------------------------------------------------- #
# aides
# --------------------------------------------------------------------------- #
def _photo_or_404(photo_id, user):
    try:
        identifier = int(photo_id)
    except (TypeError, ValueError):
        abort(400, message="Identifiant d'image invalide.")
    photo = db.session.get(Photo, identifier)
    if photo is None or photo.user_id != user.id:
        abort(404, message="Image introuvable.")
    return photo


def _category_or_404(category_id, user):
    try:
        identifier = int(category_id)
    except (TypeError, ValueError):
        abort(400, message="Identifiant de catégorie invalide.")
    category = db.session.get(Category, identifier)
    if category is None or category.user_id != user.id:
        abort(404, message="Catégorie introuvable.")
    return category


def _clean_category_id(raw, user):
    """None = non classée ; verifie que la categorie appartient a l'utilisateur."""
    if raw in (None, "", "none", "null", "None"):
        return None
    try:
        category_id = int(raw)
    except (TypeError, ValueError):
        abort(400, message="Catégorie invalide.")
    if db.session.get(Category, category_id) is None:
        abort(400, message="Catégorie inconnue.")
    return _category_or_404(category_id, user).id


def _ids_from_request(payload=None):
    payload = payload if isinstance(payload, dict) else {}
    raw = payload.get("ids")
    if raw is None:
        raw = request.args.get("ids", "")
    if isinstance(raw, str):
        values = [item for item in raw.split(",") if item.strip()]
    elif isinstance(raw, (list, tuple)):
        values = raw
    else:
        values = [raw]

    ids = []
    for value in values:
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            continue
    return sorted(set(ids))


def _descendant_ids(user_id, category_id):
    rows = db.session.query(Category.id, Category.parent_id).filter(Category.user_id == user_id).all()
    children = {}
    for child_id, parent_id in rows:
        children.setdefault(parent_id, []).append(child_id)

    found, stack = [], [category_id]
    while stack:
        current = stack.pop()
        found.append(current)
        stack.extend(children.get(current, []))
    return found


def _sibling_exists(user_id, parent_id, name, exclude_id=None):
    query = Category.query.filter(
        Category.user_id == user_id,
        func.lower(Category.name) == name.lower(),
    )
    query = query.filter(Category.parent_id.is_(None)) if parent_id is None else query.filter(
        Category.parent_id == parent_id
    )
    if exclude_id is not None:
        query = query.filter(Category.id != exclude_id)
    return query.first() is not None


def _safe_filename(name, extension=".jpg"):
    cleaned = "".join(
        character if character.isalnum() or character in " -_()" else "_" for character in name
    ).strip()
    return (cleaned or "image") + extension


# --------------------------------------------------------------------------- #
# categories
# --------------------------------------------------------------------------- #
class CategoryList(Resource):
    def get(self):
        user = _user()
        return _category_tree(user.id)

    def post(self):
        user = _user()
        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        if not name:
            abort(400, message="Le nom de la catégorie est obligatoire.")
        if len(name) > 120:
            abort(400, message="Le nom est limité à 120 caractères.")

        parent_id = _clean_category_id(data.get("parent_id"), user)
        if _sibling_exists(user.id, parent_id, name):
            abort(409, message="Une catégorie porte déjà ce nom à cet endroit.")

        category = Category(user_id=user.id, parent_id=parent_id, name=name)
        db.session.add(category)
        db.session.commit()
        return {"category": _category_json(category), "tree": _category_tree(user.id)}, 201


class CategoryDetail(Resource):
    def patch(self, category_id):
        user = _user()
        category = _category_or_404(category_id, user)
        data = request.get_json(silent=True) or {}

        if "name" in data:
            name = (data.get("name") or "").strip()
            if not name:
                abort(400, message="Le nom de la catégorie est obligatoire.")
            if len(name) > 120:
                abort(400, message="Le nom est limité à 120 caractères.")
            if _sibling_exists(user.id, category.parent_id, name, exclude_id=category.id):
                abort(409, message="Une catégorie porte déjà ce nom à cet endroit.")
            category.name = name

        if "parent_id" in data:
            parent_id = _clean_category_id(data.get("parent_id"), user)
            if parent_id == category.id or (
                parent_id is not None and parent_id in _descendant_ids(user.id, category.id)
            ):
                abort(400, message="Une catégorie ne peut pas être placée dans sa propre branche.")
            if parent_id is not None and _sibling_exists(
                user.id, parent_id, category.name, exclude_id=category.id
            ):
                abort(409, message="Une catégorie porte déjà ce nom à cet endroit.")
            category.parent_id = parent_id

        db.session.commit()
        return {"category": _category_json(category), "tree": _category_tree(user.id)}

    def delete(self, category_id):
        user = _user()
        category = _category_or_404(category_id, user)
        parent_id = category.parent_id

        # les sous-categories et les images remontent d'un niveau
        Category.query.filter_by(user_id=user.id, parent_id=category.id).update(
            {"parent_id": parent_id}, synchronize_session=False
        )
        Photo.query.filter_by(user_id=user.id, category_id=category.id).update(
            {"category_id": parent_id}, synchronize_session=False
        )
        db.session.delete(category)
        db.session.commit()
        return {"deleted": category_id, "moved_to": parent_id, "tree": _category_tree(user.id)}


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #
def _photos_query(user, args):
    query = Photo.query.filter(Photo.user_id == user.id)

    raw_category = args.get("category_id")
    if raw_category == "none":
        query = query.filter(Photo.category_id.is_(None))
    elif raw_category not in (None, "", "all"):
        try:
            category_id = int(raw_category)
        except (TypeError, ValueError):
            abort(400, message="Catégorie invalide.")
        if args.get("recursive", "1") == "1":
            query = query.filter(
                Photo.category_id.in_(_descendant_ids(user.id, category_id))
            )
        else:
            query = query.filter(Photo.category_id == category_id)

    term = (args.get("q") or "").strip()
    if term:
        query = query.filter(Photo.name.ilike(f"%{term}%"))

    sort = args.get("sort", "recent")
    if sort == "name":
        query = query.order_by(func.lower(Photo.name), Photo.id)
    elif sort == "oldest":
        query = query.order_by(Photo.created_at.asc(), Photo.id.asc())
    else:
        query = query.order_by(Photo.created_at.desc(), Photo.id.desc())
    return query


class ImageList(Resource):
    def get(self):
        user = _user()
        args = request.args
        query = _photos_query(user, args)

        try:
            page = max(1, int(args.get("page", 1)))
        except (TypeError, ValueError):
            page = 1
        try:
            per_page = int(args.get("per_page", 48))
        except (TypeError, ValueError):
            per_page = 48
        per_page = max(1, min(120, per_page))

        total = query.count()
        photos = query.offset((page - 1) * per_page).limit(per_page).all()
        return {
            "images": [_photo_json(photo) for photo in photos],
            "total": total,
            "page": page,
            "per_page": per_page,
            "has_more": page * per_page < total,
        }

    def post(self):
        user = _user()
        files = request.files.getlist("files") or request.files.getlist("file")
        files = [item for item in files if item and item.filename]
        if not files:
            abort(400, message="Aucun fichier reçu.")
        if len(files) > 40:
            abort(400, message="40 images au maximum par envoi.")

        category_id = _clean_category_id(request.form.get("category_id"), user)
        created, errors = [], []
        for storage in files:
            name = os.path.splitext(os.path.basename(storage.filename))[0]
            name = name.replace("_", " ").strip() or "Sans titre"
            try:
                image = load_image(storage.stream, storage.filename)
                photo = store_photo(user, image, name[:200], category_id)
            except ValueError as exc:
                errors.append({"file": storage.filename, "error": str(exc)})
                continue
            created.append(photo)

        if not created:
            db.session.rollback()
            message = errors[0]["error"] if errors else "Aucun fichier valide."
            return {"error": f"Import impossible : {message}.", "files": errors}, 400

        db.session.commit()
        return {"images": [_photo_json(photo) for photo in created], "errors": errors}, 201

    def patch(self):
        """Deplace une selection d'images vers une autre categorie."""
        user = _user()
        data = request.get_json(silent=True) or {}
        ids = _ids_from_request(data)
        if not ids:
            abort(400, message="Aucune image sélectionnée.")
        category_id = _clean_category_id(data.get("category_id"), user)

        updated = Photo.query.filter(Photo.user_id == user.id, Photo.id.in_(ids)).update(
            {"category_id": category_id}, synchronize_session=False
        )
        db.session.commit()
        return {"moved": updated, "category_id": category_id}

    def delete(self):
        user = _user()
        ids = _ids_from_request(request.get_json(silent=True) or {})
        if not ids:
            abort(400, message="Aucune image sélectionnée.")

        photos = Photo.query.filter(Photo.user_id == user.id, Photo.id.in_(ids)).all()
        for photo in photos:
            delete_photo(photo)
        db.session.commit()
        return {"deleted": len(photos)}


class ImageDetail(Resource):
    def get(self, photo_id):
        user = _user()
        photo = _photo_or_404(photo_id, user)
        category = _category_json(photo.category) if photo.category else None
        return {"image": _photo_json(photo), "category": category}

    def patch(self, photo_id):
        user = _user()
        photo = _photo_or_404(photo_id, user)
        data = request.get_json(silent=True) or {}

        if "name" in data:
            name = (data.get("name") or "").strip()
            if not name:
                abort(400, message="Le nom de l'image est obligatoire.")
            photo.name = name[:200]
        if "category_id" in data:
            photo.category_id = _clean_category_id(data.get("category_id"), user)

        db.session.commit()
        return {"image": _photo_json(photo)}

    def delete(self, photo_id):
        user = _user()
        photo = _photo_or_404(photo_id, user)
        delete_photo(photo)
        db.session.commit()
        return {"deleted": photo_id}


class ImageDescriptors(Resource):
    def get(self, photo_id):
        user = _user()
        photo = _photo_or_404(photo_id, user)
        if request.args.get("refresh") in ("1", "true"):
            compute_and_store_features(photo)
            db.session.commit()
            invalidate_index(user.id)
            feature = db.session.get(PhotoFeature, photo.id)
        else:
            feature = ensure_features(photo)

        return {
            "image": _photo_json(photo),
            "display": json.loads(feature.display),
            "weights": DEFAULT_WEIGHTS,
            "blocks": BLOCK_LABELS,
        }


class ImageSimilar(Resource):
    def get(self, photo_id):
        user = _user()
        photo = _photo_or_404(photo_id, user)
        try:
            k = max(1, min(60, int(request.args.get("k", 6))))
        except (TypeError, ValueError):
            k = 6

        query = json.loads(ensure_features(photo).vectors)
        results = rank(load_index(user.id), query, None, k=k, exclude={photo.id})
        return {"results": _result_json(results)}


class ImageTransform(Resource):
    def post(self, photo_id):
        user = _user()
        photo = _photo_or_404(photo_id, user)
        data = request.get_json(silent=True) or {}

        try:
            image = open_photo(photo)
            transformed, label = apply_operation(image, data.get("op"), data.get("params") or {})
        except ValueError as exc:
            abort(400, message=f"Transformation impossible : {exc}.")
        except OSError:
            abort(500, message="Le fichier de l'image est introuvable sur le disque.")

        name = (data.get("name") or "").strip() or f"{photo.name} — {label}"
        if "category_id" in data:
            category_id = _clean_category_id(data.get("category_id"), user)
        else:
            category_id = photo.category_id

        new_photo = store_photo(user, transformed, name, category_id=category_id, source=photo)
        db.session.commit()
        return {"image": _photo_json(new_photo), "label": label}, 201


# --------------------------------------------------------------------------- #
# fichiers (routes Flask classiques : la reponse est un fichier, pas du JSON)
# --------------------------------------------------------------------------- #
@api_bp.route("/images/<int:photo_id>/file")
def photo_file(photo_id):
    user = _user()
    photo = db.session.get(Photo, photo_id)
    if photo is None or photo.user_id != user.id:
        http_abort(404, description="Image introuvable.")
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], photo.filename)
    return send_file(path, mimetype=photo.content_type, max_age=86400)


@api_bp.route("/images/<int:photo_id>/thumb")
def photo_thumb(photo_id):
    user = _user()
    photo = db.session.get(Photo, photo_id)
    if photo is None or photo.user_id != user.id:
        http_abort(404, description="Image introuvable.")
    if not photo.thumb:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], photo.filename)
        return send_file(path, mimetype=photo.content_type, max_age=86400)
    path = os.path.join(current_app.config["THUMB_FOLDER"], photo.thumb)
    return send_file(path, mimetype="image/jpeg", max_age=86400)


@api_bp.route("/images/<int:photo_id>/download")
def photo_download(photo_id):
    user = _user()
    photo = db.session.get(Photo, photo_id)
    if photo is None or photo.user_id != user.id:
        http_abort(404, description="Image introuvable.")
    extension = os.path.splitext(photo.filename)[1] or ".jpg"
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], photo.filename)
    return send_file(
        path,
        mimetype=photo.content_type,
        as_attachment=True,
        download_name=_safe_filename(photo.name, extension),
    )


@api_bp.route("/images/archive")
def images_archive():
    """Archive zip d'une selection d'images."""
    user = _user()
    ids = _ids_from_request()
    if not ids:
        http_abort(400, description="Aucune image sélectionnée.")

    photos = Photo.query.filter(Photo.user_id == user.id, Photo.id.in_(ids)).all()
    if not photos:
        http_abort(404, description="Aucune image à télécharger.")

    buffer = io.BytesIO()
    used = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for photo in photos:
            extension = os.path.splitext(photo.filename)[1] or ".jpg"
            base = _safe_filename(photo.name, "")
            name, counter = base + extension, 2
            while name in used:
                name, counter = f"{base}-{counter}{extension}", counter + 1
            used.add(name)
            archive.write(os.path.join(current_app.config["UPLOAD_FOLDER"], photo.filename), name)

    buffer.seek(0)
    return send_file(
        buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name="galerie.zip",
    )


# --------------------------------------------------------------------------- #
# recherche
# --------------------------------------------------------------------------- #
def _search_payload(search, results):
    return {
        "session_id": search.id,
        "round": search.round,
        "query": {
            "photo_id": search.query_photo_id,
            "label": search.query_label,
            "thumb": url_for("api.photo_thumb", photo_id=search.query_photo_id)
            if search.query_photo_id
            else None,
        },
        "weights": json.loads(search.weights),
        "labels": BLOCK_LABELS,
        "results": results,
        "feedback": json.loads(search.history),
    }


class Search(Resource):
    def post(self):
        user = _user()
        payload = request.get_json(silent=True) or {}

        form_weights = request.form.get("weights")
        if form_weights:
            try:
                payload["weights"] = json.loads(form_weights)
            except json.JSONDecodeError:
                payload["weights"] = None

        weights = sanitize_weights(payload.get("weights"))
        try:
            k = max(1, min(60, int(payload.get("k", 24))))
        except (TypeError, ValueError):
            k = 24

        query_photo = None
        query_label = "Image envoyée"
        if "file" in request.files and request.files["file"].filename:
            storage = request.files["file"]
            try:
                image = load_image(storage.stream, storage.filename)
            except ValueError as exc:
                abort(400, message=f"Image de requête invalide : {exc}.")
            vectors = compute_descriptors(image)["vectors"]
            query_label = os.path.splitext(os.path.basename(storage.filename))[0] or "Image envoyée"
        elif payload.get("image_id"):
            query_photo = _photo_or_404(payload.get("image_id"), user)
            vectors = json.loads(ensure_features(query_photo).vectors)
            query_label = query_photo.name
        else:
            abort(400, message="Choisissez une image de la galerie ou envoyez un fichier.")

        results = rank(
            load_index(user.id),
            vectors,
            weights,
            k=k,
            exclude={query_photo.id} if query_photo else (),
        )

        search = SearchSession(
            user_id=user.id,
            query_photo_id=query_photo.id if query_photo else None,
            query_label=query_label[:200],
            vectors=json.dumps(vectors),
            weights=json.dumps(weights),
            k=k,
            round=1,
            history="[]",
        )
        db.session.add(search)
        db.session.commit()

        return _search_payload(search, _result_json(results))


class SearchFeedback(Resource):
    def post(self):
        user = _user()
        data = request.get_json(silent=True) or {}
        search = db.session.get(SearchSession, data.get("session_id") or 0)
        if search is None or search.user_id != user.id:
            abort(404, message="Recherche introuvable.")

        relevant_ids = _ids_from_request({"ids": data.get("relevant") or []})
        irrelevant_ids = _ids_from_request({"ids": data.get("irrelevant") or []})
        if not relevant_ids and not irrelevant_ids:
            abort(400, message="Cochez au moins une image comme pertinente ou non pertinente.")

        current = json.loads(search.vectors)
        relevant = vectors_of(relevant_ids, user.id)
        irrelevant = vectors_of(irrelevant_ids, user.id)
        if not relevant and not irrelevant:
            abort(400, message="Les images cochées n'ont pas de descripteurs.")

        modified = modify_query(current, relevant, irrelevant)
        search.vectors = json.dumps({block: values.tolist() for block, values in modified.items()})
        search.round += 1

        history = json.loads(search.history)
        history.append(
            {
                "round": search.round - 1,
                "relevant": relevant_ids,
                "irrelevant": irrelevant_ids,
            }
        )
        search.history = json.dumps(history)

        weights = json.loads(search.weights)
        results = rank(
            load_index(user.id),
            modified,
            weights,
            k=search.k,
            exclude={search.query_photo_id} if search.query_photo_id else (),
        )
        db.session.commit()

        return _search_payload(search, _result_json(results))


# --------------------------------------------------------------------------- #
# enregistrement des ressources
# --------------------------------------------------------------------------- #
api.add_resource(CategoryList, "/categories")
api.add_resource(CategoryDetail, "/categories/<int:category_id>")
api.add_resource(ImageList, "/images")
api.add_resource(ImageDetail, "/images/<int:photo_id>")
api.add_resource(ImageDescriptors, "/images/<int:photo_id>/descriptors")
api.add_resource(ImageSimilar, "/images/<int:photo_id>/similar")
api.add_resource(ImageTransform, "/images/<int:photo_id>/transform")
api.add_resource(Search, "/search")
api.add_resource(SearchFeedback, "/search/feedback")
