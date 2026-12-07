"""Backend API, authentication, authorization, and MongoDB error-handling tests."""

from __future__ import annotations

import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app


def _register_user(client, name="Alice User", email="alice@example.com", password="Password123!"):
    return client.post(
        "/api/auth/register",
        json={
            "fullName": name,
            "email": email,
            "password": password,
            "confirmPassword": password,
        },
    )


def _login_user(client, email="alice@example.com", password="Password123!"):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )


def _login_admin(client, email="admin@test.local", password="AdminPass123!"):
    return client.post(
        "/api/admin/login",
        json={"email": email, "password": password},
    )


def test_app_startup_and_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["database"] == "connected"

    home = client.get("/")
    assert home.status_code == 200
    assert b"Vaccine Scheduler Optimizer" in home.data


def test_mongodb_unavailable_graceful_error():
    bad_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "MONGO_URI": "mongodb://127.0.0.1:29999/",
        "MONGO_DB_NAME": "vaccine_unreachable_test",
        "MONGO_SERVER_SELECTION_TIMEOUT_MS": 200,
        "AUTO_BOOTSTRAP_ADMIN": False,
    })
    bad_client = bad_app.test_client()
    health = bad_client.get("/api/health")
    assert health.status_code == 503
    assert health.get_json()["database"] == "unavailable"

    reg = bad_client.post(
        "/api/auth/register",
        json={
            "fullName": "Test User",
            "email": "test@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
        },
    )
    assert reg.status_code == 503
    assert reg.get_json()["status"] == "error"


def test_user_registration_duplicate_and_validation(client, db_conn):
    bad_email = _register_user(client, email="not-an-email")
    assert bad_email.status_code == 400

    mismatch = client.post(
        "/api/auth/register",
        json={
            "fullName": "Bob",
            "email": "bob@example.com",
            "password": "Password123!",
            "confirmPassword": "DifferentPassword!",
        },
    )
    assert mismatch.status_code == 400

    ok = _register_user(client, name="Alice User", email="alice@example.com")
    assert ok.status_code == 201
    data = ok.get_json()
    assert data["user"]["role"] == "user"
    assert "passwordHash" not in data["user"]

    # Password must be hashed in MongoDB
    stored = db_conn["accounts"].find_one({"email": "alice@example.com"})
    assert stored is not None
    assert stored["passwordHash"] != "Password123!"

    dup = _register_user(client, name="Alice Two", email="alice@example.com")
    assert dup.status_code == 409


def test_login_incorrect_password_and_logout(client):
    _register_user(client)
    client.post("/api/auth/logout")

    wrong = _login_user(client, password="WrongPassword1!")
    assert wrong.status_code == 401

    ok = _login_user(client)
    assert ok.status_code == 200
    assert ok.get_json()["user"]["email"] == "alice@example.com"

    me = client.get("/api/auth/me")
    assert me.status_code == 200

    out = client.post("/api/auth/logout")
    assert out.status_code == 200

    me_after = client.get("/api/auth/me")
    assert me_after.status_code == 401


def test_unauthorized_access_blocked(client):
    assert client.get("/dashboard").status_code == 302
    assert client.get("/book").status_code == 302
    assert client.get("/api/my-bookings").status_code == 401
    assert client.post("/api/book", json={}).status_code == 401
    assert client.get("/admin").status_code == 302
    assert client.get("/api/users").status_code == 401
    assert client.get("/api/hospitals").status_code == 401
    assert client.post("/api/scheduleAll").status_code == 401


def test_admin_authentication_and_authorization(client):
    _register_user(client, name="Regular User", email="regular@example.com")

    # Normal user cannot log into admin portal or access admin endpoints
    user_admin_login = client.post(
        "/api/admin/login",
        json={"email": "regular@example.com", "password": "Password123!"},
    )
    assert user_admin_login.status_code == 403

    assert client.get("/api/hospitals").status_code == 403
    assert client.get("/api/users").status_code == 403
    assert client.post("/api/scheduleAll").status_code == 403
    assert client.get("/api/admin/summary").status_code == 403

    client.post("/api/auth/logout")

    # Wrong admin password
    bad_admin = _login_admin(client, password="WrongPassword!")
    assert bad_admin.status_code == 401

    # Valid admin login
    ok_admin = _login_admin(client)
    assert ok_admin.status_code == 200
    assert len(client.get("/api/hospitals").get_json()) == 4
    assert client.get("/api/admin/summary").status_code == 200


def test_appointment_booking_validation_and_duplicate_prevention(client):
    _register_user(client)

    # Invalid category
    bad_cat = client.post(
        "/api/book",
        json={
            "fullName": "Alice User",
            "dob": "1995-05-01",
            "category": "adult",
            "vaccine": "Covaxin",
            "city": "Vashi",
        },
    )
    assert bad_cat.status_code == 400

    # Future DOB
    future_dob = client.post(
        "/api/book",
        json={
            "fullName": "Alice User",
            "dob": "2099-01-01",
            "category": "young",
            "vaccine": "Covaxin",
            "city": "Vashi",
        },
    )
    assert future_dob.status_code == 400

    # Valid booking in Vashi
    ok = client.post(
        "/api/book",
        json={
            "fullName": "Alice User",
            "dob": "1995-05-01",
            "category": "young",
            "vaccine": "Covaxin",
            "city": "Vashi",
        },
    )
    assert ok.status_code == 201
    booking = ok.get_json()["booking"]
    assert booking["status"] == "scheduled"
    assert "Vashi" in booking["suggestedHospital"] or booking["suggestedHospital"] == "Cloudnine Hospital"

    # Duplicate active booking rejected
    dup = client.post(
        "/api/book",
        json={
            "fullName": "Alice User",
            "dob": "1995-05-01",
            "category": "young",
            "vaccine": "Covaxin",
            "city": "Vashi",
        },
    )
    assert dup.status_code == 409

    # Booking retrieval & ownership check
    bid = booking["bookingId"]
    got = client.get(f"/api/bookings/{bid}")
    assert got.status_code == 200

    # Another user cannot read Alice's booking
    client.post("/api/auth/logout")
    _register_user(client, name="Bob User", email="bob@example.com")
    forbidden = client.get(f"/api/bookings/{bid}")
    assert forbidden.status_code == 403


def test_scheduling_api_no_hospital_and_no_capacity(client, db_conn):
    _register_user(client, name="User One", email="u1@example.com")

    # Booking in a city with no hospitals (autoSchedule=False to test batch /api/scheduleAll)
    b1 = client.post(
        "/api/book",
        json={
            "fullName": "User One",
            "dob": "2024-05-01",
            "category": "infant",
            "vaccine": "BCG",
            "city": "UnknownCity",
            "autoSchedule": False,
        },
    )
    assert b1.status_code == 201

    # Fill Nerul Hospital young capacity (limit=5) + 1 overflow (6 pending young bookings)
    for i in range(6):
        client.post("/api/auth/logout")
        _register_user(client, name=f"Nerul Young {i}", email=f"ny{i}@example.com")
        res = client.post(
            "/api/book",
            json={
                "fullName": f"Nerul Young {i}",
                "dob": "2000-01-01",
                "category": "young",
                "vaccine": "Covishield",
                "city": "Nerul",
                "autoSchedule": False,
            },
        )
        assert res.status_code == 201

    client.post("/api/auth/logout")
    _login_admin(client)

    sched = client.post("/api/scheduleAll")
    assert sched.status_code == 200
    payload = sched.get_json()
    assert payload["newlyScheduledCount"] == 5
    assert payload["unassignedCount"] == 2  # 1 UnknownCity + 1 Nerul capacity exhausted

    users = client.get("/api/users").get_json()
    statuses = [u["suggestedHospital"] for u in users]
    assert "No hospital in your city" in statuses
    assert "No slot available in your city" in statuses


def test_legacy_booking_claim_requires_exact_verification(client, db_conn):
    # Insert legacy booking without accountId
    db_conn["users"].insert_one({
        "fullName": "Legacy Person",
        "dob": "1980-03-15",
        "category": "elder",
        "vaccine": "Covaxin",
        "city": "Nerul",
    })

    # Attacker with same fullName but wrong DOB/city/vaccine check fails
    _register_user(client, name="Legacy Person", email="attacker@example.com")
    bad_claim = client.post(
        "/api/bookings/claim",
        json={"dob": "1990-01-01", "city": "Nerul", "vaccine": "Covaxin"},
    )
    assert bad_claim.status_code == 404

    # Different fullName with matching DOB/city/vaccine also fails
    client.post("/api/auth/logout")
    _register_user(client, name="Other Person", email="other@example.com")
    wrong_name = client.post(
        "/api/bookings/claim",
        json={"dob": "1980-03-15", "city": "Nerul", "vaccine": "Covaxin"},
    )
    assert wrong_name.status_code == 404

    # Exact owner succeeds
    client.post("/api/auth/logout")
    _login_user(client, email="attacker@example.com")
    ok_claim = client.post(
        "/api/bookings/claim",
        json={"dob": "1980-03-15", "city": "Nerul", "vaccine": "Covaxin"},
    )
    assert ok_claim.status_code == 200
    assert ok_claim.get_json()["linkedCount"] == 1


def test_available_hospitals_endpoint_for_authenticated_users(client):
    assert client.get("/api/hospitals/available").status_code == 401

    _register_user(client, name="Hospital Viewer", email="viewer@example.com")
    res = client.get("/api/hospitals/available?city=Vashi")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "success"
    assert "Vashi" in data["cities"]
    names = [h["hospitalName"] for h in data["hospitals"]]
    assert "Cloudnine Hospital" in names
    assert "Adhaar Orthopedic Hospital" not in names
