from datetime import date, timedelta

from tests.test_grades_api import enroll, set_semester


async def test_teacher_takes_attendance_and_student_sees_it(client, data, db_factory, headers):
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    registration_id = await enroll(client, student, data)  # Section A meets Mondays 10:00.

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    classes = await client.get(
        "/api/v1/attendance/classes", headers=teacher, params={"date": monday.isoformat()}
    )
    assert classes.status_code == 200
    lesson = next(c for c in classes.json() if c["section_id"] == data.sections[0])
    assert (lesson["enrolled"], lesson["marked"]) == (1, 0)
    url = f"/api/v1/attendance/classes/{lesson['meeting_id']}"
    params = {"date": monday.isoformat()}

    sheet = await client.get(url, headers=teacher, params=params)
    assert [r["status"] for r in sheet.json()["rows"]] == [None]

    saved = await client.patch(
        url,
        headers=teacher,
        params=params,
        json=[{"registration_id": registration_id, "status": "LATE"}],
    )
    assert saved.status_code == 200
    assert saved.json()["rows"][0]["status"] == "LATE"
    assert saved.json()["lesson"]["marked"] == 1

    # Re-marking updates in place rather than duplicating.
    await client.patch(
        url,
        headers=teacher,
        params=params,
        json=[{"registration_id": registration_id, "status": "ABSENT"}],
    )
    mine = await client.get("/api/v1/students/me/attendance", headers=student)
    assert mine.status_code == 200
    course = mine.json()["semesters"][0]["courses"][0]
    assert (course["present"], course["late"], course["absent"], course["rate"]) == (0, 0, 1, 0.0)

    # Wrong weekday, future class, another teacher, and students are all rejected.
    tuesday = {"date": (monday + timedelta(days=1)).isoformat()}
    assert (await client.get(url, headers=teacher, params=tuesday)).status_code == 404
    future = {"date": (monday + timedelta(days=7)).isoformat()}
    body = [{"registration_id": registration_id, "status": "PRESENT"}]
    assert (await client.patch(url, headers=teacher, params=future, json=body)).status_code == 409
    other = await headers(data.other_teacher)
    assert (await client.get(url, headers=other, params=params)).status_code == 403
    assert (await client.get(url, headers=student, params=params)).status_code == 403

    cleared = await client.patch(
        url,
        headers=teacher,
        params=params,
        json=[{"registration_id": registration_id, "status": None}],
    )
    assert cleared.json()["rows"][0]["status"] is None


async def test_student_checks_in_with_rotating_code(client, data, db_factory, headers, monkeypatch):
    from datetime import datetime, time

    from app.modules.attendance import service

    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    late_student = await headers(data.actors[1])
    teacher = await headers(data.teacher)
    registration_id = await enroll(client, student, data)  # Section A meets Mondays 10:00.
    await enroll(client, late_student, data)

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    clock = datetime.combine(monday, time(10, 5)).astimezone()
    monkeypatch.setattr(service, "_now", lambda: clock)
    params = {"date": monday.isoformat()}
    lesson = next(
        c
        for c in (
            await client.get("/api/v1/attendance/classes", headers=teacher, params=params)
        ).json()
        if c["section_id"] == data.sections[0]
    )
    url = f"/api/v1/attendance/classes/{lesson['meeting_id']}/check-in"
    check_in = "/api/v1/students/me/attendance/check-in"

    assert (
        await client.post(check_in, headers=student, json={"code": "123456"})
    ).status_code == 404
    assert (await client.get(url, headers=teacher, params=params)).json() is None
    opened = await client.post(
        url, headers=teacher, params=params, json={"minutes": 30}
    )  # Open past 10:20.
    assert opened.status_code == 200
    code = opened.json()["code"]
    assert (await client.get(url, headers=teacher, params=params)).json()["code"] == code
    assert (await client.post(url, headers=student, params=params, json={})).status_code == 403
    yesterday = {"date": (monday - timedelta(days=7)).isoformat()}
    assert (await client.post(url, headers=teacher, params=yesterday, json={})).status_code == 409

    wrong = "000000" if code != "000000" else "111111"
    assert (await client.post(check_in, headers=student, json={"code": wrong})).status_code == 422
    done = await client.post(check_in, headers=student, json={"code": code})
    assert done.status_code == 200 and done.json()["status"] == "PRESENT"
    sheet = await client.get(
        f"/api/v1/attendance/classes/{lesson['meeting_id']}", headers=teacher, params=params
    )
    row = next(r for r in sheet.json()["rows"] if r["registration_id"] == registration_id)
    assert (row["status"], row["source"]) == ("PRESENT", "SELF")

    # The teacher's mark wins over a later check-in.
    await client.patch(
        f"/api/v1/attendance/classes/{lesson['meeting_id']}",
        headers=teacher,
        params=params,
        json=[{"registration_id": registration_id, "status": "ABSENT"}],
    )
    again = await client.post(check_in, headers=student, json={"code": code})
    assert again.json()["status"] == "ABSENT"

    # 20 minutes in: a new code, the previous one still accepted, and the mark is LATE.
    clock = datetime.combine(monday, time(10, 20)).astimezone()  # The lambda reads this.
    code = (await client.get(url, headers=teacher, params=params)).json()["code"]
    late = await client.post(check_in, headers=late_student, json={"code": code})
    assert late.json()["status"] == "LATE"

    # Closing ends the window; wrong guesses are throttled.
    assert (await client.delete(url, headers=teacher, params=params)).status_code == 200
    assert (await client.post(check_in, headers=student, json={"code": code})).status_code == 404
    await client.post(url, headers=teacher, params=params, json={})
    for _ in range(service.MAX_CHECK_IN_FAILURES):
        await client.post(check_in, headers=late_student, json={"code": wrong})
    blocked = await client.post(check_in, headers=late_student, json={"code": wrong})
    assert blocked.status_code == 429


def test_check_in_code_rotates_and_accepts_previous():
    from datetime import UTC, datetime

    from app.modules.attendance.service import _code_matches, check_in_code

    now = datetime(2026, 1, 5, 10, 0, 45, tzinfo=UTC)
    current = check_in_code("s", now)
    assert len(current) == 6 and current.isdigit()
    assert current == check_in_code("s", now.replace(second=31))
    assert _code_matches("s", check_in_code("s", now.replace(second=20)), now)
    assert not _code_matches("s", check_in_code("s", now.replace(second=0, minute=59, hour=9)), now)
