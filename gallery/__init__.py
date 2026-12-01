# Paquet principal : contient la fabrique d'application create_app() qui configure
# Flask, la base SQLite, les dossiers d'images et enregistre les blueprints.
"""Prisme - gestion d'une galerie de photos et recherche par le contenu.

Application Flask :
  - pages HTML (connexion, galerie, fiche image, recherche) ;
  - API REST (Flask-RESTful) consommee par le front ;
  - descripteurs de couleur et de texture calcules en local (numpy/Pillow).
"""
import os

from flask import Flask

from .extensions import db


# Racine du projet (dossier parent du paquet gallery/)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Fabrique d'application : cree et configure une instance Flask complete.
# Le parametre config permet de surcharger la configuration (utilise par les tests).
def create_app(config=None):
    # gabarits et fichiers statiques sont a la racine du projet, pas dans le paquet
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=os.path.join(PROJECT_ROOT, "templates"),
        static_folder=os.path.join(PROJECT_ROOT, "static"),
    )
    # Le dossier instance/ contient les donnees locales (base, images) hors du code
    os.makedirs(app.instance_path, exist_ok=True)

    # Dossiers des images importees et de leurs miniatures, crees si absents
    uploads = os.path.join(app.instance_path, "images")
    thumbs = os.path.join(app.instance_path, "thumbs")
    for folder in (uploads, thumbs):
        os.makedirs(folder, exist_ok=True)

    # Chemin de la base SQLite ; les antislashs Windows sont convertis pour l'URI SQLAlchemy
    db_path = os.path.join(app.instance_path, "galerie.db").replace("\\", "/")
    app.config.from_mapping(
        # Cle de signature des sessions : a definir via la variable SECRET_KEY en production
        SECRET_KEY=os.environ.get("SECRET_KEY", "prisme-cle-de-developpement"),
        SQLALCHEMY_DATABASE_URI="sqlite:///" + db_path,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=64 * 1024 * 1024,  # taille maximale d'une requete (envoi) : 64 Mo
        UPLOAD_FOLDER=uploads,
        THUMB_FOLDER=thumbs,
        # Cookie de session protege contre le CSRF basique et l'acces JavaScript
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
    )
    # Surcharge eventuelle (ex. base en memoire pour les tests)
    if config:
        app.config.update(config)

    # Liaison de l'objet SQLAlchemy partage a cette application
    db.init_app(app)

    # Imports tardifs pour eviter les imports circulaires (ces modules importent db)
    from .api import api, api_bp
    from .auth import bp as auth_bp
    from .pages import bp as pages_bp

    # Enregistrement des routes : authentification, pages HTML et API REST sous /api
    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    # Cree les tables manquantes au demarrage (pas de systeme de migration)
    with app.app_context():
        db.create_all()

    # Filtre Jinja utilisable dans les gabarits : {{ photo.size|filesize }}
    @app.template_filter("filesize")
    def filesize(value):
        """Formatte une taille en octets (1,2 Mo)."""
        try:
            size = float(value)
        except (TypeError, ValueError):
            return "—"  # valeur non numerique : affichage d'un tiret
        # Divise par 1024 jusqu'a trouver l'unite adaptee ; virgule decimale a la francaise
        for unit in ("o", "Ko", "Mo"):
            if size < 1024 or unit == "Mo":
                return f"{size:.0f} {unit}" if unit == "o" else f"{size:.1f} {unit}".replace(".", ",")
            size /= 1024
        return f"{size:.0f} Go"  # en pratique jamais atteint : la boucle s'arrete a "Mo"

    return app
