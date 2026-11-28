"""Tests run against a separate TEST database and empty it between tests.

They refuse to start unless the database name ends in _test.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TEST_URL = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg://portal:portal@localhost:5433/support_portal_test")
if not TEST_URL.rsplit("/", 1)[-1].endswith("_test"):
    sys.exit("TEST_DATABASE_URL must point at a database whose name ends in _test")

os.environ["PORTAL_DATABASE_URL"] = TEST_URL
os.environ["SEED_DEMO"] = "0"
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing, tests only
os.environ["MAX_UPLOAD_MB"] = "1"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

import main
from db import Base, engine
from models import User
from security import hash_password


@pytest.fixture(scope="session", autouse=True)
def tables():
    Base.metadata.create_all(engine)


@pytest.fixture(autouse=True)
def clean():
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE attachments, comments, tickets, articles, users RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture()
def client():
    with TestClient(main.app) as c:
        yield c


def make_user(email: str, role: str, name: str = "Test User") -> None:
    from db import SessionLocal
    with SessionLocal() as db:
        db.add(User(email=email, name=name, role=role, password_hash=hash_password("Passw0rd!")))
        db.commit()


def login(client, email: str) -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": "Passw0rd!"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture()
def people(client):
    """Returns auth headers for a customer, a second customer, an agent and an admin."""
    for email, role in [("c1@x.com", "customer"), ("c2@x.com", "customer"),
                        ("a@x.com", "agent"), ("ad@x.com", "admin")]:
        make_user(email, role)
    return {k: login(client, e) for k, e in
            [("c1", "c1@x.com"), ("c2", "c2@x.com"), ("agent", "a@x.com"), ("admin", "ad@x.com")]}
