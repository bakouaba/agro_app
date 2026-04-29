"""
Application Factory — pattern Flask recommandé.
Centralise la configuration, l'initialisation DB et l'enregistrement des blueprints.
"""
import os
import logging
from flask import Flask, redirect, url_for

from app.database.config import init_db, check_connection
from app.controllers.auth_controller import auth_bp
from app.controllers.dashboard_controller import dashboard_bp
from app.controllers.data_controller import data_bp


def create_app(config: dict = None) -> Flask:
    """
    Factory Flask.
    Usage : app = create_app()
    """
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # --- Configuration ---
    app.config.update({
        "SECRET_KEY": os.environ.get("SECRET_KEY", "dev-secret-change-in-prod"),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "MAX_CONTENT_LENGTH": 16 * 1024 * 1024,  # 16 MB max upload
    })
    if config:
        app.config.update(config)

    # --- Logging ---
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # --- Base de données ---
    with app.app_context():
        if check_connection():
            init_db()
            app.logger.info("Connexion PostgreSQL établie.")
        else:
            app.logger.error("Impossible de se connecter à PostgreSQL.")

    # --- Blueprints ---
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(data_bp)

    # --- Route racine ---
    @app.route("/")
    def index():
        return redirect(url_for("dashboard.index"))

    # --- Gestion d'erreurs ---
    @app.errorhandler(404)
    def not_found(e):
        from flask import render_template
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(e):
        from flask import render_template
        return render_template("errors/500.html"), 500

    return app
