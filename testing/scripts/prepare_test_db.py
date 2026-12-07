"""Prepare isolated MongoDB `vaccine_test` database for QA automation (Selenium/Cypress/JMeter).

Reads hospital records read-only from `vaccine.schedule` without modifying the
original `vaccine` database, and creates runtime test accounts from environment variables.
"""

from __future__ import annotations

import os
import sys

from pymongo import MongoClient

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from auth import create_account_record
from db import ensure_indexes


def main() -> int:
    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
    test_db_name = os.environ.get("MONGO_DB_NAME", "vaccine_test")
    source_db_name = os.environ.get("SOURCE_DB_NAME", "vaccine")

    if test_db_name.lower() == "vaccine":
        raise RuntimeError("Refusing to initialize test data inside production 'vaccine' DB.")

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")

    source_db = client[source_db_name]
    test_db = client[test_db_name]

    # Reset only the isolated test database collections
    test_db["users"].delete_many({})
    test_db["accounts"].delete_many({})
    test_db["schedule"].delete_many({})

    hospitals = list(source_db["schedule"].find({}, {"_id": 0}))
    if hospitals:
        test_db["schedule"].insert_many(hospitals)
    else:
        test_db["schedule"].insert_many([
            {
                "Hospital Name": "Cloudnine Hospital",
                "Address": "Sector 21, Vashi, Navi Mumbai – 400703",
                "Ownership Type": "Private",
            },
            {
                "Hospital Name": "Adhaar Orthopedic Hospital",
                "Address": "Nerul, Navi Mumbai – 400706",
                "Ownership Type": "Private",
            },
        ])

    ensure_indexes(test_db)

    qa_admin_email = os.environ.get("QA_ADMIN_EMAIL", "").strip().lower()
    qa_admin_password = os.environ.get("QA_ADMIN_PASSWORD", "")
    if qa_admin_email and qa_admin_password:
        create_account_record(test_db, "QA Operations Admin", qa_admin_email, qa_admin_password, role="admin")

    qa_user_email = os.environ.get("QA_USER_EMAIL", "").strip().lower()
    qa_user_password = os.environ.get("QA_USER_PASSWORD", "")
    if qa_user_email and qa_user_password:
        create_account_record(test_db, "Aarav Sharma", qa_user_email, qa_user_password, role="user")

    print(
        f"Prepared isolated test DB '{test_db_name}': "
        f"schedule={test_db['schedule'].count_documents({})}, "
        f"accounts={test_db['accounts'].count_documents({})}, "
        f"users={test_db['users'].count_documents({})}"
    )
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
