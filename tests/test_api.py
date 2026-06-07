from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import app.config as config
from app.database import init_db
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch, tmp_path):
    db_path = tmp_path / "events.db"
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    init_db()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def future_date(days: int = 7) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def test_create_event_success(client):
    response = client.post(
        "/events",
        json={
            "name": "Python Workshop",
            "total_seats": 50,
            "event_date": future_date(),
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Python Workshop"
    assert body["total_seats"] == 50
    assert body["available_seats"] == 50
    assert body["total_registrations"] == 0


def test_create_event_duplicate_name(client):
    payload = {
        "name": "Duplicate Event",
        "total_seats": 10,
        "event_date": future_date(),
    }
    assert client.post("/events", json=payload).status_code == 201
    response = client.post("/events", json=payload)
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_create_event_invalid_seats(client):
    response = client.post(
        "/events",
        json={
            "name": "Bad Seats",
            "total_seats": 0,
            "event_date": future_date(),
        },
    )
    assert response.status_code == 422


def test_create_event_past_date(client):
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    response = client.post(
        "/events",
        json={
            "name": "Past Event",
            "total_seats": 10,
            "event_date": past,
        },
    )
    assert response.status_code == 422


def test_register_and_cancel(client):
    event = client.post(
        "/events",
        json={"name": "Meetup", "total_seats": 2, "event_date": future_date()},
    ).json()

    reg = client.post(
        "/registrations",
        json={"user_name": "Alice", "event_id": event["id"]},
    )
    assert reg.status_code == 201
    assert "registered_at" in reg.json()

    event_after = client.get(f"/events/{event['id']}").json()
    assert event_after["available_seats"] == 1
    assert event_after["total_registrations"] == 1

    cancel = client.post(
        "/registrations/cancel",
        json={"user_name": "Alice", "event_id": event["id"]},
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"

    event_final = client.get(f"/events/{event['id']}").json()
    assert event_final["available_seats"] == 2
    assert event_final["total_registrations"] == 0

    registrations = client.get(f"/events/{event['id']}/registrations").json()
    assert registrations == []


def test_duplicate_registration_rejected(client):
    event = client.post(
        "/events",
        json={"name": "Conf", "total_seats": 5, "event_date": future_date()},
    ).json()

    payload = {"user_name": "Bob", "event_id": event["id"]}
    assert client.post("/registrations", json=payload).status_code == 201
    duplicate = client.post("/registrations", json=payload)
    assert duplicate.status_code == 409


def test_event_full_rejected(client):
    event = client.post(
        "/events",
        json={"name": "Small Room", "total_seats": 1, "event_date": future_date()},
    ).json()

    assert (
        client.post(
            "/registrations",
            json={"user_name": "User1", "event_id": event["id"]},
        ).status_code
        == 201
    )

    full = client.post(
        "/registrations",
        json={"user_name": "User2", "event_id": event["id"]},
    )
    assert full.status_code == 409
    assert "full" in full.json()["detail"].lower()


def test_list_events_sort_and_filter(client):
    client.post(
        "/events",
        json={
            "name": "Later Event",
            "total_seats": 10,
            "event_date": future_date(30),
        },
    )
    client.post(
        "/events",
        json={
            "name": "Soon Event",
            "total_seats": 10,
            "event_date": future_date(5),
        },
    )

    sorted_events = client.get("/events?sort_by_date=true").json()
    assert sorted_events[0]["name"] == "Soon Event"

    upcoming = client.get("/events?upcoming_only=true").json()
    assert len(upcoming) == 2


def test_concurrent_registrations_do_not_overbook(client):
    event = client.post(
        "/events",
        json={"name": "Race Test", "total_seats": 3, "event_date": future_date()},
    ).json()
    event_id = event["id"]

    def register(name: str):
        return client.post(
            "/registrations",
            json={"user_name": name, "event_id": event_id},
        )

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(register, f"User{i}") for i in range(10)]
        results = [future.result() for future in as_completed(futures)]

    success = [r for r in results if r.status_code == 201]
    rejected = [r for r in results if r.status_code == 409]

    assert len(success) == 3
    assert len(rejected) == 7

    final = client.get(f"/events/{event_id}").json()
    assert final["available_seats"] == 0
    assert final["total_registrations"] == 3
