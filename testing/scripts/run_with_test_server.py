"""Start an isolated Flask test server backed by `vaccine_test`, run a QA command, then stop."""

from __future__ import annotations

import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time

from pymongo import MongoClient
from werkzeug.serving import make_server

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python run_with_test_server.py [--server-only | <command> [args...]]", file=sys.stderr)
        return 2

    server_only = sys.argv[1] == "--server-only"

    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
    test_db_name = os.environ.get("MONGO_DB_NAME", "vaccine_test").strip()
    source_db_name = os.environ.get("SOURCE_DB_NAME", "vaccine").strip()

    if test_db_name.lower() == "vaccine" or not test_db_name:
        raise RuntimeError("Refusing to run QA server against production 'vaccine' DB.")

    # Ensure MONGO_DB_NAME is set BEFORE importing/creating Flask app config
    os.environ["MONGO_DB_NAME"] = test_db_name
    os.environ["MONGO_URI"] = mongo_uri

    from app import create_app
    from auth import create_account_record
    from db import ensure_indexes

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    source_db = client[source_db_name]
    test_db = client[test_db_name]

    test_db["users"].delete_many({})
    test_db["accounts"].delete_many({})
    test_db["schedule"].delete_many({})

    hospitals = list(source_db["schedule"].find({}, {"_id": 0}))
    if hospitals:
        test_db["schedule"].insert_many(hospitals)
    ensure_indexes(test_db)

    # Runtime-generated ephemeral credentials for isolated test execution
    suffix = secrets.token_hex(4)
    qa_admin_email = os.environ.get("QA_ADMIN_EMAIL") or f"qa.admin.{suffix}@test.local"
    qa_admin_password = os.environ.get("QA_ADMIN_PASSWORD") or f"Admin#{suffix}!"
    qa_user_email = os.environ.get("QA_USER_EMAIL") or f"qa.patient.{suffix}@test.local"
    qa_user_password = os.environ.get("QA_USER_PASSWORD") or f"Patient#{suffix}!"

    create_account_record(test_db, "QA Operations Admin", qa_admin_email, qa_admin_password, role="admin")
    create_account_record(test_db, "Aarav Sharma", qa_user_email, qa_user_password, role="user")

    port = int(os.environ.get("QA_PORT") or _free_port())
    base_url = f"http://127.0.0.1:{port}"

    flask_app = create_app({
        "TESTING": False,
        "SECRET_KEY": secrets.token_hex(32),
        "MONGO_URI": mongo_uri,
        "MONGO_DB_NAME": test_db_name,
        "AUTO_BOOTSTRAP_ADMIN": False,
        "CORS_ORIGINS": base_url,
    })

    if flask_app.config.get("MONGO_DB_NAME", "").lower() == "vaccine":
        raise RuntimeError("Safety abort: Flask test server resolved to production 'vaccine' DB.")

    server = make_server("127.0.0.1", port, flask_app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.4)

    if server_only:
        stop_event = threading.Event()

        def _handle_sig(_signum, _frame):
            stop_event.set()

        signal.signal(signal.SIGTERM, _handle_sig)
        signal.signal(signal.SIGINT, _handle_sig)

        print(f"QA_SERVER_READY {base_url}", flush=True)
        try:
            while not stop_event.is_set():
                if sys.stdin.closed:
                    break
                time.sleep(0.25)
        finally:
            server.shutdown()
            client.close()
        return 0

    env = os.environ.copy()
    env.pop("ELECTRON_RUN_AS_NODE", None)
    env["BASE_URL"] = base_url
    env["CYPRESS_BASE_URL"] = base_url
    env["QA_ADMIN_EMAIL"] = qa_admin_email
    env["QA_ADMIN_PASSWORD"] = qa_admin_password
    env["QA_USER_EMAIL"] = qa_user_email
    env["QA_USER_PASSWORD"] = qa_user_password
    env["CYPRESS_QA_USER_EMAIL"] = qa_user_email
    env["CYPRESS_QA_USER_PASSWORD"] = qa_user_password
    env["MONGO_DB_NAME"] = test_db_name

    try:
        proc = subprocess.run(sys.argv[1:], env=env)
        return proc.returncode
    finally:
        server.shutdown()
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
