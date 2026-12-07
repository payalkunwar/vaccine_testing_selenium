"""Management CLI for admin creation and MongoDB backup verification."""

from __future__ import annotations

import argparse
import getpass
import os
import subprocess
import sys
from datetime import datetime

from pymongo.errors import DuplicateKeyError, PyMongoError

from app import create_app
from auth import create_account_record, is_valid_email
from db import get_db


def cmd_create_admin(args: argparse.Namespace) -> int:
    """Create or promote an admin account without hardcoding credentials."""
    app = create_app()
    email = (args.email or os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    name = (args.name or os.environ.get("ADMIN_NAME") or "").strip()
    password = args.password or os.environ.get("ADMIN_PASSWORD") or ""

    if not name:
        name = input("Admin full name: ").strip()
    if not email:
        email = input("Admin email: ").strip().lower()
    if not password:
        password = getpass.getpass("Admin password (min 8 chars): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

    if len(name) < 2:
        print("Error: Name must be at least 2 characters.", file=sys.stderr)
        return 1
    if not is_valid_email(email):
        print("Error: Invalid email address.", file=sys.stderr)
        return 1
    if len(password) < 8:
        print("Error: Password must be at least 8 characters.", file=sys.stderr)
        return 1

    with app.app_context():
        try:
            db = get_db()
            existing = db["accounts"].find_one({"email": email})
            if existing:
                print(f"Error: An account with email '{email}' already exists.", file=sys.stderr)
                return 1
            account = create_account_record(db, name, email, password, role="admin")
            print(f"Admin account created: {account['email']} (userId={account['userId']})")
            return 0
        except DuplicateKeyError:
            print(f"Error: Account '{email}' already exists.", file=sys.stderr)
            return 1
        except (PyMongoError, RuntimeError) as exc:
            print(f"Database error: {exc}", file=sys.stderr)
            return 1


def cmd_backup_db(args: argparse.Namespace) -> int:
    """Run non-destructive `mongodump` backup of the configured MongoDB database."""
    app = create_app()
    db_name = app.config["MONGO_DB_NAME"]
    uri = app.config["MONGO_URI"]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = args.out or os.path.join("backups", f"{db_name}_{timestamp}")
    os.makedirs(out_dir, exist_ok=True)

    cmd = ["mongodump", f"--uri={uri}", f"--db={db_name}", f"--out={out_dir}"]
    try:
        subprocess.run(cmd, check=True)
        print(f"Backup completed successfully at: {out_dir}")
        return 0
    except FileNotFoundError:
        print("Error: `mongodump` binary not found in PATH.", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(f"Error running mongodump: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Vaccine Scheduler Optimizer CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    admin_parser = subparsers.add_parser("create-admin", help="Create an admin account")
    admin_parser.add_argument("--name", help="Admin full name")
    admin_parser.add_argument("--email", help="Admin email address")
    admin_parser.add_argument("--password", help="Admin password (min 8 chars)")
    admin_parser.set_defaults(func=cmd_create_admin)

    backup_parser = subparsers.add_parser("backup-db", help="Backup MongoDB using mongodump")
    backup_parser.add_argument("--out", help="Output directory for mongodump")
    backup_parser.set_defaults(func=cmd_backup_db)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
