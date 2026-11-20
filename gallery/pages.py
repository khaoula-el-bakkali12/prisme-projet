"""Pages HTML de l'application.

Pages publiques : accueil, services, documentation, connexion, inscription.
Pages privees  : galerie, fiche d'une image, recherche.
"""
from functools import wraps

from flask import Blueprint, abort, g, redirect, render_template, request, session, url_for
from sqlalchemy import func

from .extensions import db
from .models import Category, Photo, User

bp = Blueprint("pages", __name__)


@bp.before_app_request
def load_user():
    user_id = session.get("user_id")
    g.user = db.session.get(User, user_id) if user_id else None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


@bp.route("/")
def home():
    """Accueil public : présente l'application, et un aperçu si on est connecté."""
    preview, total, categories = [], 0, 0
    if g.user is not None:
        photos = (
            Photo.query.filter_by(user_id=g.user.id)
            .order_by(Photo.created_at.desc())
            .limit(14)
            .all()
        )
        preview = [photo for photo in photos if photo.thumb]
        total = db.session.query(func.count(Photo.id)).filter(Photo.user_id == g.user.id).scalar() or 0
        categories = (
            db.session.query(func.count(Category.id)).filter(Category.user_id == g.user.id).scalar() or 0
        )

    return render_template(
        "home.html",
        active="home",
        preview=preview,
        total=total,
        categories=categories,
    )


@bp.route("/services")
def services():
    return render_template("services.html", active="services")


@bp.route("/documentation")
def documentation():
    return render_template("documentation.html", active="docs")


@bp.route("/galerie")
@login_required
def gallery():
    total = db.session.query(func.count(Photo.id)).filter(Photo.user_id == g.user.id).scalar()
    return render_template("gallery.html", active="gallery", total=total or 0)


@bp.route("/image/<int:photo_id>")
@login_required
def photo(photo_id):
    photo = db.session.get(Photo, photo_id)
    if photo is None or photo.user_id != g.user.id:
        abort(404)
    return render_template("image.html", active="gallery", photo=photo)


@bp.route("/recherche")
@login_required
def search():
    return render_template("search.html", active="search")
