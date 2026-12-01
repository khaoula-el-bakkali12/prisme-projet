# Script d'import en masse : parcourt un dossier d'images (local ou
# telecharge depuis Kaggle), reproduit son arborescence en categories et
# ajoute chaque image a la galerie d'un utilisateur avec ses descripteurs.
"""Import d'un jeu d'images dans la galerie.

Avec le jeu GHIM-10K (https://www.kaggle.com/datasets/mcpython/ghim-10k) :

    python scripts/import_dataset.py --email moi@exemple.fr --limit 60

Le script telecharge le jeu avec kagglehub si necessaire (une cle Kaggle doit
etre configuree), cree une categorie par sous-dossier et importe les images
en calculant leurs descripteurs. Les images deja importees sont ignorees,
l'import peut donc etre relance.

Pour un dossier local, utiliser --path :
    python scripts/import_dataset.py --email moi@exemple.fr --path C:/photos --all
"""
import argparse
import os
import sys

# racine du projet ajoutee au chemin pour pouvoir importer le paquet gallery
# quand le script est lance directement
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from gallery import create_app  # noqa: E402
from gallery.extensions import db  # noqa: E402
from gallery.models import Category, Photo, User  # noqa: E402
from gallery.services import load_image, store_photo  # noqa: E402

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}  # fichiers retenus
BATCH_SIZE = 25  # nombre d'images enregistrees entre deux commits


# Generateur des chemins d'images sous root, dans un ordre deterministe.
def image_files(root):
    for directory, subdirectories, filenames in os.walk(root):
        # tri en place : os.walk parcourt alors les sous-dossiers dans l'ordre
        subdirectories.sort()
        for name in sorted(filenames):
            if os.path.splitext(name)[1].lower() in EXTENSIONS:
                yield os.path.join(directory, name)


# Regroupe les images par dossier relatif a root ("" pour la racine).
def group_by_folder(root):
    groups = {}
    for path in image_files(root):
        relative = os.path.relpath(path, root)
        folder = os.path.dirname(relative)
        groups.setdefault(folder, []).append(path)
    return groups


# Retrouve ou cree la chaine de categories correspondant au chemin `parts`
# (une categorie par niveau) et renvoie la categorie la plus profonde.
def ensure_category(user, parts):
    parent_id = None
    for part in parts:
        category = Category.query.filter_by(user_id=user.id, parent_id=parent_id, name=part).first()
        if category is None:
            category = Category(user_id=user.id, parent_id=parent_id, name=part[:120])
            db.session.add(category)
            db.session.flush()  # attribue l'id, utilise comme parent au niveau suivant
        parent_id = category.id
    return db.session.get(Category, parent_id)


# Renvoie le compte associe a l'adresse ; le cree si un mot de passe est
# fourni, sinon arrete le script.
def get_user(email, password):
    user = User.query.filter_by(email=email.lower()).first()
    if user is not None:
        return user
    if not password:
        sys.exit(
            "Aucun compte avec cette adresse. Relancez avec --password pour le creer, "
            "ou inscrivez-vous depuis l'application."
        )
    user = User(email=email.lower(), name=email.split("@")[0][:80])
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    print(f"Compte cree : {email}")
    return user


# Telecharge (ou reutilise le cache local de) un jeu Kaggle et renvoie son
# dossier ; kagglehub est importe ici car il n'est utile que dans ce cas.
def download(dataset):
    try:
        import kagglehub
    except ImportError:
        sys.exit("kagglehub n'est pas installe : pip install kagglehub")

    print(f"Telechargement du jeu {dataset} (plusieurs minutes la premiere fois)...")
    return kagglehub.dataset_download(dataset)


# Point d'entree : lit les options, prepare le dossier source et le compte,
# puis importe les images dossier par dossier.
def main():
    parser = argparse.ArgumentParser(description="Importe un dossier d'images dans la galerie.")
    parser.add_argument("--email", required=True, help="compte destinataire")
    parser.add_argument("--password", help="cree le compte s'il n'existe pas")
    parser.add_argument("--dataset", default="mcpython/ghim-10k", help="reference Kaggle")
    parser.add_argument("--path", help="dossier local (sinon telechargement Kaggle)")
    parser.add_argument("--category", default="GHIM-10K", help="categorie racine creee")
    parser.add_argument("--limit", type=int, default=40, help="images par sous-dossier")
    parser.add_argument("--all", action="store_true", help="importer toutes les images")
    parser.add_argument("--refresh", action="store_true", help="reimporter les images deja presentes")
    args = parser.parse_args()

    root = args.path or download(args.dataset)
    if not os.path.isdir(root):
        sys.exit(f"Dossier introuvable : {root}")
    print(f"Dossier source : {root}")

    app = create_app()
    with app.app_context():
        user = get_user(args.email, args.password)

        # origines deja importees : permet de relancer l'import sans doublons
        known = {
            origin
            for (origin,) in db.session.query(Photo.origin)
            .filter(Photo.user_id == user.id, Photo.origin.isnot(None))
            .all()
        }

        groups = group_by_folder(root)
        if not groups:
            sys.exit("Aucune image trouvee dans ce dossier.")

        imported = skipped = failed = 0
        pending = 0  # images ajoutees depuis le dernier commit

        for folder in sorted(groups):
            paths = groups[folder]
            # categorie racine puis un niveau par sous-dossier (separateurs Windows normalises)
            parts = [args.category] + [part for part in folder.replace("\\", "/").split("/") if part not in ("", ".")]
            category = ensure_category(user, parts)
            db.session.commit()

            limit = len(paths) if args.all else min(len(paths), args.limit)
            print(f"\n[{folder or '.'}] {len(paths)} image(s), {limit} a importer -> categorie #{category.id}")

            for index, path in enumerate(paths[:limit], start=1):
                relative = os.path.relpath(path, root).replace("\\", "/")
                # identifiant stable de l'image source, stocke dans Photo.origin
                origin = f"{args.dataset}/{relative}"
                if origin in known and not args.refresh:
                    skipped += 1
                    continue

                try:
                    with open(path, "rb") as handle:
                        image = load_image(handle, path)
                    store_photo(
                        user,
                        image,
                        os.path.splitext(os.path.basename(path))[0][:200],
                        category.id,
                        origin=origin,
                    )
                except (ValueError, OSError) as exc:
                    failed += 1
                    print(f"  ! {relative} : {exc}")
                    # annule les ajouts non commites du lot en cours
                    db.session.rollback()
                    continue

                imported += 1
                pending += 1
                known.add(origin)
                # commit par lots : plus rapide qu'un commit par image
                if pending >= BATCH_SIZE:
                    db.session.commit()
                    pending = 0
                if index % 10 == 0 or index == limit:
                    print(f"  {index}/{limit}...", end="\r", flush=True)

            # fin du dossier : enregistre le dernier lot incomplet
            db.session.commit()
            pending = 0

        db.session.commit()
        total = db.session.query(Photo).filter(Photo.user_id == user.id).count()
        print(f"\nTermine : {imported} importee(s), {skipped} deja presente(s), {failed} en erreur.")
        print(f"La galerie contient {total} image(s).")


if __name__ == "__main__":
    main()
