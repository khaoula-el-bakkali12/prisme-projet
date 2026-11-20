"""Point d'entree de l'application.

    python app.py

L'application est ensuite disponible sur http://127.0.0.1:5000
"""
from gallery import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
