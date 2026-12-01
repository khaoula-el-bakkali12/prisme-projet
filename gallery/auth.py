# Blueprint d'authentification : gere les comptes utilisateurs et stocke
# l'identifiant de l'utilisateur connecte dans la session Flask (cookie signe).
"""Inscription, connexion et deconnexion (sessions Flask)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .extensions import db
from .models import User

bp = Blueprint("auth", __name__)

# Longueur minimale exigee pour un mot de passe
MIN_PASSWORD = 6


# Inscription : GET affiche le formulaire, POST valide les champs, cree le compte
# et connecte directement le nouvel utilisateur.
@bp.route("/inscription", methods=["GET", "POST"])
def register():
    # Deja connecte : inutile de s'inscrire, on renvoie vers la galerie
    if session.get("user_id"):
        return redirect(url_for("pages.gallery"))

    if request.method == "POST":
        # Lecture des champs ; l'e-mail est normalise (espaces, minuscules) pour l'unicite
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirmation = request.form.get("password_confirm") or ""

        # Toutes les erreurs sont collectees pour etre affichees en une seule fois
        errors = []
        if not name:
            errors.append("Le nom est obligatoire.")
        # Verification sommaire : un "@" et un point dans la partie domaine
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append("Adresse e-mail invalide.")
        if len(password) < MIN_PASSWORD:
            errors.append(f"Le mot de passe doit contenir au moins {MIN_PASSWORD} caractères.")
        if password != confirmation:
            errors.append("Les deux mots de passe ne correspondent pas.")
        # Requete en base seulement si le formulaire est par ailleurs valide
        if not errors and User.query.filter_by(email=email).first():
            errors.append("Un compte existe déjà avec cette adresse.")

        if errors:
            for message in errors:
                flash(message, "error")
            # Formulaire reaffiche avec les valeurs saisies (sauf mots de passe), code 400
            return render_template("register.html", name=name, email=email), 400

        # Creation du compte : nom tronque a la taille de la colonne, mot de passe hache
        user = User(email=email, name=name[:80])
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # Session reinitialisee avant connexion (evite la fixation de session)
        session.clear()
        session["user_id"] = user.id
        return redirect(url_for("pages.gallery"))

    return render_template("register.html")


# Connexion : verifie l'e-mail et le mot de passe puis ouvre la session.
@bp.route("/connexion", methods=["GET", "POST"])
def login():
    # Deja connecte : redirection directe vers la galerie
    if session.get("user_id"):
        return redirect(url_for("pages.gallery"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()

        # Message volontairement identique que l'e-mail ou le mot de passe soit faux
        if user is None or not user.check_password(password):
            flash("Adresse ou mot de passe incorrect.", "error")
            return render_template("login.html", email=email), 401

        session.clear()
        session["user_id"] = user.id
        # Retour vers la page demandee avant la connexion (parametre ?next=...)
        target = request.args.get("next") or url_for("pages.gallery")
        # Protection contre les redirections ouvertes : seuls les chemins locaux sont acceptes
        # ("//domaine" serait interprete comme une URL externe par le navigateur)
        if not target.startswith("/") or target.startswith("//"):
            target = url_for("pages.gallery")
        return redirect(target)

    return render_template("login.html")


# Deconnexion : en POST uniquement pour qu'un simple lien externe ne puisse pas la declencher.
@bp.route("/deconnexion", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
