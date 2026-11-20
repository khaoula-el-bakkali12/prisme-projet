"""Prisme - gestion d'une galerie de photos et recherche par le contenu.

Application Flask :
  - pages HTML (connexion, galerie, fiche image, recherche) ;
  - API REST (Flask-RESTful) consommee par le front ;
  - descripteurs de couleur et de texture calcules en local (numpy/Pillow).
"""
import os

from flask import Flask

from .extensions import db


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app(config=None):
    # gabarits et fichiers statiques sont a la racine du projet, pas dans le paquet
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=os.path.join(PROJECT_ROOT, "templates"),
        static_folder=os.path.join(PROJECT_ROOT, "static"),
    )
    os.makedirs(app.instance_path, exist_ok=True)

    uploads = os.path.join(app.instance_path, "images")
    thumbs = os.path.join(app.instance_path, "thumbs")
    for folder in (uploads, thumbs):
        os.makedirs(folder, exist_ok=True)

    db_path = os.path.join(app.instance_path, "galerie.db").replace("\\", "/")
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "prisme-cle-de-developpement"),
        SQLALCHEMY_DATABASE_URI="sqlite:///" + db_path,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=64 * 1024 * 1024,
        UPLOAD_FOLDER=uploads,
        THUMB_FOLDER=thumbs,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
    )
    if config:
        app.config.update(config)

    db.init_app(app)

    from .api import api, api_bp
    from .auth import bp as auth_bp
    from .pages import bp as pages_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    with app.app_context():
        db.create_all()

    @app.template_filter("filesize")
    def filesize(value):
        """Formatte une taille en octets (1,2 Mo)."""
        try:
            size = float(value)
        except (TypeError, ValueError):
            return "—"
        for unit in ("o", "Ko", "Mo"):
            if size < 1024 or unit == "Mo":
                return f"{size:.0f} {unit}" if unit == "o" else f"{size:.1f} {unit}".replace(".", ",")
            size /= 1024
        return f"{size:.0f} Go"

    return app
