"""
AuthController — routes d'authentification.
Aucune logique métier : délègue tout à UserService.
"""
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from app.services.user_service import UserService
from app.dto.data_dto import UserLoginDTO, UserCreateDTO

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def login_required(f):
    """Décorateur de protection des routes."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Veuillez vous connecter.", "warning")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        dto = UserLoginDTO(
            username=request.form.get("username", "").strip(),
            password=request.form.get("password", ""),
        )
        user = UserService.authenticate(dto)
        if user:
            session["user_id"] = user.id
            session["username"] = user.username
            session["is_admin"] = user.is_admin
            flash(f"Bienvenue, {user.username} !", "success")
            return redirect(url_for("dashboard.index"))
        else:
            flash("Identifiants incorrects.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        dto = UserCreateDTO(
            username=request.form.get("username", "").strip(),
            email=request.form.get("email", "").strip(),
            password=request.form.get("password", ""),
        )
        try:
            UserService.register(dto)
            flash("Compte créé avec succès. Connectez-vous.", "success")
            return redirect(url_for("auth.login"))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template("auth/register.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("Vous êtes déconnecté.", "info")
    return redirect(url_for("auth.login"))
