"""Regression tests for defects found during the project-wide bug review."""

from datetime import date, timedelta

import pytest
from sqlalchemy import update

from app.models import Semester


async def end_semester(db_factory, semester_id):
    async with db_factory() as db, db.begin():
        await db.execute(
            update(Semester)
            .where(Semester.semester_id == semester_id)
            .values(
                start_date=date.today() - timedelta(days=200),
                end_date=date.today() - timedelta(days=1),
            )
        )


async def enroll(client, student, data):
    response = await client.post(
        "/api/v1/registrations",
        headers=student,
        json={"section_id": data.sections[0], "semester_id": data.semesters[0]},
    )
    assert response.status_code == 201, response.text
    return response.json()["registration_id"]


async def grade(client, teacher, data, registration, **marks):
    response = await client.patch(
        f"/api/v1/sections/{data.sections[0]}/grades",
        headers=teacher,
        json=[{"registration_id": registration, **marks}],
    )
    assert response.status_code == 200, response.text


async def transcript_courses(client, student):
    body = (await client.get("/api/v1/students/me/grades", headers=student)).json()
    return [course["letter"] for term in body["semesters"] for course in term["courses"]]


async def test_student_can_cancel_a_running_course(client, data, headers):
    student = await headers(data.actors[0])
    registration = await enroll(client, student, data)
    response = await client.delete(f"/api/v1/registrations/{registration}", headers=student)
    assert response.status_code == 200
    assert response.json()["status"] == "Cancelled"


async def test_student_cannot_erase_a_failing_grade_after_the_semester(
    client, data, headers, db_factory
):
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    admin = await headers(data.admin)
    registration = await enroll(client, student, data)
    await grade(client, teacher, data, registration, attestation_1=5, attestation_2=5)
    await end_semester(db_factory, data.semesters[0])
    assert await transcript_courses(client, student) == ["F"]

    refused = await client.delete(f"/api/v1/registrations/{registration}", headers=student)

    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "CANCELLATION_CLOSED"
    assert await transcript_courses(client, student) == ["F"]  # The grade is still there.
    # An administrator may still correct the record.
    allowed = await client.delete(f"/api/v1/registrations/{registration}", headers=admin)
    assert allowed.status_code == 200
    assert await transcript_courses(client, student) == []


async def test_student_cannot_cancel_after_a_final_exam_mark(client, data, headers):
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    registration = await enroll(client, student, data)
    await grade(
        client, teacher, data, registration, attestation_1=20, attestation_2=20, final_exam=30
    )

    refused = await client.delete(f"/api/v1/registrations/{registration}", headers=student)

    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "CANCELLATION_CLOSED"
    assert await transcript_courses(client, student) == ["C+"]


async def test_roster_hides_private_student_details(client, data, headers):
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    await enroll(client, student, data)

    roster = await client.get(f"/api/v1/sections/{data.sections[0]}/enrollments", headers=teacher)

    assert roster.status_code == 200
    row = roster.json()["items"][0]
    assert set(row) == {
        "student_id",
        "student_number",
        "full_name",
        "last_name",
        "first_name",
        "patronymic",
        "program",
        "year_level",
    }
    assert row["full_name"] == "Student 0"


@pytest.mark.parametrize("field", ["course_code", "course_title"])
async def test_blank_course_text_is_rejected(client, data, headers, field):
    admin = await headers(data.admin)
    body = {"course_code": "BLANK1", "course_title": "Valid title", "credits": 3, field: "   "}
    response = await client.post("/api/v1/courses", headers=admin, json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_course_text_is_trimmed(client, data, headers):
    admin = await headers(data.admin)
    body = {"course_code": "  TRIM1  ", "course_title": "  Padded title ", "credits": 3}
    created = await client.post("/api/v1/courses", headers=admin, json=body)
    assert created.status_code == 201
    assert (created.json()["course_code"], created.json()["course_title"]) == (
        "TRIM1",
        "Padded title",
    )
    patched = await client.patch(
        f"/api/v1/courses/{created.json()['course_id']}",
        headers=admin,
        json={"course_title": "   "},
    )
    assert patched.status_code == 422


async def test_student_names_are_trimmed_and_cannot_be_blank(client, data, headers):
    admin = await headers(data.admin)
    base = {
        "email": "trim@example.edu",
        "password": "Fictional-test-password-123",
        "year_level": 1,
    }
    blank = await client.post(
        "/api/v1/students", headers=admin, json={**base, "last_name": " ", "first_name": "Ada"}
    )
    assert blank.status_code == 422
    created = await client.post(
        "/api/v1/students",
        headers=admin,
        json={**base, "last_name": "  Lovelace ", "first_name": " Ada  "},
    )
    assert created.status_code == 201
    assert created.json()["full_name"] == "Lovelace Ada"
