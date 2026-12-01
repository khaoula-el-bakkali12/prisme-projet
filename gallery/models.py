# Modeles SQLAlchemy de l'application : utilisateurs, categories, photos,
# descripteurs calcules et sessions de recherche (tables SQLite).
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


# Valeur par defaut des colonnes de date (horodatage UTC "naif" pour SQLite).
def utcnow():
    """Date UTC sans fuseau (datetime.utcnow est deprecie depuis Python 3.12)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Compte utilisateur : chaque utilisateur possede ses propres photos et categories.
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    # lazy="dynamic" : renvoie une requete filtrable au lieu de charger toute la liste
    photos = db.relationship("Photo", back_populates="user", lazy="dynamic")
    categories = db.relationship("Category", back_populates="user", lazy="dynamic")

    # Stocke uniquement un hache sale du mot de passe, jamais le texte en clair
    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    # Compare un mot de passe saisi au hache enregistre
    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)


# Categorie appartenant a un utilisateur, eventuellement imbriquee dans une autre.
class Category(db.Model):
    """Categorie d'images. L'arborescence se construit via parent_id."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    parent_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True, index=True)
    name = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="categories")
    # Relation auto-referente : remote_side indique que "parent" pointe vers l'id distant ;
    # le backref "children" donne les sous-categories
    parent = db.relationship("Category", remote_side=[id], backref="children")
    photos = db.relationship("Photo", back_populates="category")


# Image importee : metadonnees du fichier stocke sur disque (instance/images) et de sa miniature.
class Photo(db.Model):
    __tablename__ = "photos"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True, index=True)
    name = db.Column(db.String(200), nullable=False)  # nom affiche
    filename = db.Column(db.String(120), nullable=False)  # nom du fichier sur disque
    thumb = db.Column(db.String(120), nullable=True)  # nom de la miniature (peut manquer)
    width = db.Column(db.Integer, nullable=False, default=0)
    height = db.Column(db.Integer, nullable=False, default=0)
    size = db.Column(db.Integer, nullable=False, default=0)  # taille en octets
    content_type = db.Column(db.String(60), nullable=False, default="image/jpeg")
    # image d'origine lorsqu'il s'agit d'une transformation
    source_id = db.Column(db.Integer, db.ForeignKey("photos.id"), nullable=True)
    # identifiant d'import (ex. "ghim10k/1000/img.jpg") pour eviter les doublons
    origin = db.Column(db.String(255), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="photos")
    category = db.relationship("Category", back_populates="photos")
    # Relation un-a-un vers les descripteurs, supprimes avec la photo (delete-orphan)
    feature = db.relationship(
        "PhotoFeature",
        back_populates="photo",
        uselist=False,
        cascade="all, delete-orphan",
    )


# Descripteurs visuels d'une photo (cle primaire = id de la photo : une ligne par photo).
class PhotoFeature(db.Model):
    """Descripteurs d'une image, stockes en JSON (vecteurs + valeurs affichables)."""

    __tablename__ = "photo_features"

    photo_id = db.Column(db.Integer, db.ForeignKey("photos.id"), primary_key=True)
    vectors = db.Column(db.Text, nullable=False)  # JSON : vecteurs numeriques pour la recherche
    display = db.Column(db.Text, nullable=False)  # JSON : valeurs lisibles pour la fiche image
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    photo = db.relationship("Photo", back_populates="feature")


# Session de recherche par le contenu, mise a jour a chaque tour de retour de pertinence.
class SearchSession(db.Model):
    """Etat d'une recherche, conserve cote serveur pour le retour de pertinence."""

    __tablename__ = "search_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    # Photo de la galerie servant de requete (vide si l'image requete a ete envoyee directement)
    query_photo_id = db.Column(db.Integer, nullable=True)
    query_label = db.Column(db.String(200), nullable=False, default="Image")
    vectors = db.Column(db.Text, nullable=False)  # JSON : vecteurs de la requete (modifies par le retour)
    weights = db.Column(db.Text, nullable=False)  # JSON : poids de chaque bloc de descripteurs
    k = db.Column(db.Integer, nullable=False, default=24)  # nombre de resultats renvoyes
    round = db.Column(db.Integer, nullable=False, default=1)  # numero du tour de retour de pertinence
    history = db.Column(db.Text, nullable=False, default="[]")  # JSON : historique des tours
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
