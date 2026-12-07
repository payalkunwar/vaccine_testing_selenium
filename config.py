"""Application configuration loaded from environment variables."""

import os
import secrets
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Base configuration for Vaccine Scheduler Optimizer."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "vaccine")
    MONGO_SERVER_SELECTION_TIMEOUT_MS = int(
        os.environ.get("MONGO_SERVER_SELECTION_TIMEOUT_MS", "5000")
    )

    FLASK_DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    PORT = int(os.environ.get("PORT", "5000"))
    HOST = os.environ.get("HOST", "127.0.0.1")

    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://127.0.0.1:5000,http://localhost:5000")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME_MINUTES = int(
        os.environ.get("SESSION_LIFETIME_MINUTES", "120")
    )

    # Admin bootstrap (used only by explicit CLI or opt-in env flag)
    ADMIN_NAME = os.environ.get("ADMIN_NAME", "")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
    AUTO_BOOTSTRAP_ADMIN = os.environ.get("AUTO_BOOTSTRAP_ADMIN", "false").lower() == "true"

    TESTING = False
