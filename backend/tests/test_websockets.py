"""Live delivery over both WebSocket endpoints, using real tickets and the PostgreSQL data."""

import asyncio

import pytest
from fastapi import WebSocketDisconnect

from app.modules.chat import router as chat_router
from app.modules.chat import service as chat_service
from app.modules.messaging import router as messaging_router
from app.modules.messaging import service as messaging_service


@pytest.fixture(autouse=True)
def ticket_lookups_use_the_test_database(db_factory, monkeypatch):
    # Both services import SessionFactory directly, so the shared fixture does not cover them.
    for service in (chat_service, messaging_service):
        monkeypatch.setattr(service, "SessionFactory", db_factory)


class FakeSocket:
    """The parts of fastapi.WebSocket that the endpoints use. Stays open until hang_up()."""

    def __init__(self, ticket=None):
        self.query_params = {"ticket": ticket} if ticket else {}
        self.accepted = asyncio.Event()
        self.closed_with = None
        self.sent = []
        self._hang_up = asyncio.Event()

    async def accept(self):
        self.accepted.set()

    async def close(self, code=1000):
        self.closed_with = code

    async def receive_text(self):
        await self._hang_up.wait()
        raise WebSocketDisconnect()

    async def send_json(self, payload):
        self.sent.append(payload)

    def hang_up(self):
        self._hang_up.set()


async def open_socket(endpoint, ticket):
    socket = FakeSocket(ticket)
    task = asyncio.create_task(endpoint(socket))
    await asyncio.wait_for(socket.accepted.wait(), timeout=5)
    return socket, task


@pytest.mark.parametrize("endpoint", [chat_router.chat_ws, messaging_router.messaging_ws])
@pytest.mark.parametrize("ticket", [None, "unknown-ticket"])
async def test_socket_without_a_valid_ticket_is_closed(db_factory, endpoint, ticket):
    socket = FakeSocket(ticket)
    await endpoint(socket)
    assert socket.closed_with == 4401
    assert not socket.accepted.is_set()


async def test_admin_cannot_open_the_direct_messaging_socket(data):
    socket = FakeSocket(messaging_service.issue_ticket(data.admin.id))
    await messaging_router.messaging_ws(socket)
    assert socket.closed_with == 4401


async def test_support_message_reaches_owner_and_admin_only(client, data, headers):
    student = await headers(data.actors[0])
    owner, owner_task = await open_socket(
        chat_router.chat_ws, chat_service.issue_ticket(data.actors[0].id)
    )
    admin, admin_task = await open_socket(
        chat_router.chat_ws, chat_service.issue_ticket(data.admin.id)
    )
    stranger, stranger_task = await open_socket(
        chat_router.chat_ws, chat_service.issue_ticket(data.actors[1].id)
    )
    try:
        sent = await client.post(
            "/api/v1/chat/threads/me/messages", headers=student, data={"body": "ping"}
        )
        assert sent.status_code == 201
        assert [m["message"]["body"] for m in owner.sent] == ["ping"]
        assert [m["message"]["body"] for m in admin.sent] == ["ping"]
        assert stranger.sent == []
    finally:
        for socket in (owner, admin, stranger):
            socket.hang_up()
        await asyncio.gather(owner_task, admin_task, stranger_task)

    # Closed sockets are removed, so later messages are not pushed to them.
    await client.post("/api/v1/chat/threads/me/messages", headers=student, data={"body": "again"})
    assert len(owner.sent) == 1
    assert len(admin.sent) == 1


async def test_direct_message_is_pushed_to_both_participants(client, data, headers):
    student = await headers(data.actors[0])
    enrolled = await client.post(
        "/api/v1/registrations",
        headers=student,
        json={"section_id": data.sections[0], "semester_id": data.semesters[0]},
    )
    assert enrolled.status_code == 201

    ids = (data.teacher.id, data.actors[0].id, data.other_teacher.id)
    opened = [
        await open_socket(messaging_router.messaging_ws, messaging_service.issue_ticket(i))
        for i in ids
    ]
    (teacher, _), (pupil, _), (outsider, _) = opened
    try:
        sent = await client.post(
            f"/api/v1/messaging/with/{data.teacher.id}/messages",
            headers=student,
            data={"body": "question"},
        )
        assert sent.status_code == 201, sent.text
        assert [m["message"]["body"] for m in teacher.sent] == ["question"]
        assert [m["message"]["body"] for m in pupil.sent] == ["question"]
        assert outsider.sent == []
    finally:
        for socket, _ in opened:
            socket.hang_up()
        await asyncio.gather(*(task for _, task in opened))
