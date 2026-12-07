"""User-facing frontend and booking API routes."""

from __future__ import annotations

from datetime import date, datetime
import logging
import re
import uuid

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, current_app, jsonify, render_template, request, session
from pymongo.errors import PyMongoError

from auth import get_current_account, login_required
from db import (
    DatabaseUnavailableError,
    check_db_connection,
    get_db,
    normalize_booking_record,
    utc_now_iso,
)
from scheduler import (
    HOSPITAL_LIMITS,
    PRIORITY_ORDER,
    VACCINES_BY_CATEGORY,
    build_hospital_capacity_summary,
    find_city_hospitals,
    initialize_hospital_state,
    schedule_single_booking,
)

logger = logging.getLogger(__name__)

user_bp = Blueprint("user", __name__)


def _parse_and_validate_booking(data: dict) -> tuple[dict | None, str | None]:
    """Validate and sanitize booking payload against an explicit field allowlist."""
    if not isinstance(data, dict):
        return None, "Invalid JSON payload."

    full_name = str(data.get("fullName") or "").strip()
    dob_str = str(data.get("dob") or "").strip()
    category = str(data.get("category") or "").strip().lower()
    vaccine = str(data.get("vaccine") or "").strip()
    city = str(data.get("city") or "").strip()

    if len(full_name) < 2 or len(full_name) > 120:
        return None, "Full name must be between 2 and 120 characters."

    if not dob_str:
        return None, "Date of birth is required."
    try:
        dob_date = datetime.strptime(dob_str, "%Y-%m-%d").date()
    except ValueError:
        return None, "Date of birth must be in YYYY-MM-DD format."

    today = date.today()
    if dob_date > today:
        return None, "Date of birth cannot be in the future."
    if dob_date.year < 1900:
        return None, "Date of birth must be on or after 1900-01-01."

    if category not in PRIORITY_ORDER:
        allowed = ", ".join(PRIORITY_ORDER)
        return None, f"Invalid category '{category}'. Allowed categories: {allowed}."

    allowed_vaccines = VACCINES_BY_CATEGORY.get(category, [])
    if not vaccine or vaccine not in allowed_vaccines:
        return (
            None,
            f"Invalid vaccine '{vaccine}' for category '{category}'.",
        )

    if len(city) < 2 or len(city) > 80:
        return None, "City must be between 2 and 80 characters."

    auto_schedule = data.get("autoSchedule", True)
    if not isinstance(auto_schedule, bool):
        return None, "autoSchedule must be a boolean."

    return {
        "fullName": full_name,
        "dob": dob_str,
        "category": category,
        "vaccine": vaccine,
        "city": city,
        "autoSchedule": auto_schedule,
    }, None


def _find_booking_doc(db, booking_identifier: str):
    """Find a booking by `bookingId` UUID or legacy MongoDB `_id`."""
    doc = db["users"].find_one({"bookingId": booking_identifier})
    if doc:
        return doc
    try:
        oid = ObjectId(booking_identifier)
        return db["users"].find_one({"_id": oid})
    except (InvalidId, TypeError):
        return None


# ---------------- Frontend Pages ----------------


@user_bp.route("/")
def welcome():
    return render_template("welcome.html")


@user_bp.route("/dashboard")
@login_required
def dashboard_page():
    return render_template("dashboard.html")


@user_bp.route("/book")
@user_bp.route("/index.html")
@login_required
def book_page():
    account = get_current_account() or {}
    return render_template("index.html", default_full_name=account.get("fullName", ""))


@user_bp.route("/result")
@user_bp.route("/hospital.html")
@user_bp.route("/result/<booking_id>")
@login_required
def result_page(booking_id: str | None = None):
    return render_template("hospital.html", booking_id=booking_id or "")


# ---------------- Health & Metadata APIs ----------------


@user_bp.route("/api/health")
def health_check():
    connected = check_db_connection()
    if not connected:
        return (
            jsonify({"status": "error", "database": "unavailable"}),
            503,
        )
    return jsonify({
        "status": "ok",
        "database": "connected",
        "databaseName": current_app.config["MONGO_DB_NAME"],
    })


@user_bp.route("/api/metadata")
def get_metadata():
    return jsonify({
        "status": "success",
        "priorityOrder": PRIORITY_ORDER,
        "hospitalLimits": HOSPITAL_LIMITS,
        "vaccinesByCategory": VACCINES_BY_CATEGORY,
    })


def _extract_city_options(hospitals: list[dict]) -> list[str]:
    """Derive clean city/locality suggestions directly from hospital Address fields."""
    seen: dict[str, str] = {}
    skip_prefixes = ("plot", "sector", "road", "opp", "near", "row", "1st", "first", "gul", "s.m.s", "thane")
    for h in hospitals:
        explicit_city = str(h.get("City") or "").strip()
        if explicit_city:
            seen.setdefault(explicit_city.lower(), explicit_city)
        address = str(h.get("Address") or "")
        for part in address.split(","):
            token = re.split(r"[–\-]\s*\d{5,6}", part)[0].strip()
            if not token or len(token) < 3 or any(ch.isdigit() for ch in token):
                continue
            low = token.lower()
            if low.startswith(skip_prefixes):
                continue
            seen.setdefault(low, token)
    return sorted(seen.values(), key=str.lower)


@user_bp.route("/api/hospitals/available", methods=["GET"])
@login_required
def available_hospitals():
    """Return real hospital availability and city options for authenticated users."""
    city_filter = (request.args.get("city") or "").strip()
    try:
        db = get_db()
        hospitals = list(db["schedule"].find({}, {"_id": 0}))
        all_users = list(db["users"].find({}))
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Failed to fetch hospital availability: %s", exc)
        return jsonify({"status": "error", "message": "Unable to load hospital availability."}), 500

    cities = _extract_city_options(hospitals)
    filtered = find_city_hospitals(city_filter, hospitals) if city_filter else hospitals
    hospital_capacity, _ = initialize_hospital_state(hospitals, all_users)
    summary = build_hospital_capacity_summary(filtered, hospital_capacity)

    return jsonify({
        "status": "success",
        "cities": cities,
        "hospitals": summary,
    })


# ---------------- Booking APIs ----------------


@user_bp.route("/api/my-bookings", methods=["GET"])
@login_required
def my_bookings():
    account_id = session["user_id"]
    try:
        db = get_db()
        docs = list(db["users"].find({"accountId": account_id}).sort("createdAt", -1))
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Failed to fetch user bookings: %s", exc)
        return jsonify({"status": "error", "message": "Unable to load bookings."}), 500

    bookings = [normalize_booking_record(d) for d in docs]
    return jsonify({"status": "success", "bookings": bookings})


@user_bp.route("/api/book", methods=["POST"])
@login_required
def book_slot():
    raw_data = request.get_json(silent=True)
    validated, error_msg = _parse_and_validate_booking(raw_data)
    if error_msg:
        return jsonify({"status": "error", "message": error_msg}), 400

    account_id = session["user_id"]
    user_email = session.get("email", "")
    auto_schedule = validated.pop("autoSchedule")

    try:
        db = get_db()

        # Prevent duplicate active bookings for the same account, vaccine, category, and city
        existing_active = db["users"].find_one({
            "accountId": account_id,
            "vaccine": validated["vaccine"],
            "category": validated["category"],
            "city": {"$regex": f"^{re.escape(validated['city'])}$", "$options": "i"},
            "status": {"$in": ["pending", "scheduled"]},
        })
        if existing_active:
            return (
                jsonify({
                    "status": "error",
                    "message": "An active booking for this vaccine and city already exists.",
                }),
                409,
            )

        now = utc_now_iso()
        booking_doc = {
            "bookingId": str(uuid.uuid4()),
            "accountId": account_id,
            "email": user_email,
            **validated,
            "suggestedHospital": "Not Assigned Yet",
            "scheduledTime": "-",
            "slotReason": "Awaiting priority queue scheduling.",
            "status": "pending",
            "createdAt": now,
            "updatedAt": now,
        }

        if auto_schedule:
            hospitals = list(db["schedule"].find({}, {"_id": 0}))
            existing_users = list(db["users"].find({}))
            assignment = schedule_single_booking(booking_doc, hospitals, existing_users)
            booking_doc.update(assignment)

        db["users"].insert_one(booking_doc)
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Failed to create booking: %s", exc)
        return jsonify({"status": "error", "message": "Failed to save booking."}), 500

    normalized = normalize_booking_record(booking_doc)
    return (
        jsonify({
            "status": "success",
            "message": "Booking submitted successfully.",
            "bookingId": normalized["bookingId"],
            "fullName": normalized["fullName"],
            "booking": normalized,
        }),
        201,
    )


@user_bp.route("/api/bookings/<string:booking_id>", methods=["GET"])
@login_required
def get_booking(booking_id: str):
    try:
        db = get_db()
        doc = _find_booking_doc(db, booking_id)
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error retrieving booking %s: %s", booking_id, exc)
        return jsonify({"status": "error", "message": "Unable to retrieve booking."}), 500

    if not doc:
        return jsonify({"status": "error", "message": "Booking not found."}), 404

    if doc.get("accountId") != session["user_id"] and session.get("role") != "admin":
        return jsonify({"status": "error", "message": "Access denied."}), 403

    return jsonify({"status": "success", "booking": normalize_booking_record(doc)})


@user_bp.route("/api/bookings/<string:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id: str):
    try:
        db = get_db()
        doc = _find_booking_doc(db, booking_id)
        if not doc:
            return jsonify({"status": "error", "message": "Booking not found."}), 404

        if doc.get("accountId") != session["user_id"] and session.get("role") != "admin":
            return jsonify({"status": "error", "message": "Access denied."}), 403

        if doc.get("status") == "cancelled":
            return jsonify({"status": "error", "message": "Booking is already cancelled."}), 400

        db["users"].update_one(
            {"_id": doc["_id"]},
            {
                "$set": {
                    "status": "cancelled",
                    "updatedAt": utc_now_iso(),
                }
            },
        )
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error cancelling booking %s: %s", booking_id, exc)
        return jsonify({"status": "error", "message": "Unable to cancel booking."}), 500

    return jsonify({"status": "success", "message": "Booking cancelled."})


@user_bp.route("/api/bookings/claim", methods=["POST"])
@login_required
def claim_legacy_bookings():
    """Safely link unowned legacy bookings after multi-field verification.

    Requires exact match on the authenticated user's fullName PLUS dob, city, and vaccine,
    preventing anyone from claiming another user's bookings using only a name.
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "message": "Invalid JSON payload."}), 400

    dob = str(data.get("dob") or "").strip()
    city = str(data.get("city") or "").strip()
    vaccine = str(data.get("vaccine") or "").strip()

    if not dob or not city or not vaccine:
        return (
            jsonify({
                "status": "error",
                "message": "Date of birth, city, and vaccine are required to verify legacy bookings.",
            }),
            400,
        )

    account_id = session["user_id"]
    account_name = session.get("full_name", "").strip()
    account_email = session.get("email", "")

    try:
        db = get_db()
        candidates = list(
            db["users"].find({
                "accountId": {"$exists": False},
                "dob": dob,
                "vaccine": vaccine,
            })
        )

        matched_ids = []
        for doc in candidates:
            if (
                str(doc.get("fullName", "")).strip().lower() == account_name.lower()
                and str(doc.get("city", "")).strip().lower() == city.lower()
            ):
                matched_ids.append(doc["_id"])

        if not matched_ids:
            return (
                jsonify({
                    "status": "error",
                    "message": "No unlinked legacy booking matched your verified details.",
                }),
                404,
            )

        now = utc_now_iso()
        for oid in matched_ids:
            existing_doc = db["users"].find_one({"_id": oid})
            booking_id = existing_doc.get("bookingId") or str(uuid.uuid4())
            normalized = normalize_booking_record(existing_doc)
            db["users"].update_one(
                {"_id": oid},
                {
                    "$set": {
                        "bookingId": booking_id,
                        "accountId": account_id,
                        "email": account_email,
                        "status": normalized["status"],
                        "updatedAt": now,
                    }
                },
            )
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error claiming legacy booking: %s", exc)
        return jsonify({"status": "error", "message": "Unable to link booking."}), 500

    return jsonify({
        "status": "success",
        "message": f"Linked {len(matched_ids)} legacy booking(s) to your account.",
        "linkedCount": len(matched_ids),
    })


@user_bp.route("/api/getUser/<string:fullName>", methods=["GET"])
@login_required
def get_user(fullName: str):
    """Backward-compatible booking lookup scoped strictly to the logged-in user (or admin)."""
    try:
        db = get_db()
        query: dict = {"fullName": fullName}
        if session.get("role") != "admin":
            query["accountId"] = session["user_id"]

        user = db["users"].find_one(query, sort=[("createdAt", -1)])
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error fetching user %s: %s", fullName, exc)
        return jsonify({"status": "error", "message": "Unable to retrieve booking."}), 500

    if not user:
        return (
            jsonify({"status": "error", "message": f"Booking for '{fullName}' not found."}),
            404,
        )

    return jsonify(normalize_booking_record(user))
