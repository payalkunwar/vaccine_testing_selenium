"""Unified Flask application factory for Vaccine Scheduler Optimizer."""

from __future__ import annotations

from datetime import timedelta
import logging
import os

from flask import Flask, jsonify, render_template, request, session
from flask_cors import CORS

from admin import admin_bp
from auth import auth_bp, bootstrap_admin_from_env
from config import Config
from db import init_db
from user_routes import user_bp

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app(config_override: dict | None = None) -> Flask:
    """Create and configure the unified Flask application."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)

    if config_override:
        app.config.update(config_override)

    app.permanent_session_lifetime = timedelta(
        minutes=int(app.config.get("PERMANENT_SESSION_LIFETIME_MINUTES", 120))
    )

    if not os.environ.get("SECRET_KEY") and not app.config.get("TESTING"):
        logger.warning(
            "SECRET_KEY is not set in environment; generated an ephemeral key for this process."
        )

    origins_raw = app.config.get("CORS_ORIGINS", "")
    allowed_origins = [o.strip() for o in origins_raw.split(",") if o.strip()]
    if allowed_origins:
        CORS(app, resources={r"/api/*": {"origins": allowed_origins}}, supports_credentials=True)

    init_db(app)
    bootstrap_admin_from_env(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_session_user():
        return {
            "session_user": {
                "userId": session.get("user_id"),
                "fullName": session.get("full_name"),
                "email": session.get("email"),
                "role": session.get("role"),
            }
            if session.get("user_id")
            else None
        }

    @app.route("/favicon.ico")
    def favicon():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
            'fill="none" stroke="#0f5c5e" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/>'
            '<path d="M9 12h6"/><path d="M12 9v6"/></svg>'
        )
        return svg, 200, {"Content-Type": "image/svg+xml"}

    _register_error_handlers(app)
    return app


def _register_error_handlers(app: Flask) -> None:
    """Register uniform JSON/HTML error handlers without leaking internal details."""

    def _error_response(code: int, message: str):
        if request.path.startswith("/api/"):
            return jsonify({"status": "error", "message": message}), code
        return render_template("error.html", code=code, message=message), code

    @app.errorhandler(400)
    def bad_request(_err):
        return _error_response(400, "Bad request.")

    @app.errorhandler(401)
    def unauthorized(_err):
        return _error_response(401, "Authentication required.")

    @app.errorhandler(403)
    def forbidden(_err):
        return _error_response(403, "You do not have permission to access this resource.")

    @app.errorhandler(404)
    def not_found(_err):
        return _error_response(404, "The requested resource was not found.")

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return _error_response(405, "Method not allowed.")

    @app.errorhandler(500)
    def internal_error(err):
        logger.exception("Unhandled internal server error: %s", err)
        return _error_response(500, "An internal server error occurred.")


if __name__ == "__main__":
    application = create_app()
    application.run(
        host=application.config["HOST"],
        port=application.config["PORT"],
        debug=application.config["FLASK_DEBUG"],
    )
