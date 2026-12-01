# Script de lancement de Prisme : construit l'application Flask via la fabrique
# create_app() et la sert en local avec le serveur de developpement.
"""Point d'entree de l'application.

    python app.py

L'application est ensuite disponible sur http://127.0.0.1:5000
"""
import os

from gallery import create_app

# Instance globale : importable par un serveur WSGI (ex. gunicorn app:app) ou par les tests
app = create_app()

# Lancement direct uniquement (pas lors d'un simple import du module)
if __name__ == "__main__":
    # mode debug uniquement sur demande : FLASK_DEBUG=1 python app.py
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
