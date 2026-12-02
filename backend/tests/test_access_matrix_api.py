"""Automated access control checks generated from the application's own route list."""

import re

import pytest

from app.main import app

PUBLIC = {
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("GET", "/health"),
    ("GET", "/ready"),
}

OPERATIONS = sorted(
    (method.upper(), path) for path, item in app.openapi()["paths"].items() for method in item
)
PROTECTED = [operation for operation in OPERATIONS if operation not in PUBLIC]

ADMIN_ONLY = [
    ("GET", "/users"),
    ("POST", "/users"),
    ("PATCH", "/users/1"),
    ("GET", "/students"),
    ("POST", "/students"),
    ("DELETE", "/students/1"),
    ("POST", "/courses"),
    ("DELETE", "/courses/1"),
    ("POST", "/semesters"),
    ("DELETE", "/semesters/1"),
    ("POST", "/sections"),
    ("DELETE", "/sections/1"),
    ("GET", "/registrations"),
    ("POST", "/registrations/admin"),
    ("GET", "/chat/threads"),
]


def concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


def test_public_routes_exist():
    assert PUBLIC <= set(OPERATIONS)
    assert len(PROTECTED) > 50  # Guards against the generated list silently becoming empty.


@pytest.mark.parametrize("method,path", PROTECTED, ids=[f"{m} {p}" for m, p in PROTECTED])
async def test_protected_route_rejects_anonymous(client, method, path):
    response = await client.request(method, concrete(path))
    assert response.status_code == 401, response.text
    assert "error" in response.json()


@pytest.mark.parametrize("method,path", PROTECTED, ids=[f"{m} {p}" for m, p in PROTECTED])
async def test_protected_route_rejects_forged_token(client, method, path):
    response = await client.request(
        method, concrete(path), headers={"Authorization": "Bearer not-a-real-token"}
    )
    # Request validation may run first on routes with required input; access is never granted.
    assert response.status_code in {401, 422}, response.text


@pytest.mark.parametrize("role", ["student", "teacher"])
async def test_admin_routes_are_forbidden_for_other_roles(client, data, headers, role):
    actor = data.actors[0] if role == "student" else data.teacher
    token = await headers(actor)
    for method, path in ADMIN_ONLY:
        response = await client.request(method, f"/api/v1{path}", headers=token, json={})
        assert response.status_code == 403, f"{role} {method} {path}: {response.text}"
        assert response.json()["error"]["code"] == "FORBIDDEN"
