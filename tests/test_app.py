# Suite de tests pytest de l'application : chaque test cree une application
# isolee (base SQLite et dossiers temporaires) et l'exerce via le client de
# test Flask ou en appelant directement les fonctions de calcul.
"""Tests de bout en bout : authentification, import, descripteurs, recherche."""
import io
import json
import os
import sys

import pytest
from PIL import Image, ImageDraw

# racine du projet ajoutee au chemin pour importer le paquet gallery
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from gallery import create_app  # noqa: E402
from gallery.descriptors import block_lengths, compute_descriptors  # noqa: E402
from gallery.extensions import db  # noqa: E402
from gallery.models import Photo, PhotoFeature  # noqa: E402
from gallery.search import modify_query  # noqa: E402


# Fixture : application configuree pour les tests, avec base et dossiers
# d'images dans un repertoire temporaire ; la base est detruite a la fin.
@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "cle-de-test",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(tmp_path / "test.db").replace("\\", "/"),
            "UPLOAD_FOLDER": str(tmp_path / "images"),
            "THUMB_FOLDER": str(tmp_path / "thumbs"),
        }
    )
    os.makedirs(application.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(application.config["THUMB_FOLDER"], exist_ok=True)
    yield application
    # nettoyage apres le test
    with application.app_context():
        db.session.remove()
        db.drop_all()


# Fixture : client HTTP de test (conserve les cookies de session entre requetes).
@pytest.fixture()
def client(app):
    return app.test_client()


# Utilitaire : inscrit un compte via le formulaire ; le client reste connecte.
def signup(client, email="etudiant@example.fr", password="motdepasse"):
    response = client.post(
        "/inscription",
        data={"name": "Étudiant", "email": email, "password": password, "password_confirm": password},
        follow_redirects=True,
    )
    assert response.status_code == 200
    return response


# Utilitaire : genere en memoire une image PNG unie (avec rayures verticales
# optionnelles pour donner de la texture) au format attendu par le client.
def image_file(color, size=(160, 120), stripes=False, name="image.png"):
    image = Image.new("RGB", size, color)
    if stripes:
        draw = ImageDraw.Draw(image)
        for x in range(0, size[0], 6):
            draw.line([(x, 0), (x, size[1])], fill=(20, 20, 20), width=2)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    buffer.seek(0)
    return buffer, name


# Utilitaire : envoie une ou plusieurs images a l'API d'import.
def upload(client, *files, category_id=None):
    data = {"files": list(files)}
    if category_id is not None:
        data["category_id"] = str(category_id)
    # pas de content_type explicite : Werkzeug construit le multipart lui-meme
    return client.post("/api/images", data=data)


# L'API refuse un visiteur non connecte avec une erreur JSON 401.
def test_api_requires_login(client):
    response = client.get("/api/images")
    assert response.status_code == 401
    assert "error" in response.get_json()


# Les pages publiques sont accessibles ; les pages privees redirigent (302)
# vers la connexion.
def test_public_pages(client):
    for path in ("/", "/services", "/documentation"):
        response = client.get(path)
        assert response.status_code == 200, path
    assert client.get("/galerie").status_code == 302
    assert client.get("/recherche").status_code == 302


# Apres inscription, la page de galerie est accessible.
def test_signup_and_gallery_page(client):
    signup(client)
    response = client.get("/galerie")
    assert response.status_code == 200
    assert b"Galerie" in response.data


# Cycle complet d'une image : import, listage, miniature, telechargement
# puis suppression.
def test_upload_list_and_delete(client):
    signup(client)
    response = upload(client, image_file((200, 40, 40), name="rouge.png"))
    assert response.status_code == 201
    payload = response.get_json()
    assert len(payload["images"]) == 1
    photo = payload["images"][0]
    assert photo["name"] == "rouge"
    assert photo["width"] == 160

    listing = client.get("/api/images").get_json()
    assert listing["total"] == 1

    thumb = client.get(photo["thumb"])
    assert thumb.status_code == 200
    thumb.close()  # libere le fichier (sinon verrouille sous Windows)
    download = client.get(photo["download"])
    assert download.headers["Content-Disposition"].startswith("attachment")
    download.close()

    removed = client.delete("/api/images", json={"ids": [photo["id"]]})
    assert removed.status_code == 200
    assert client.get("/api/images").get_json()["total"] == 0


# Un fichier qui n'est pas une image est refuse (400).
def test_upload_rejects_invalid_file(client):
    signup(client)
    response = client.post("/api/images", data={"files": (io.BytesIO(b"pas une image"), "notes.txt")})
    assert response.status_code == 400


# Les descripteurs exposes par l'API et ceux stockes en base ont les
# dimensions attendues (16 classes par canal, 4 directions GLCM, 59 motifs LBP).
def test_descriptors_have_expected_shape(client):
    signup(client)
    photo = upload(client, image_file((30, 120, 200), stripes=True)).get_json()["images"][0]

    response = client.get(f"/api/images/{photo['id']}/descriptors")
    assert response.status_code == 200
    data = response.get_json()
    display = data["display"]

    assert len(display["dominant"]) >= 1
    assert len(display["histogram"]["r"]) == 16
    assert set(display["glcm"]["directions"]) == {"0°", "45°", "90°", "135°"}
    assert len(display["lbp"]["histogram"]) == 59

    with client.application.app_context():
        vectors = json.loads(db.session.get(PhotoFeature, photo["id"]).vectors)
    for block, length in block_lengths().items():
        assert len(vectors[block]) == length, block


# Les histogrammes sont de somme 1 et les autres blocs restent dans [0, 1].
def test_descriptor_values_are_normalized():
    image = Image.new("RGB", (120, 90), (120, 30, 200))
    vectors = compute_descriptors(image)["vectors"]
    for name in ("color_histogram", "dominant_colors", "lbp"):
        assert sum(vectors[name]) == pytest.approx(1.0, abs=1e-6)
    for name in ("color_moments", "glcm"):
        assert all(0.0 <= value <= 1.0 for value in vectors[name])


# Un recadrage cree une nouvelle image liee a sa source, sans modifier l'originale.
def test_crop_creates_new_image(client):
    signup(client)
    photo = upload(client, image_file((90, 160, 90))).get_json()["images"][0]

    response = client.post(
        f"/api/images/{photo['id']}/transform",
        json={"op": "crop", "params": {"x": 10, "y": 10, "width": 50, "height": 50}},
    )
    assert response.status_code == 201
    created = response.get_json()["image"]
    assert created["id"] != photo["id"]
    assert created["source_id"] == photo["id"]
    # les parametres sont en pourcentage : 50 % de 160x120 donne 80x60
    assert created["width"] == 80
    assert created["height"] == 60

    listing = client.get("/api/images").get_json()
    assert listing["total"] == 2


# Une operation de transformation inconnue est refusee (400).
def test_invalid_transform_returns_400(client):
    signup(client)
    photo = upload(client, image_file((10, 10, 10))).get_json()["images"][0]
    response = client.post(f"/api/images/{photo['id']}/transform", json={"op": "inconnue"})
    assert response.status_code == 400


# Categories imbriquees : arbre renvoye par l'API, comptage des images,
# listage recursif depuis la categorie parente et suppression de la racine.
def test_category_hierarchy_and_recursive_listing(client):
    signup(client)
    root = client.post("/api/categories", json={"name": "Voyages"}).get_json()["category"]
    child = client.post("/api/categories", json={"name": "Montagne", "parent_id": root["id"]}).get_json()["category"]

    photo = upload(client, image_file((80, 80, 80)), category_id=child["id"]).get_json()["images"][0]
    assert photo["category_id"] == child["id"]

    tree = client.get("/api/categories").get_json()
    assert tree["tree"][0]["name"] == "Voyages"
    assert tree["tree"][0]["children"][0]["name"] == "Montagne"
    assert tree["tree"][0]["children"][0]["photo_count"] == 1

    recursive = client.get(f"/api/images?category_id={root['id']}").get_json()
    assert recursive["total"] == 1

    # supprimer la categorie racine fait remonter l'image
    client.delete(f"/api/categories/{root['id']}")
    assert client.get("/api/images").get_json()["total"] == 1


# Deplacer une categorie sous l'une de ses descendantes (cycle) est interdit.
def test_category_cycle_is_refused(client):
    signup(client)
    root = client.post("/api/categories", json={"name": "A"}).get_json()["category"]
    child = client.post("/api/categories", json={"name": "B", "parent_id": root["id"]}).get_json()["category"]
    response = client.patch(f"/api/categories/{root['id']}", json={"parent_id": child["id"]})
    assert response.status_code == 400


# La recherche simple classe les images par similarite decroissante.
def test_simple_search_orders_by_similarity(client):
    signup(client)
    red = upload(client, image_file((210, 20, 20), name="rouge.png")).get_json()["images"][0]
    red2 = upload(client, image_file((212, 26, 26), name="rouge-bis.png")).get_json()["images"][0]
    blue = upload(client, image_file((25, 25, 215), name="bleu.png")).get_json()["images"][0]

    response = client.post("/api/search", json={"image_id": red["id"], "k": 10})
    assert response.status_code == 200
    results = response.get_json()["results"]
    # la requete elle-meme est exclue, le rouge proche arrive avant le bleu
    assert [item["image"]["id"] for item in results] == [red2["id"], blue["id"]]
    assert results[0]["score"] > results[1]["score"]


# Le retour de pertinence via l'API ouvre un nouveau tour et modifie le
# classement : designer l'image bleue comme pertinente augmente son score.
def test_relevance_feedback_modifies_query(client):
    signup(client)
    red = upload(client, image_file((210, 20, 20), name="rouge.png")).get_json()["images"][0]
    red2 = upload(client, image_file((212, 26, 26), name="rouge-bis.png")).get_json()["images"][0]
    blue = upload(client, image_file((25, 25, 215), name="bleu.png")).get_json()["images"][0]

    start = client.post("/api/search", json={"image_id": red["id"], "k": 10}).get_json()
    assert start["round"] == 1
    before = {item["image"]["id"]: item["score"] for item in start["results"]}

    response = client.post(
        "/api/search/feedback",
        json={"session_id": start["session_id"], "relevant": [blue["id"]], "irrelevant": []},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["round"] == 2
    assert payload["feedback"][0]["relevant"] == [blue["id"]]

    # le vecteur de requete se rapproche de l'image designee comme pertinente
    after = {item["image"]["id"]: item["score"] for item in payload["results"]}
    assert after[blue["id"]] > before[blue["id"]]
    assert after[red2["id"]] < before[red2["id"]]


# Apres modification, un histogramme reste positif, de somme 1, et a bien change.
def test_modify_query_keeps_histograms_valid():
    query = {"color_histogram": [0.5, 0.5, 0.0], "lbp": [1.0, 0.0, 0.0]}
    relevant = [{"color_histogram": [0.0, 0.5, 0.5], "lbp": [0.0, 1.0, 0.0]}]
    modified = modify_query(query, relevant, [])
    assert sum(modified["color_histogram"]) == pytest.approx(1.0)
    assert all(value >= 0 for value in modified["color_histogram"])
    assert not (modified["color_histogram"] == query["color_histogram"]).all()


# Isolation entre comptes : les images d'un utilisateur sont invisibles (404)
# pour un autre, en lecture, telechargement comme en suppression.
def test_other_users_cannot_reach_images(client):
    signup(client, email="premier@example.fr")
    photo = upload(client, image_file((120, 120, 120))).get_json()["images"][0]

    client.post("/deconnexion")
    signup(client, email="second@example.fr")

    assert client.get(f"/api/images/{photo['id']}").status_code == 404
    assert client.get(f"/api/images/{photo['id']}/file").status_code == 404
    assert client.delete(f"/api/images/{photo['id']}").status_code == 404


# Non-regression : la normalisation par (alpha + beta - gamma) empeche les
# blocs non histogrammes de deriver vers 1 au fil des tours.
def test_modify_query_keeps_scale_of_non_histogram_blocks():
    # si les images jugees sont identiques a la requete, le vecteur ne doit pas bouger
    query = {"glcm": [0.5] * 4, "color_moments": [0.4] * 3, "lbp": [0.25] * 4}
    modified = modify_query(query, [query], [query])
    for block, values in query.items():
        assert modified[block] == pytest.approx(values), block
    # meme chose sur plusieurs tours, avec seulement des images pertinentes
    current = query
    for _ in range(5):
        current = {block: list(values) for block, values in modify_query(current, [query], []).items()}
    assert current["glcm"] == pytest.approx(query["glcm"])


# Sens du deplacement : vers les exemples pertinents, a l'oppose des non pertinents.
def test_modify_query_moves_toward_relevant_and_away_from_irrelevant():
    query = {"glcm": [0.5, 0.5]}
    toward = modify_query(query, [{"glcm": [0.9, 0.9]}], [])
    assert 0.5 < toward["glcm"][0] < 0.9
    away = modify_query(query, [], [{"glcm": [0.9, 0.9]}])
    assert away["glcm"][0] < 0.5


# Service de descripteurs : analyse de fichiers envoyes (sans les ajouter a la
# galerie) et d'images existantes par identifiant, avec gestion des erreurs.
def test_descriptor_service_for_files_and_gallery_images(client):
    signup(client)
    photo = upload(client, image_file((30, 120, 200), stripes=True)).get_json()["images"][0]

    # plusieurs fichiers analyses sans etre ajoutes a la galerie
    response = client.post(
        "/api/descriptors",
        data={"files": [image_file((200, 30, 30), name="a.png"), image_file((30, 200, 30), name="b.png")]},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["count"] == 2
    assert [item["name"] for item in data["descriptors"]] == ["a.png", "b.png"]
    for item in data["descriptors"]:
        assert len(item["display"]["lbp"]["histogram"]) == 59
        for block, length in block_lengths().items():
            assert len(item["vectors"][block]) == length
    # la galerie ne contient toujours que l'image importee au debut
    assert client.get("/api/images").get_json()["total"] == 1

    # images de la galerie, par identifiant (une introuvable est signalee)
    response = client.post("/api/descriptors", json={"ids": [photo["id"], 9999], "include_vectors": False})
    data = response.get_json()
    assert data["count"] == 1
    assert data["descriptors"][0]["id"] == photo["id"]
    assert "vectors" not in data["descriptors"][0]
    assert data["errors"][0]["id"] == 9999

    # requete sans fichier ni identifiant : refusee
    assert client.post("/api/descriptors", json={}).status_code == 400


# Supprimer une image source detache ses copies transformees et ses sessions
# de recherche, qui restent utilisables.
def test_deleting_source_image_clears_references(client):
    signup(client)
    photo = upload(client, image_file((90, 160, 90))).get_json()["images"][0]
    copy = client.post(f"/api/images/{photo['id']}/transform", json={"op": "grayscale"}).get_json()["image"]
    search = client.post("/api/search", json={"image_id": photo["id"]}).get_json()

    assert client.delete(f"/api/images/{photo['id']}").status_code == 200
    assert client.get(f"/api/images/{copy['id']}").get_json()["image"]["source_id"] is None
    response = client.post(
        "/api/search/feedback", json={"session_id": search["session_id"], "relevant": [copy["id"]]}
    )
    assert response.status_code == 200
    assert response.get_json()["query"]["thumb"] is None
