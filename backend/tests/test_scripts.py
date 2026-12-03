"""The admin bootstrap and demo seed commands, run against PostgreSQL."""

from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.models import Course, CourseSection, Registration, Student, User
from scripts import bootstrap_admin
from scripts import seed as seed_script

PASSWORD = "Fictional-script-password-1"


def settings(**overrides):
    values = {
        "bootstrap_admin_email": "Root@Example.edu",
        "bootstrap_admin_password": PASSWORD,
        "seed_password": PASSWORD,
        "environment": "development",
        **overrides,
    }
    return SimpleNamespace(**values)


@pytest.fixture
def configure(db_factory, monkeypatch):
    def apply(**overrides):
        for module in (bootstrap_admin, seed_script):
            monkeypatch.setattr(module, "SessionFactory", db_factory)
            monkeypatch.setattr(module, "get_settings", lambda: settings(**overrides))

    apply()
    return apply


async def count(db_factory, model):
    async with db_factory() as db:
        return await db.scalar(select(func.count()).select_from(model))


async def test_bootstrap_creates_one_admin_and_never_resets_it(db_factory, configure):
    await bootstrap_admin.bootstrap()
    async with db_factory() as db:
        first = await db.scalar(select(User))
    assert (first.email, first.role) == ("root@example.edu", "ADMIN")

    configure(bootstrap_admin_password="A-different-password-2")
    await bootstrap_admin.bootstrap()
    async with db_factory() as db:
        assert (await db.scalar(select(User))).password_hash == first.password_hash
    assert await count(db_factory, User) == 1


async def test_bootstrap_rejects_a_short_password(db_factory, configure):
    configure(bootstrap_admin_password="short")
    with pytest.raises(ValueError, match="BOOTSTRAP_ADMIN_PASSWORD"):
        await bootstrap_admin.bootstrap()
    assert await count(db_factory, User) == 0


async def test_bootstrap_does_not_promote_an_existing_non_admin(db_factory, data, configure):
    configure(bootstrap_admin_email=data.teacher.email)
    with pytest.raises(ValueError, match="non-admin"):
        await bootstrap_admin.bootstrap()
    async with db_factory() as db:
        assert (await db.get(User, data.teacher.id)).role == "TEACHER"


async def test_seed_is_idempotent(db_factory, configure):
    models = (User, Student, Course, CourseSection, Registration)
    await seed_script.seed()
    first = [await count(db_factory, model) for model in models]
    await seed_script.seed()
    assert [await count(db_factory, model) for model in models] == first
    assert first == [8, 4, 6, 12, 2]


async def test_seed_is_refused_outside_development(db_factory, configure):
    configure(environment="production")
    with pytest.raises(ValueError, match="development"):
        await seed_script.seed()
    assert await count(db_factory, User) == 0
