import os
from urllib.parse import urlsplit

import psycopg
import pytest
from fastapi.testclient import TestClient


TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
if not TEST_DATABASE_URL:
    raise RuntimeError("Set TEST_DATABASE_URL to a dedicated local test database.")

parsed_url = urlsplit(TEST_DATABASE_URL)
database_name = parsed_url.path.rsplit("/", 1)[-1]

if parsed_url.hostname not in {"localhost", "127.0.0.1", "::1"}:
    raise RuntimeError("Tests only run against a loopback PostgreSQL host.")
if "test" not in database_name.lower():
    raise RuntimeError("The PostgreSQL database name must include 'test'.")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET"] = "pytest-only-secret-0123456789abcdef"

from app.auth import create_access_token  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clear_test_data():
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        conn.execute(
            """
            TRUNCATE claim_audit_log, claims, budgets, funds, users
            RESTART IDENTITY CASCADE
            """
        )


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def users():
    result = {}
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        for role in ("member", "exec", "treasurer"):
            row = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (role.title(), f"{role}@example.test", "unused", role),
            ).fetchone()
            result[role] = row[0]
    return result


@pytest.fixture
def auth_headers(users):
    def headers_for(role):
        token = create_access_token(users[role], role)
        return {"Authorization": f"Bearer {token}"}

    return headers_for


@pytest.fixture
def budget():
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        fund_id = conn.execute(
            """
            INSERT INTO funds (name, category)
            VALUES ('Test fund', 'portfolio')
            RETURNING id
            """
        ).fetchone()[0]
        return conn.execute(
            """
            INSERT INTO budgets (fund_id, period, allocated_amount)
            VALUES (%s, '2026-27', 1000.00)
            RETURNING id
            """,
            (fund_id,),
        ).fetchone()[0]