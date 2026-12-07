"""Authentication, session management, and role-based access control."""

from __future__ import annotations

from functools import wraps
import logging
import re
import uuid

from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pymongo.errors import DuplicateKeyError, PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

from db import DatabaseUnavailableError, get_db, utc_now_iso

logger = logging.getLogger(__name__)

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def is_valid_email(email: str) -> bool:
    """Validate email format."""
    return bool(email and len(email) <= 254 and EMAIL_REGEX.match(email))


def _is_api_request() -> bool:
    """Return True when the request targets an API endpoint or expects JSON."""
    if request.path.startswith("/api/"):
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best == "application/json" and (
        request.accept_mimetypes["application/json"]
        > request.accept_mimetypes["text/html"]
    )


def get_current_account():
    """Fetch the currently authenticated account document from MongoDB, or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    try:
        db = get_db()
        account = db["accounts"].find_one({"userId": user_id}, {"_id": 0, "passwordHash": 0})
        return account
    except (DatabaseUnavailableError, PyMongoError):
        return None


def login_required(view_func):
    """Protect routes requiring an authenticated user or admin session."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            if _is_api_request():
                return (
                    jsonify({"status": "error", "message": "Authentication required."}),
                    401,
                )
            return redirect(url_for("auth.login_page", next=request.path))

        try:
            db = get_db()
            account = db["accounts"].find_one({"userId": user_id}, {"_id": 0, "userId": 1, "role": 1})
        except DatabaseUnavailableError as exc:
            if _is_api_request():
                return jsonify({"status": "error", "message": str(exc)}), 503
            return render_template("error.html", code=503, message=str(exc)), 503

        if not account:
            session.clear()
            if _is_api_request():
                return (
                    jsonify({"status": "error", "message": "Session expired or invalid."}),
                    401,
                )
            return redirect(url_for("auth.login_page"))

        return view_func(*args, **kwargs)

    return wrapper


def admin_required(view_func):
    """Protect routes requiring an authenticated admin session."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            if _is_api_request():
                return (
                    jsonify({"status": "error", "message": "Admin authentication required."}),
                    401,
                )
            return redirect(url_for("auth.admin_login_page"))

        try:
            db = get_db()
            account = db["accounts"].find_one(
                {"userId": user_id}, {"_id": 0, "userId": 1, "role": 1}
            )
        except DatabaseUnavailableError as exc:
            if _is_api_request():
                return jsonify({"status": "error", "message": str(exc)}), 503
            return render_template("error.html", code=503, message=str(exc)), 503

        if not account:
            session.clear()
            if _is_api_request():
                return (
                    jsonify({"status": "error", "message": "Session expired or invalid."}),
                    401,
                )
            return redirect(url_for("auth.admin_login_page"))

        if account.get("role") != "admin":
            if _is_api_request():
                return (
                    jsonify({"status": "error", "message": "Admin privileges required."}),
                    403,
                )
            return redirect(url_for("auth.admin_login_page", error="Admin privileges required."))

        return view_func(*args, **kwargs)

    return wrapper


def _establish_session(account: dict):
    """Populate a clean Flask session for an authenticated account."""
    session.clear()
    session.permanent = True
    session["user_id"] = account["userId"]
    session["email"] = account["email"]
    session["full_name"] = account["fullName"]
    session["role"] = account["role"]


def create_account_record(
    db, full_name: str, email: str, password: str, role: str = "user"
) -> dict:
    """Insert a new hashed account record into the `accounts` collection."""
    now = utc_now_iso()
    doc = {
        "userId": str(uuid.uuid4()),
        "fullName": full_name.strip(),
        "email": email.strip().lower(),
        "passwordHash": generate_password_hash(password),
        "role": role,
        "createdAt": now,
        "updatedAt": now,
    }
    db["accounts"].insert_one(doc)
    return {
        "userId": doc["userId"],
        "fullName": doc["fullName"],
        "email": doc["email"],
        "role": doc["role"],
        "createdAt": doc["createdAt"],
    }


def bootstrap_admin_from_env(app):
    """Optionally create the initial admin account from environment variables."""
    if not app.config.get("AUTO_BOOTSTRAP_ADMIN"):
        return
    email = (app.config.get("ADMIN_EMAIL") or "").strip().lower()
    password = app.config.get("ADMIN_PASSWORD") or ""
    name = (app.config.get("ADMIN_NAME") or "System Admin").strip()
    if not email or not password:
        logger.warning("AUTO_BOOTSTRAP_ADMIN is true, but ADMIN_EMAIL or ADMIN_PASSWORD is empty.")
        return
    if not is_valid_email(email) or len(password) < 8:
        logger.warning("Skipping env admin bootstrap: invalid ADMIN_EMAIL or password < 8 chars.")
        return

    try:
        client = app.extensions["mongo_client"]
        db = client[app.config["MONGO_DB_NAME"]]
        existing = db["accounts"].find_one({"email": email})
        if not existing:
            create_account_record(db, name, email, password, role="admin")
            logger.info("Bootstrapped initial admin account for %s.", email)
    except PyMongoError as exc:
        logger.error("Failed to bootstrap admin account: %s", exc)


# ---------------- HTML Auth Pages ----------------


@auth_bp.route("/register", methods=["GET"])
def register_page():
    if session.get("user_id") and session.get("role") == "user":
        return redirect(url_for("user.dashboard_page"))
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET"])
def login_page():
    if session.get("user_id"):
        if session.get("role") == "admin":
            return redirect(url_for("admin.admin_panel"))
        return redirect(url_for("user.dashboard_page"))
    return render_template("login.html")


@auth_bp.route("/admin/login", methods=["GET"])
def admin_login_page():
    if session.get("user_id") and session.get("role") == "admin":
        return redirect(url_for("admin.admin_panel"))
    return render_template("admin_login.html")


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout_page():
    session.clear()
    return redirect(url_for("auth.login_page"))


# ---------------- JSON Auth APIs ----------------


@auth_bp.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "message": "Invalid JSON payload."}), 400

    full_name = str(data.get("fullName") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")
    confirm_password = str(data.get("confirmPassword") or "")

    if not full_name or len(full_name) < 2:
        return (
            jsonify({"status": "error", "message": "Full name must be at least 2 characters."}),
            400,
        )
    if not is_valid_email(email):
        return (
            jsonify({"status": "error", "message": "Please enter a valid email address."}),
            400,
        )
    if len(password) < 8:
        return (
            jsonify({"status": "error", "message": "Password must be at least 8 characters."}),
            400,
        )
    if password != confirm_password:
        return (
            jsonify({"status": "error", "message": "Passwords do not match."}),
            400,
        )

    try:
        db = get_db()
        if db["accounts"].find_one({"email": email}, {"_id": 1}):
            return (
                jsonify({"status": "error", "message": "An account with this email already exists."}),
                409,
            )
        account = create_account_record(db, full_name, email, password, role="user")
    except DuplicateKeyError:
        return (
            jsonify({"status": "error", "message": "An account with this email already exists."}),
            409,
        )
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error during user registration: %s", exc)
        return jsonify({"status": "error", "message": "Unable to complete registration."}), 500

    _establish_session(account)
    return (
        jsonify({
            "status": "success",
            "message": "Registration successful.",
            "user": account,
        }),
        201,
    )


@auth_bp.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "message": "Invalid JSON payload."}), 400

    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")

    if not is_valid_email(email) or not password:
        return (
            jsonify({"status": "error", "message": "Email and password are required."}),
            400,
        )

    try:
        db = get_db()
        account = db["accounts"].find_one({"email": email})
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error during user login: %s", exc)
        return jsonify({"status": "error", "message": "Unable to process login."}), 500

    if not account or not check_password_hash(account.get("passwordHash", ""), password):
        return (
            jsonify({"status": "error", "message": "Invalid email or password."}),
            401,
        )

    _establish_session(account)
    redirect_to = url_for("admin.admin_panel") if account["role"] == "admin" else url_for("user.dashboard_page")
    return jsonify({
        "status": "success",
        "message": "Login successful.",
        "redirectTo": redirect_to,
        "user": {
            "userId": account["userId"],
            "fullName": account["fullName"],
            "email": account["email"],
            "role": account["role"],
        },
    })


@auth_bp.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "message": "Invalid JSON payload."}), 400

    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")

    if not is_valid_email(email) or not password:
        return (
            jsonify({"status": "error", "message": "Admin email and password are required."}),
            400,
        )

    try:
        db = get_db()
        account = db["accounts"].find_one({"email": email})
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error during admin login: %s", exc)
        return jsonify({"status": "error", "message": "Unable to process login."}), 500

    if not account or not check_password_hash(account.get("passwordHash", ""), password):
        return (
            jsonify({"status": "error", "message": "Invalid admin credentials."}),
            401,
        )

    if account.get("role") != "admin":
        return (
            jsonify({"status": "error", "message": "Access denied: admin privileges required."}),
            403,
        )

    _establish_session(account)
    return jsonify({
        "status": "success",
        "message": "Admin login successful.",
        "redirectTo": url_for("admin.admin_panel"),
        "user": {
            "userId": account["userId"],
            "fullName": account["fullName"],
            "email": account["email"],
            "role": account["role"],
        },
    })


@auth_bp.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"status": "success", "message": "Logged out successfully."})


@auth_bp.route("/api/auth/me", methods=["GET"])
@login_required
def api_me():
    account = get_current_account()
    if not account:
        return jsonify({"status": "error", "message": "Account not found."}), 404
    return jsonify({"status": "success", "user": account})
