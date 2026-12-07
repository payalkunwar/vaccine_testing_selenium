"""MongoDB connection, health checks, indexes, and collection helpers."""

import logging
from datetime import datetime, timezone
from flask import current_app
from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)


class DatabaseUnavailableError(RuntimeError):
    """Raised when MongoDB cannot be reached or queried."""


def init_db(app):
    """Initialize MongoClient on the Flask app and verify connectivity if possible."""
    uri = app.config["MONGO_URI"]
    timeout_ms = app.config.get("MONGO_SERVER_SELECTION_TIMEOUT_MS", 5000)

    client = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms)
    app.extensions["mongo_client"] = client
    app.extensions["db_connected"] = False

    try:
        client.admin.command("ping")
        db = client[app.config["MONGO_DB_NAME"]]
        ensure_indexes(db)
        app.extensions["db_connected"] = True
        logger.info("Connected to MongoDB database '%s'.", app.config["MONGO_DB_NAME"])
    except PyMongoError as exc:
        logger.error("MongoDB connection failed during startup: %s", exc)


def get_client() -> MongoClient:
    """Return the configured MongoClient from the current Flask app."""
    return current_app.extensions["mongo_client"]


def get_db():
    """Return the active MongoDB database after verifying connectivity."""
    client = get_client()
    try:
        client.admin.command("ping")
    except PyMongoError as exc:
        logger.error("MongoDB ping failed: %s", exc)
        raise DatabaseUnavailableError("Database service is currently unavailable.") from exc
    return client[current_app.config["MONGO_DB_NAME"]]


def check_db_connection() -> bool:
    """Return True if MongoDB responds to ping, False otherwise."""
    try:
        get_client().admin.command("ping")
        return True
    except PyMongoError:
        return False


def ensure_indexes(db):
    """Create non-destructive indexes on accounts, users, and schedule collections."""
    # Accounts collection for user & admin authentication
    db["accounts"].create_index([("email", ASCENDING)], unique=True, name="idx_accounts_email")
    db["accounts"].create_index([("userId", ASCENDING)], unique=True, name="idx_accounts_user_id")

    # Users (bookings) collection — sparse unique index on bookingId preserves legacy records
    db["users"].create_index(
        [("bookingId", ASCENDING)],
        unique=True,
        sparse=True,
        name="idx_users_booking_id",
    )
    db["users"].create_index([("accountId", ASCENDING)], name="idx_users_account_id")
    db["users"].create_index([("status", ASCENDING)], name="idx_users_status")

    # Schedule (hospitals) collection
    db["schedule"].create_index([("Address", ASCENDING)], name="idx_schedule_address")


def normalize_booking_record(doc: dict) -> dict:
    """Convert a MongoDB booking document into a backward-compatible JSON-safe dict."""
    if not doc:
        return {}
    suggested = doc.get("suggestedHospital")
    scheduled_time = doc.get("scheduledTime")

    status = doc.get("status")
    if not status:
        if suggested and suggested not in (
            "No hospital in your city",
            "No slot available",
            "No slot available in your city",
            "Not Assigned Yet",
        ):
            status = "scheduled"
        elif suggested:
            status = "unassigned"
        else:
            status = "pending"

    return {
        "bookingId": doc.get("bookingId") or str(doc.get("_id", "")),
        "accountId": doc.get("accountId", ""),
        "fullName": doc.get("fullName", ""),
        "email": doc.get("email", ""),
        "dob": doc.get("dob", ""),
        "category": (doc.get("category") or "").lower(),
        "vaccine": doc.get("vaccine", ""),
        "city": doc.get("city", ""),
        "suggestedHospital": suggested or "Not Assigned Yet",
        "scheduledTime": scheduled_time or "-",
        "slotReason": doc.get("slotReason", ""),
        "status": status,
        "createdAt": doc.get("createdAt", ""),
        "updatedAt": doc.get("updatedAt", ""),
        "isLegacy": "accountId" not in doc,
    }


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()
