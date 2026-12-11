"""Test helper (v14): a throwaway database and logged-in clients for the v13/v14 API tests.

Import this module *before* app so that SECUREREVIEW_DATA points to a temporary directory and
the real data/securereview.db is never touched by tests.
"""
import os
from pathlib import Path
import secrets
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECUREREVIEW_DATA", tempfile.mkdtemp(prefix="sr-test-"))

from fastapi.testclient import TestClient  # noqa: E402

import auth  # noqa: E402
from app import app  # noqa: E402
from platform_api import init_platform  # noqa: E402

init_platform()
PASSWORD = "test-Passw0rd!"


def make_user(role="reviewer", scopes=("resume", "paper", "contest"), name=None):
    username = name or f"{role[:3]}_{secrets.token_hex(4)}"
    auth.create_user(username, PASSWORD, username, role, scopes)
    return username


def login(username, password=PASSWORD):
    """A TestClient with a login session cookie and the CSRF header set."""
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    response.raise_for_status()
    client.headers["X-CSRF-Token"] = response.json()["csrf"]
    return client


def reviewer_client(scopes=("resume", "paper", "contest")):
    return login(make_user("reviewer", scopes))
