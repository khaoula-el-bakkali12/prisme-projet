from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    photos = db.relationship("Photo", back_populates="user", lazy="dynamic")
    categories = db.relationship("Category", back_populates="user", lazy="dynamic")

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)


class Category(db.Model):
    """Categorie d'images. L'arborescence se construit via parent_id."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    parent_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True, index=True)
    name = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", back_populates="categories")
    parent = db.relationship("Category", remote_side=[id], backref="children")
    photos = db.relationship("Photo", back_populates="category")


class Photo(db.Model):
    __tablename__ = "photos"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True, index=True)
    name = db.Column(db.String(200), nullable=False)
    filename = db.Column(db.String(120), nullable=False)
    thumb = db.Column(db.String(120), nullable=True)
    width = db.Column(db.Integer, nullable=False, default=0)
    height = db.Column(db.Integer, nullable=False, default=0)
    size = db.Column(db.Integer, nullable=False, default=0)
    content_type = db.Column(db.String(60), nullable=False, default="image/jpeg")
    # image d'origine lorsqu'il s'agit d'une transformation
    source_id = db.Column(db.Integer, db.ForeignKey("photos.id"), nullable=True)
    # identifiant d'import (ex. "ghim10k/1000/img.jpg") pour eviter les doublons
    origin = db.Column(db.String(255), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="photos")
    category = db.relationship("Category", back_populates="photos")
    feature = db.relationship(
        "PhotoFeature",
        back_populates="photo",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PhotoFeature(db.Model):
    """Descripteurs d'une image, stockes en JSON (vecteurs + valeurs affichables)."""

    __tablename__ = "photo_features"

    photo_id = db.Column(db.Integer, db.ForeignKey("photos.id"), primary_key=True)
    vectors = db.Column(db.Text, nullable=False)
    display = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    photo = db.relationship("Photo", back_populates="feature")


class SearchSession(db.Model):
    """Etat d'une recherche, conserve cote serveur pour le retour de pertinence."""

    __tablename__ = "search_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    query_photo_id = db.Column(db.Integer, nullable=True)
    query_label = db.Column(db.String(200), nullable=False, default="Image")
    vectors = db.Column(db.Text, nullable=False)
    weights = db.Column(db.Text, nullable=False)
    k = db.Column(db.Integer, nullable=False, default=24)
    round = db.Column(db.Integer, nullable=False, default=1)
    history = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
