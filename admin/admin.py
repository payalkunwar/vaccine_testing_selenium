"""Backward-compatible admin module exporting the consolidated admin Blueprint.

The separate port-5100 server has been consolidated into the main Flask application
(`app.py` / `connect.py`) using Blueprints so user and admin sessions, MongoDB access,
and security controls share a single unified server.
"""

from admin.routes import admin_bp

__all__ = ["admin_bp"]
