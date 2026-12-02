"""Checks the real PostgreSQL database behind the API: engine, migrations and constraints."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.db.base import Base
from app.models import AuthSession, Course, LoginFailure, Registration, User
from app.modules.auth import service as auth_service

BACKEND = Path(__file__).resolve().parents[1]


async def test_tests_run_against_postgresql(db_factory):
    async with db_factory() as db:
        version = await db.scalar(text("SELECT version()"))
        isolation = await db.scalar(text("SHOW transaction_isolation"))
    assert version.startswith("PostgreSQL")
    assert isolation == "read committed"


async def test_database_is_migrated_to_the_latest_revision(db_factory):
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    head = ScriptDirectory.from_config(config).get_current_head()
    async with db_factory() as db:
        assert await db.scalar(text("SELECT version_num FROM alembic_version")) == head


async def test_every_model_table_and_column_exists(db_factory):
    async with db_factory() as db:
        rows = await db.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'public'"
            )
        )
        actual = {(table, column) for table, column in rows}
    expected = {
        (table.name, column.name)
        for table in Base.metadata.tables.values()
        for column in table.columns
    }
    assert expected - actual == set()


async def test_unique_email_is_enforced_by_the_database(db_factory, data):
    with pytest.raises(IntegrityError):
        async with db_factory() as db, db.begin():
            db.add(User(email=data.admin.email, password_hash="x", role="ADMIN"))


async def test_registration_foreign_keys_are_enforced(db_factory, data):
    with pytest.raises(IntegrityError):
        async with db_factory() as db, db.begin():
            db.add(
                Registration(
                    student_id=data.students[0],
                    section_id=999_999,
                    semester_id=data.semesters[0],
                    status="Enrolled",
                )
            )


async def test_failed_transaction_leaves_no_rows(db_factory):
    with pytest.raises(RuntimeError):
        async with db_factory() as db, db.begin():
            db.add(Course(course_code="ROLLBACK1", course_title="Temporary", credits=3))
            await db.flush()
            raise RuntimeError("abort")
    async with db_factory() as db:
        assert await db.scalar(select(func.count()).select_from(Course)) == 0


async def test_purge_removes_only_expired_sessions_and_stale_failures(db_factory, data):
    now = datetime.now(UTC)
    expired, active = uuid4(), uuid4()
    async with db_factory() as db, db.begin():
        db.add_all(
            [
                AuthSession(
                    id=expired,
                    user_id=data.admin.id,
                    revoked=False,
                    expires_at=now - timedelta(minutes=1),
                ),
                AuthSession(
                    id=active,
                    user_id=data.admin.id,
                    revoked=False,
                    expires_at=now + timedelta(days=1),
                ),
                LoginFailure(email="old@example.edu", created_at=now - timedelta(hours=1)),
                LoginFailure(email="new@example.edu", created_at=now),
            ]
        )

    await auth_service.purge_expired()

    async with db_factory() as db:
        assert await db.get(AuthSession, expired) is None
        assert await db.get(AuthSession, active) is not None
        assert list(await db.scalars(select(LoginFailure.email))) == ["new@example.edu"]
