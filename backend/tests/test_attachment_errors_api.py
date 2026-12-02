"""Rejected input for support chat and direct messaging."""

import pytest

from app.modules.chat import service as chat_service
from app.modules.messaging import service as messaging_service


@pytest.fixture(autouse=True)
def isolated_media(tmp_path, monkeypatch):
    for service in (chat_service, messaging_service):
        monkeypatch.setattr(service, "ATTACHMENTS_DIR", tmp_path)
        monkeypatch.setattr(service, "MAX_ATTACHMENT_BYTES", 8)


async def enroll(client, data, token):
    response = await client.post(
        "/api/v1/registrations",
        headers=token,
        json={"section_id": data.sections[0], "semester_id": data.semesters[0]},
    )
    assert response.status_code == 201, response.text


@pytest.mark.parametrize("area", ["chat", "messaging"])
@pytest.mark.parametrize(
    "content,content_type,status,code",
    [
        (b"text", "text/plain", 415, "UNSUPPORTED_MEDIA_TYPE"),
        (b"", "image/png", 422, "EMPTY_FILE"),
        (b"123456789", "image/png", 413, "FILE_TOO_LARGE"),
    ],
)
async def test_bad_attachment_is_rejected(
    client, data, headers, tmp_path, area, content, content_type, status, code
):
    token = await headers(data.actors[0])
    url = (
        "/api/v1/chat/threads/me/messages"
        if area == "chat"
        else f"/api/v1/messaging/with/{data.teacher.id}/messages"
    )
    response = await client.post(url, headers=token, files={"file": ("a", content, content_type)})
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    assert list(tmp_path.iterdir()) == []  # Nothing is written for a rejected upload.


@pytest.mark.parametrize("area", ["chat", "messaging"])
async def test_message_without_attachment_has_nothing_to_download(client, data, headers, area):
    token = await headers(data.actors[0])
    await enroll(client, data, token)
    url = (
        "/api/v1/chat/threads/me/messages"
        if area == "chat"
        else f"/api/v1/messaging/with/{data.teacher.id}/messages"
    )
    sent = await client.post(url, headers=token, data={"body": "text only"})
    assert sent.status_code == 201, sent.text

    response = await client.get(
        f"/api/v1/{area}/messages/{sent.json()['id']}/attachment", headers=token
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ATTACHMENT_NOT_FOUND"


async def test_direct_messaging_rejects_wrong_counterparts(client, data, headers):
    student = await headers(data.actors[0])

    classmate = await client.get(
        f"/api/v1/messaging/with/{data.actors[1].id}/messages", headers=student
    )
    assert classmate.status_code == 400
    assert classmate.json()["error"]["code"] == "INVALID_COUNTERPART"

    not_my_teacher = await client.post(
        f"/api/v1/messaging/with/{data.other_teacher.id}/messages",
        headers=student,
        data={"body": "hello"},
    )
    assert not_my_teacher.status_code == 403
    assert not_my_teacher.json()["error"]["code"] == "NOT_A_TEACHER_OR_STUDENT_OF"


async def test_marking_an_empty_conversation_as_read_is_harmless(client, data, headers):
    student = await headers(data.actors[0])
    for url in ("/api/v1/chat/threads/me/read", f"/api/v1/messaging/with/{data.teacher.id}/read"):
        response = await client.post(url, headers=student)
        assert response.status_code == 200
        assert response.json() == {"message": "No messages yet."}


async def test_admin_has_no_support_thread_of_their_own(client, data, headers):
    admin = await headers(data.admin)
    response = await client.get("/api/v1/chat/threads/me", headers=admin)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "ADMIN_HAS_NO_THREAD"
