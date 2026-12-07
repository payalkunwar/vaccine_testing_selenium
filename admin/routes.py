"""Admin blueprint routes for hospital monitoring, user review, and Min-Heap scheduling."""

from __future__ import annotations

import logging
from flask import Blueprint, jsonify, render_template
from pymongo.errors import PyMongoError

from auth import admin_required
from db import DatabaseUnavailableError, get_db, normalize_booking_record, utc_now_iso
from scheduler import (
    build_hospital_capacity_summary,
    initialize_hospital_state,
    schedule_pending_users,
)

logger = logging.getLogger(__name__)

admin_bp = Blueprint("admin", __name__, template_folder="templates")


@admin_bp.route("/admin", methods=["GET"])
@admin_bp.route("/admin/", methods=["GET"])
@admin_required
def admin_panel():
    return render_template("admin.html")


@admin_bp.route("/api/admin/summary", methods=["GET"])
@admin_required
def admin_summary():
    try:
        db = get_db()
        hospitals = list(db["schedule"].find({}, {"_id": 0}))
        all_bookings_raw = list(db["users"].find({}))
        total_accounts = db["accounts"].count_documents({"role": "user"})
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error loading admin summary: %s", exc)
        return jsonify({"status": "error", "message": "Unable to load admin summary."}), 500

    bookings = [normalize_booking_record(b) for b in all_bookings_raw]
    hospital_capacity, _ = initialize_hospital_state(hospitals, all_bookings_raw)
    hospital_summary = build_hospital_capacity_summary(hospitals, hospital_capacity)

    counts = {"scheduled": 0, "pending": 0, "unassigned": 0, "cancelled": 0}
    for b in bookings:
        st = b.get("status", "pending")
        counts[st] = counts.get(st, 0) + 1

    return jsonify({
        "status": "success",
        "stats": {
            "totalRegisteredUsers": total_accounts,
            "totalBookings": len(bookings),
            "totalHospitals": len(hospitals),
            "scheduledCount": counts["scheduled"],
            "pendingCount": counts["pending"],
            "unassignedCount": counts["unassigned"],
            "cancelledCount": counts["cancelled"],
        },
        "hospitalSummary": hospital_summary,
    })


@admin_bp.route("/api/hospitals", methods=["GET"])
@admin_required
def get_hospitals():
    try:
        db = get_db()
        hospitals = list(db["schedule"].find({}, {"_id": 0}))
        all_bookings_raw = list(db["users"].find({}))
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error fetching hospitals: %s", exc)
        return jsonify({"status": "error", "message": "Unable to fetch hospitals."}), 500

    hospital_capacity, _ = initialize_hospital_state(hospitals, all_bookings_raw)
    summary_by_name = {
        item["hospitalName"]: item
        for item in build_hospital_capacity_summary(hospitals, hospital_capacity)
    }

    enriched = []
    for h in hospitals:
        name = h.get("Hospital Name", "")
        cap = summary_by_name.get(name, {})
        enriched.append({
            "Hospital Name": name,
            "Address": h.get("Address", ""),
            "Ownership Type": h.get("Ownership Type", ""),
            "capacity": cap,
        })
    return jsonify(enriched)


@admin_bp.route("/api/users", methods=["GET"])
@admin_required
def get_users():
    try:
        db = get_db()
        docs = list(db["users"].find({}).sort("_id", -1))
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error fetching bookings: %s", exc)
        return jsonify({"status": "error", "message": "Unable to fetch bookings."}), 500

    return jsonify([normalize_booking_record(d) for d in docs])


@admin_bp.route("/api/admin/accounts", methods=["GET"])
@admin_required
def get_accounts():
    try:
        db = get_db()
        accounts = list(
            db["accounts"]
            .find({}, {"_id": 0, "passwordHash": 0})
            .sort("createdAt", -1)
        )
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error fetching accounts: %s", exc)
        return jsonify({"status": "error", "message": "Unable to fetch accounts."}), 500

    return jsonify({"status": "success", "accounts": accounts})


@admin_bp.route("/api/scheduleAll", methods=["POST"])
@admin_required
def schedule_all_users():
    try:
        db = get_db()
        hospitals = list(db["schedule"].find({}, {"_id": 0}))
        all_users = list(db["users"].find({}))
    except DatabaseUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except PyMongoError as exc:
        logger.error("Error reading scheduling data: %s", exc)
        return jsonify({"status": "error", "message": "Unable to read database records."}), 500

    if not hospitals:
        return jsonify({"status": "error", "message": "No hospitals found in database."}), 400
    if not all_users:
        return jsonify({"status": "error", "message": "No user bookings found to schedule."}), 400

    result = schedule_pending_users(hospitals, all_users)
    now = utc_now_iso()

    try:
        for user_doc, update_fields in result["updates"]:
            update_fields["updatedAt"] = now
            db["users"].update_one(
                {"_id": user_doc["_id"]},
                {"$set": update_fields},
            )
    except PyMongoError as exc:
        logger.error("Error persisting scheduled assignments: %s", exc)
        return jsonify({"status": "error", "message": "Failed to persist scheduling results."}), 500

    return jsonify({
        "status": "success",
        "scheduledUsers": result["scheduledUsers"],
        "newlyScheduledCount": result["newlyScheduledCount"],
        "alreadyScheduledCount": result["alreadyScheduledCount"],
        "unassignedCount": result["unassignedCount"],
        "hospitalSummary": result["hospitalSummary"],
    })
