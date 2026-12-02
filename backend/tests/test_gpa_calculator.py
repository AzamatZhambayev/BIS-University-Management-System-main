"""Tests for the GPA calculator: grading rules, GPA arithmetic, exam targets and the forecast API.

Tests 1-11 are pure unit tests (no database). Tests 12-21 call the HTTP API and use the same
migrated `*_test` PostgreSQL database as the rest of the integration suite.
"""

from types import SimpleNamespace

from app.modules.forecast.service import required_final
from app.modules.grades.service import SCALE, admitted, letter, summarize, total
from tests.test_grades_api import enroll, set_semester

API = "/api/v1"
FORECAST = f"{API}/students/me/forecast"


def reg(a1=None, a2=None, fe=None):
    return SimpleNamespace(attestation_1=a1, attestation_2=a2, final_exam=fe)


def course(credits=3, ects=None):
    return SimpleNamespace(credits=credits, ects=ects)


def with_total(points):
    """A registration whose total is exactly `points` (50..100) and who is admitted to the exam."""
    if points <= 70:
        return reg(15, 15, round(points - 30, 2))
    return reg(round((points - 40) / 2, 3), round((points - 40) / 2, 3), 40)


async def grade(client, teacher, section_id, registration_id, **marks):
    body = [{"registration_id": registration_id, **marks}]
    response = await client.patch(f"{API}/sections/{section_id}/grades", headers=teacher, json=body)
    assert response.status_code == 200


# --------------------------------------------------------------------------- no database


# 1
def test_every_grade_boundary_maps_to_the_right_letter():
    """На каждой границе шкалы оценка верная, а на 0.01 ниже уже следующая по шкале."""
    # Written out by hand on purpose: reading the thresholds from SCALE would make this circular.
    expected = [
        (95, "A", 4.0),
        (90, "A-", 3.67),
        (85, "B+", 3.33),
        (80, "B", 3.0),
        (75, "B-", 2.67),
        (70, "C+", 2.33),
        (65, "C", 2.0),
        (60, "C-", 1.67),
        (55, "D+", 1.33),
        (50, "D", 1.0),
    ]
    letters_below = [name for _, name, _ in expected[1:]] + ["F"]
    for (low, name, points), lower_letter in zip(expected, letters_below, strict=True):
        assert letter(with_total(low))[:2] == (name, points), low
        assert letter(with_total(round(low - 0.01, 2)))[0] == lower_letter, low
    assert len(SCALE) == len(expected) + 1  # a new grade needs a new row here


# 2
def test_not_admitted_is_a_fail_even_with_a_perfect_exam():
    """Аттестации в сумме меньше 30 дают F даже при идеальном экзамене."""
    assert letter(reg(14.99, 15, 40))[0] == "F"
    assert letter(reg(15, 15, 40))[0] == "C+"  # ровно 30 уже допуск, итог 70


# 3
def test_admission_threshold_is_inclusive_and_missing_marks_count_as_zero():
    """Допуск начинается ровно с 30 баллов за аттестации; пустые оценки считаются нулём."""
    assert admitted(reg(15, 15)) is True
    assert admitted(reg(14.99, 15)) is False
    assert admitted(reg(30, None)) is True
    assert admitted(reg()) is False


# 4
def test_total_ignores_missing_marks_and_removes_float_noise():
    """Итог пропускает пустые оценки и округляет до сотых (10.1 + 20.2 = 30.3)."""
    assert total(reg()) == 0
    assert total(reg(10.1, 20.2)) == 30.3
    assert total(reg(30, 30, 40)) == 100


# 5
def test_gpa_is_weighted_by_credits():
    """GPA взвешен по кредитам: курс на 6 кредитов влияет вдвое сильнее курса на 3."""
    rows = [
        (reg(30, 30, 40), course(3), False),  # A = 4.0
        (reg(15, 15, 35), course(6), False),  # C = 2.0
    ]
    assert summarize(rows).gpa == 2.67  # (3*4 + 6*2) / 9


# 6
def test_failed_course_lowers_gpa_but_earns_no_credits():
    """Проваленный курс тянет GPA вниз, но не приносит кредитов."""
    rows = [(reg(30, 30, 40), course(3), False), (reg(15, 15, 10), course(3), False)]
    summary = summarize(rows)
    assert summary.gpa == 2.0
    assert (summary.credits_taken, summary.credits_earned) == (6, 3)


# 7
def test_ungraded_course_is_taken_but_not_in_gpa():
    """Курс без итоговой оценки учитывается в кредитах, но не в GPA."""
    rows = [(reg(30, 30, 40), course(3), False), (reg(20, 20), course(3), False)]
    summary = summarize(rows)
    assert summary.gpa == 4.0
    assert (summary.credits_taken, summary.credits_earned) == (6, 3)


# 8
def test_gpa_is_none_when_nothing_is_graded():
    """Пока нет ни одной итоговой оценки (или нет курсов), GPA равен None, а не нулю."""
    assert summarize([]).gpa is None
    assert summarize([(reg(20, 20), course(3), False)]).gpa is None
    assert summarize([]).credits_taken == 0


# 9
def test_closed_semester_without_exam_counts_as_a_fail():
    """Если семестр закончился без экзамена, курс становится F и входит в GPA как 0."""
    assert summarize([(reg(28, 27), course(3), True)]).gpa == 0.0
    assert summarize([(reg(28, 27), course(3), False)]).gpa is None


# 10
def test_ects_count_only_passed_courses_and_ignore_missing_values():
    """ECTS зарабатываются только за сданные курсы; пустой ECTS считается нулём."""
    rows = [
        (reg(30, 30, 40), course(3, ects=5), False),
        (reg(15, 15, 10), course(3, ects=6), False),  # F
        (reg(30, 30, 40), course(3, ects=None), False),
    ]
    summary = summarize(rows)
    assert (summary.ects_taken, summary.ects_earned) == (11, 5)


# 11
def test_required_final_is_always_within_the_exam_range():
    """Нужный балл экзамена от 0 до 40 (или None), округляется вверх и всегда достаточен."""
    for base in [30, 30.01, 45.5, 52.5, 60, 75.25, 90, 100]:
        for low, *_ in SCALE[:-1]:
            need = required_final(base, low)
            assert need is None or 0 <= need <= 40, (base, low, need)
            if need is not None:
                assert round(base + need, 2) >= low, (base, low, need)  # хватает на оценку
    # Доли сотой округляются вверх: 25.001 недостаточно, нужно 25.01.
    assert required_final(49.999, 75) == 25.01
    assert required_final(49.99, 75) == 25.01


# ------------------------------------------------------------------------------- HTTP API


# 12
async def test_forecast_without_changes_matches_the_transcript(client, data, headers, db_factory):
    """Прогноз без изменённых баллов совпадает с текущим: GPA тот же, изменение равно нулю."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student, teacher = await headers(data.actors[0]), await headers(data.teacher)
    registration = await enroll(client, student, data)
    marks = {"attestation_1": 25.5, "attestation_2": 27, "final_exam": 35}
    await grade(client, teacher, data.sections[0], registration, **marks)

    body = {"courses": [{"section_id": data.sections[0]}]}
    result = (await client.post(FORECAST, headers=student, json=body)).json()
    assert result["projected"] == result["current"]
    assert result["gpa_change"] == 0.0
    assert result["courses"][0]["projected_letter"] == result["courses"][0]["current_letter"]


# 13
async def test_forecast_gpa_equals_the_real_gpa_after_the_marks_are_saved(
    client, data, headers, db_factory
):
    """GPA из прогноза совпадает с настоящим GPA в транскрипте, когда баллы реально выставлены."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student, teacher = await headers(data.actors[0]), await headers(data.teacher)
    registration = await enroll(client, student, data)
    section = data.sections[0]
    await grade(client, teacher, section, registration, attestation_1=28, attestation_2=26)

    change = {"section_id": section, "final_exam": 33}
    predicted = (await client.post(FORECAST, headers=student, json={"courses": [change]})).json()

    await grade(
        client, teacher, section, registration, attestation_1=28, attestation_2=26, final_exam=33
    )
    real = (await client.get(f"{API}/students/me/grades", headers=student)).json()
    assert predicted["projected"]["gpa"] == real["summary"]["gpa"]
    assert predicted["courses"][0]["projected_total"] == real["semesters"][0]["courses"][0]["total"]


# 14
async def test_forecast_is_cumulative_across_semesters(client, data, headers, db_factory):
    """GPA считается по всем семестрам, а изменённым помечен только указанный курс."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student, teacher = await headers(data.actors[0]), await headers(data.teacher)
    first = await enroll(client, student, data)
    second = (
        await client.post(
            f"{API}/registrations",
            headers=student,
            json={"section_id": data.sections[4], "semester_id": data.semesters[1]},
        )
    ).json()["registration_id"]
    await grade(
        client,
        teacher,
        data.sections[0],
        first,
        attestation_1=25.5,
        attestation_2=27,
        final_exam=35,
    )
    await grade(
        client, teacher, data.sections[4], second, attestation_1=30, attestation_2=30, final_exam=40
    )

    change = {"section_id": data.sections[4], "final_exam": 30}  # A (100) -> A- (90)
    result = (await client.post(FORECAST, headers=student, json={"courses": [change]})).json()
    assert result["current"]["credits_taken"] == result["projected"]["credits_taken"] == 6
    assert result["projected"]["gpa"] == 3.5  # (3.33 + 3.67) / 2
    assert [c["changed"] for c in result["courses"]] == [False, True]
    assert result["gpa_change"] < 0


# 15
async def test_forecast_never_changes_stored_marks(client, data, headers, db_factory):
    """Расчёт прогноза только читает данные: оценки в базе до и после запроса одинаковые."""
    from sqlalchemy import text

    await set_semester(db_factory, data.semesters[0], ended=False)
    student, teacher = await headers(data.actors[0]), await headers(data.teacher)
    registration = await enroll(client, student, data)
    await grade(client, teacher, data.sections[0], registration, attestation_1=20, attestation_2=22)
    query = "SELECT attestation_1, attestation_2, final_exam, status FROM registrations"

    async def snapshot():
        async with db_factory() as db:
            return (await db.execute(text(query))).all()

    before = await snapshot()
    body = {"courses": [{"section_id": data.sections[0], "final_exam": 40, "attestation_1": 30}]}
    assert (await client.post(FORECAST, headers=student, json=body)).status_code == 200
    assert (
        await client.get(f"{FORECAST}/sections/{data.sections[0]}", headers=student)
    ).status_code == 200
    assert await snapshot() == before


# 16
async def test_targets_admission_boundary(client, data, headers, db_factory):
    """Цели по экзамену: при 30 баллах допуск есть, при 29.99 допуска нет и оценки недостижимы."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    await enroll(client, student, data)
    url = f"{FORECAST}/sections/{data.sections[0]}"

    on_edge = (
        await client.get(url, params={"attestation_1": 15, "attestation_2": 15}, headers=student)
    ).json()
    assert on_edge["admitted"] is True and on_edge["points_before_final"] == 30
    assert on_edge["options"][-1]["letter"] == "D" and on_edge["options"][-1]["reachable"] is True

    below = (
        await client.get(url, params={"attestation_1": 14.99, "attestation_2": 15}, headers=student)
    ).json()
    assert below["admitted"] is False
    assert not any(option["reachable"] for option in below["options"])


# 17
async def test_targets_reject_marks_outside_the_scale(client, data, headers, db_factory):
    """Баллы аттестации вне диапазона 0-30 отклоняются (422), границы 0 и 30 принимаются."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    await enroll(client, student, data)
    url = f"{FORECAST}/sections/{data.sections[0]}"
    for params in ({"attestation_1": -1}, {"attestation_2": 30.01}, {"attestation_1": "abc"}):
        assert (await client.get(url, params=params, headers=student)).status_code == 422, params
    edges = {"attestation_1": 0, "attestation_2": 30}
    assert (await client.get(url, params=edges, headers=student)).status_code == 200


# 18
async def test_perfect_attestations_make_every_letter_reachable(client, data, headers, db_factory):
    """При двух аттестациях по 30 достижима любая оценка: на A нужно 35 баллов, на D нуль."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    await enroll(client, student, data)
    params = {"attestation_1": 30, "attestation_2": 30}
    url = f"{FORECAST}/sections/{data.sections[0]}"
    options = (await client.get(url, params=params, headers=student)).json()["options"]
    assert all(option["reachable"] for option in options)
    assert options[0]["letter"] == "A" and options[0]["required_final_exam"] == 35.0
    needs = [option["required_final_exam"] for option in options]
    assert needs == sorted(needs) or needs == sorted(needs, reverse=True)
    assert options[-1]["required_final_exam"] == 0.0


# 19
async def test_only_students_can_use_the_calculator(client, data, headers):
    """Админ и преподаватель получают 403, а без токена доступ закрыт (401) для обоих запросов."""
    body = {"courses": [{"section_id": data.sections[0]}]}
    url = f"{FORECAST}/sections/{data.sections[0]}"
    for actor in (data.admin, data.teacher):
        who = await headers(actor)
        assert (await client.post(FORECAST, headers=who, json=body)).status_code == 403
        assert (await client.get(url, headers=who)).status_code == 403
    assert (await client.post(FORECAST, json=body)).status_code == 401
    assert (await client.get(url)).status_code == 401


# 20
async def test_student_cannot_forecast_a_section_they_are_not_in(client, data, headers, db_factory):
    """Студент не видит чужой курс: секция другого студента даёт 404 NOT_ENROLLED."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    owner, outsider = await headers(data.actors[0]), await headers(data.actors[1])
    await enroll(client, owner, data)
    section = data.sections[0]

    targets = await client.get(f"{FORECAST}/sections/{section}", headers=outsider)
    assert targets.status_code == 404 and targets.json()["error"]["code"] == "NOT_ENROLLED"
    body = {"courses": [{"section_id": section, "final_exam": 40}]}
    forecast = await client.post(FORECAST, headers=outsider, json=body)
    assert forecast.status_code == 404 and forecast.json()["error"]["code"] == "NOT_ENROLLED"


# 21
async def test_forecast_rejects_malformed_payloads(client, data, headers, db_factory):
    """Некорректный запрос прогноза отклоняется (422): пустой, лишние поля, неверные значения."""
    await set_semester(db_factory, data.semesters[0], ended=False)
    student = await headers(data.actors[0])
    await enroll(client, student, data)
    section = data.sections[0]
    bad_bodies = [
        {},
        {"courses": []},
        {"courses": [{"section_id": 0}]},
        {"courses": [{"section_id": section, "final_exam": -1}]},
        {"courses": [{"section_id": section, "attestation_2": 30.5}]},
        {"courses": [{"section_id": section, "final_exam": "ten"}]},
        {"courses": [{"section_id": section, "bonus": 5}]},
        {"courses": [{"section_id": section}] * 2},
        {"courses": [{"section_id": i} for i in range(1, 32)]},
    ]
    for body in bad_bodies:
        response = await client.post(FORECAST, headers=student, json=body)
        assert response.status_code == 422, body
        assert response.json()["error"]["code"] in {"VALIDATION_ERROR", "DUPLICATE_SECTION"}
