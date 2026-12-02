"""Health endpoints, error envelope, transaction retries and configuration safety."""

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, OperationalError

from app import main
from app.common import transactions
from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import hash_password, verify_password

SECRET = "x" * 40
URL = "postgresql+asyncpg://user@localhost/db_test"


async def test_health_and_ready_with_a_live_database(client):
    health = await client.get("/health")
    ready = await client.get("/ready")
    assert (health.status_code, health.json()) == (200, {"status": "ok"})
    assert (ready.status_code, ready.json()) == (200, {"status": "ready"})
    assert health.headers["X-Request-ID"] != ready.headers["X-Request-ID"]


async def test_ready_reports_an_unavailable_database(client, monkeypatch):
    class BrokenEngine:
        def connect(self):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    monkeypatch.setattr(main, "engine", BrokenEngine())
    response = await client.get("/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


async def test_unknown_route_uses_the_error_envelope(client):
    response = await client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HTTP_ERROR"


async def test_validation_error_lists_fields_without_echoing_input(client, data, headers):
    admin = await headers(data.admin)
    response = await client.post(
        "/api/v1/users",
        headers=admin,
        json={"email": "not-an-email", "password": "tiny-secret", "role": "TEACHER"},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert ["body", "email"] in [detail["location"] for detail in error["details"]]
    assert "tiny-secret" not in response.text


class _DriverError(Exception):
    def __init__(self, sqlstate):
        self.sqlstate = sqlstate


def failing_operation(sqlstate, failures):
    calls = []

    async def operation(db):
        calls.append(1)
        if len(calls) <= failures:
            raise DBAPIError("SELECT 1", {}, _DriverError(sqlstate))
        return "done"

    return operation, calls


@pytest.mark.parametrize("sqlstate", ["40001", "40P01"])
async def test_deadlock_and_serialization_failures_are_retried(db_factory, sqlstate):
    operation, calls = failing_operation(sqlstate, failures=2)
    assert await transactions.transact(operation) == "done"
    assert len(calls) == 3


async def test_retries_stop_after_three_attempts(db_factory):
    operation, calls = failing_operation("40001", failures=10)
    with pytest.raises(AppError) as caught:
        await transactions.transact(operation)
    assert (caught.value.status, caught.value.code) == (409, "TRANSACTION_RETRY")
    assert len(calls) == 3


async def test_other_database_errors_are_not_retried(db_factory):
    operation, calls = failing_operation("08006", failures=10)
    with pytest.raises(DBAPIError):
        await transactions.transact(operation)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"database_url": "sqlite:///university.db"},
        {"jwt_secret": "short"},
        {"jwt_secret": "replace-with-a-random-secret-at-least-32-characters"},
        {"access_token_minutes": 0},
        {"refresh_token_days": 365},
    ],
)
def test_unsafe_configuration_is_rejected(overrides):
    values = {"database_url": URL, "jwt_secret": SECRET, **overrides}
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def test_passwords_are_salted_and_verified():
    first, second = hash_password("Some-test-password-1"), hash_password("Some-test-password-1")
    assert first != second
    assert first.startswith("$argon2")
    assert verify_password("Some-test-password-1", first)
    assert not verify_password("another-password", first)
    assert not verify_password("Some-test-password-1", "not-a-hash")
