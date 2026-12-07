"""Execute all 3 JMeter load test scenarios against the isolated `vaccine_test` Flask server."""

from __future__ import annotations

import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time

from pymongo import MongoClient
from werkzeug.serving import make_server

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TESTING_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app
from db import ensure_indexes


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def main() -> int:
    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
    test_db_name = os.environ.get("MONGO_DB_NAME", "vaccine_test")
    source_db_name = os.environ.get("SOURCE_DB_NAME", "vaccine")

    if test_db_name.lower() == "vaccine":
        raise RuntimeError("Refusing to run JMeter load tests against production 'vaccine' DB.")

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

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    flask_app = create_app({
        "TESTING": False,
        "SECRET_KEY": secrets.token_hex(32),
        "MONGO_URI": mongo_uri,
        "MONGO_DB_NAME": test_db_name,
        "AUTO_BOOTSTRAP_ADMIN": False,
        "CORS_ORIGINS": base_url,
    })

    server = make_server("127.0.0.1", port, flask_app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.4)

    jmeter_dir = os.path.join(TESTING_DIR, "jmeter")
    reports_dir = os.path.join(TESTING_DIR, "reports")
    logs_dir = os.path.join(TESTING_DIR, "logs")
    os.makedirs(reports_dir, exist_ok=True)
    os.makedirs(logs_dir, exist_ok=True)

    scenarios = [
        ("01_application_launch_load.jmx", "jmeter-scenario1", ["-JTHREADS=25", "-JRAMP_UP=5", "-JLOOPS=4"]),
        ("02_appointment_page_data_load.jmx", "jmeter-scenario2", ["-JTHREADS=20", "-JRAMP_UP=5", "-JLOOPS=3"]),
        ("03_appointment_booking_load.jmx", "jmeter-scenario3", ["-JTHREADS=20", "-JRAMP_UP=5", "-JLOOPS=1"]),
    ]

    env = os.environ.copy()
    env.setdefault("JAVA_HOME", "/opt/homebrew/opt/openjdk")
    env["PATH"] = f"/opt/homebrew/opt/openjdk/bin:/opt/homebrew/bin:{env.get('PATH', '')}"

    try:
        for jmx_name, out_folder, extra_args in scenarios:
            jmx_path = os.path.join(jmeter_dir, jmx_name)
            jtl_path = os.path.join(logs_dir, f"{out_folder}.jtl")
            html_out = os.path.join(reports_dir, out_folder)
            jmeter_log = os.path.join(logs_dir, f"{out_folder}.log")

            if os.path.exists(jtl_path):
                os.remove(jtl_path)
            if os.path.exists(html_out):
                shutil.rmtree(html_out)

            cmd = [
                "jmeter",
                "-n",
                "-t", jmx_path,
                "-l", jtl_path,
                "-j", jmeter_log,
                "-e",
                "-o", html_out,
                "-JHOST=127.0.0.1",
                f"-JPORT={port}",
                *extra_args,
            ]
            print(f"\n=== Running {jmx_name} against {base_url} ===")
            proc = subprocess.run(cmd, cwd=jmeter_dir, env=env)
            if proc.returncode != 0:
                return proc.returncode
        return 0
    finally:
        server.shutdown()
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
