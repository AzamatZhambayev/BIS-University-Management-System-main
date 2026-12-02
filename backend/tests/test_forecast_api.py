from tests.test_grades_api import enroll, set_semester

FORECAST = "/api/v1/students/me/forecast"


async def grade(client, headers, data, registration, **marks):
    url = f"/api/v1/sections/{data.sections[0]}/grades"
    body = [{"registration_id": registration, **marks}]
    response = await client.patch(url, headers=headers, json=body)
    assert response.status_code == 200


async def test_targets_show_exam_mark_needed_for_each_letter(client, data, headers, db_factory):
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    registration = await enroll(client, student, data)
    url = f"{FORECAST}/sections/{data.sections[0]}"

    # Attestations not entered yet: nothing to plan from unless the student supplies them.
    missing = await client.get(url, headers=student)
    assert missing.status_code == 409 and missing.json()["error"]["code"] == "ATTESTATIONS_MISSING"

    await grade(client, teacher, data, registration, attestation_1=25.5, attestation_2=27)
    body = (await client.get(url, headers=student)).json()
    assert body["points_before_final"] == 52.5 and body["admitted"] is True
    assert body["hypothetical"] is False and body["course_code"] == "CS101"
    by_letter = {o["letter"]: o for o in body["options"]}
    assert by_letter["B"]["required_final_exam"] == 27.5
    assert by_letter["A"]["reachable"] is False and by_letter["A"]["required_final_exam"] is None
    assert by_letter["D"]["required_final_exam"] == 0.0

    # Expected marks in the query string override the real ones and are flagged as hypothetical.
    planned = {"attestation_1": 10, "attestation_2": 10}
    low = await client.get(url, params=planned, headers=student)
    assert low.json()["hypothetical"] is True and low.json()["admitted"] is False
    assert not any(o["reachable"] for o in low.json()["options"])
    assert (await client.get(url, params={"attestation_1": 31}, headers=student)).status_code == 422


async def test_forecast_projects_gpa_without_saving_anything(client, data, headers, db_factory):
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    registration = await enroll(client, student, data)
    section = data.sections[0]
    await grade(client, teacher, data, registration, attestation_1=25.5, attestation_2=27)

    first = await client.post(
        FORECAST, headers=student, json={"courses": [{"section_id": section, "final_exam": 35}]}
    )
    assert first.status_code == 200
    body = first.json()
    assert body["current"]["gpa"] is None and body["gpa_change"] is None  # no final yet
    assert body["projected"]["gpa"] == 3.33 and body["projected"]["credits_earned"] == 3
    course = body["courses"][0]
    assert course["changed"] is True and course["projected_letter"] == "B+"
    assert course["projected_total"] == 87.5 and course["current_letter"] is None

    # The transcript is untouched by a what-if.
    real = (await client.get("/api/v1/students/me/grades", headers=student)).json()
    assert real["semesters"][0]["courses"][0]["final_exam"] is None
    assert real["summary"]["gpa"] is None

    # With a real grade in place, the forecast reports the change.
    marks = {"attestation_1": 25.5, "attestation_2": 27, "final_exam": 35}
    await grade(client, teacher, data, registration, **marks)
    better = await client.post(
        FORECAST, headers=student, json={"courses": [{"section_id": section, "final_exam": 40}]}
    )
    assert better.json()["current"]["gpa"] == 3.33
    assert better.json()["projected"]["gpa"] == 3.67 and better.json()["gpa_change"] == 0.34

    # An explicit null clears the mark: without the exam the student is not graded yet.
    skipped = await client.post(
        FORECAST, headers=student, json={"courses": [{"section_id": section, "final_exam": None}]}
    )
    assert skipped.json()["projected"]["gpa"] is None
    assert skipped.json()["courses"][0]["projected_letter"] is None


async def test_forecast_validation_and_access(client, data, headers, db_factory):
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    teacher = await headers(data.teacher)
    await enroll(client, student, data)
    mine, other = data.sections[0], data.sections[3]

    twice = {"courses": [{"section_id": mine}, {"section_id": mine}]}
    assert (await client.post(FORECAST, headers=student, json=twice)).status_code == 422
    unknown = {"courses": [{"section_id": other}]}
    stranger = await client.post(FORECAST, headers=student, json=unknown)
    assert stranger.status_code == 404 and stranger.json()["error"]["code"] == "NOT_ENROLLED"
    assert (await client.get(f"{FORECAST}/sections/{other}", headers=student)).status_code == 404
    too_high = {"courses": [{"section_id": mine, "final_exam": 41}]}
    assert (await client.post(FORECAST, headers=student, json=too_high)).status_code == 422
    assert (await client.post(FORECAST, headers=student, json={"courses": []})).status_code == 422

    body = {"courses": [{"section_id": mine}]}
    assert (await client.post(FORECAST, headers=teacher, json=body)).status_code == 403
    assert (await client.get(f"{FORECAST}/sections/{mine}", headers=teacher)).status_code == 403
    assert (await client.post(FORECAST, json=body)).status_code == 401
