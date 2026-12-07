"""Pytest fixtures using an isolated MongoDB test database."""

from __future__ import annotations

import os
import sys
import uuid

import pytest
from pymongo import MongoClient

# Ensure project root is importable
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app
from auth import create_account_record

TEST_MONGO_URI = os.environ.get("TEST_MONGO_URI", "mongodb://localhost:27017/")
TEST_DB_NAME = f"vaccine_test_{uuid.uuid4().hex[:8]}"

SAMPLE_HOSPITALS = [
    {
        "Hospital Name": "Cloudnine Hospital",
        "Address": "Sector 21, Vashi, Navi Mumbai – 400703",
        "Ownership Type": "Private",
    },
    {
        "Hospital Name": "Vashi Municipal Hospital",
        "Address": "Near Sant Mary Church, Sector 10A, Vashi, Navi Mumbai – 400703",
        "Ownership Type": "Municipal",
    },
    {
        "Hospital Name": "Adhaar Orthopedic Hospital",
        "Address": "Nerul, Navi Mumbai – 400706",
        "Ownership Type": "Private",
    },
    {
        "Hospital Name": "Reigner Hospital Trauma Care",
        "Address": "Panvel, Navi Mumbai – 410206",
        "Ownership Type": "Private",
    },
]


@pytest.fixture(scope="session")
def mongo_test_db_name():
    """Provide an isolated test database name and never touch `vaccine`."""
    assert TEST_DB_NAME != "vaccine"
    client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    yield TEST_DB_NAME
    client.drop_database(TEST_DB_NAME)
    client.close()


@pytest.fixture()
def app(mongo_test_db_name):
    """Create a fresh Flask app instance backed by a clean isolated test database."""
    client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[mongo_test_db_name]
    db["accounts"].delete_many({})
    db["users"].delete_many({})
    db["schedule"].delete_many({})
    db["schedule"].insert_many([dict(h) for h in SAMPLE_HOSPITALS])

    flask_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key-not-for-prod",
        "MONGO_URI": TEST_MONGO_URI,
        "MONGO_DB_NAME": mongo_test_db_name,
        "AUTO_BOOTSTRAP_ADMIN": False,
    })

    # Seed one controlled test admin in the isolated test DB
    with flask_app.app_context():
        create_account_record(
            db, "Test Admin", "admin@test.local", "AdminPass123!", role="admin"
        )

    yield flask_app
    client.close()


@pytest.fixture()
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture()
def db_conn(mongo_test_db_name):
    """Direct PyMongo handle to the isolated test database."""
    c = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=5000)
    yield c[mongo_test_db_name]
    c.close()
