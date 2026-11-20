"""Inscription, connexion et deconnexion (sessions Flask)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .extensions import db
from .models import User

bp = Blueprint("auth", __name__)

MIN_PASSWORD = 6


@bp.route("/inscription", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("pages.gallery"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirmation = request.form.get("password_confirm") or ""

        errors = []
        if not name:
            errors.append("Le nom est obligatoire.")
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append("Adresse e-mail invalide.")
        if len(password) < MIN_PASSWORD:
            errors.append(f"Le mot de passe doit contenir au moins {MIN_PASSWORD} caractères.")
        if password != confirmation:
            errors.append("Les deux mots de passe ne correspondent pas.")
        if not errors and User.query.filter_by(email=email).first():
            errors.append("Un compte existe déjà avec cette adresse.")

        if errors:
            for message in errors:
                flash(message, "error")
            return render_template("register.html", name=name, email=email), 400

        user = User(email=email, name=name[:80])
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        session.clear()
        session["user_id"] = user.id
        return redirect(url_for("pages.gallery"))

    return render_template("register.html")


@bp.route("/connexion", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("pages.gallery"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(password):
            flash("Adresse ou mot de passe incorrect.", "error")
            return render_template("login.html", email=email), 401

        session.clear()
        session["user_id"] = user.id
        target = request.args.get("next") or url_for("pages.gallery")
        if not target.startswith("/") or target.startswith("//"):
            target = url_for("pages.gallery")
        return redirect(target)

    return render_template("login.html")


@bp.route("/deconnexion", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
