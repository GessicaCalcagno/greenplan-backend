import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models.reminder import Reminder
from tests.conftest import TestingSession
from tests.test_auth import auth_headers
from tests.test_care import events_url, now, setup, water


def set_due(pp_id, delta: timedelta):
    db = TestingSession()
    for reminder in db.scalars(select(Reminder).where(Reminder.project_plant_id == uuid.UUID(pp_id))):
        reminder.due_date = datetime.now(timezone.utc) + delta
    db.commit()
    db.close()


def mood(client, headers, **params):
    res = client.get("/buddy/message", params=params, headers=headers)
    assert res.status_code == 200
    return res.json()


def test_requires_auth(client):
    assert client.get("/buddy/message").status_code == 401


def test_happy_without_reminders(client):
    headers = auth_headers(client)
    body = mood(client, headers)
    assert body["mood"] == "happy"
    assert body["project_plant_id"] is None
    assert body["message"]


def test_happy_when_reminder_is_in_the_future(client):
    headers, project_id, pp = setup(client, interval=7)
    assert mood(client, headers)["mood"] == "happy"


def test_thirsty_when_watering_is_due(client):
    headers, project_id, pp = setup(client, interval=7)
    set_due(pp, timedelta(hours=-1))
    body = mood(client, headers)
    assert body["mood"] == "thirsty"
    assert body["project_plant_id"] == pp
    assert "Pippo" in body["message"]


def test_ignored_when_overdue_more_than_two_days(client):
    headers, project_id, pp = setup(client, interval=7)
    set_due(pp, timedelta(days=-3))
    body = mood(client, headers)
    assert body["mood"] == "ignored"
    assert "Pippo" in body["message"]


def test_two_days_exactly_is_not_yet_ignored(client):
    headers, project_id, pp = setup(client, interval=7)
    set_due(pp, timedelta(days=-1, hours=-23))
    assert mood(client, headers)["mood"] == "thirsty"


def test_ignored_wins_over_thirsty(client):
    headers, project_id_a, pp_a = setup(client, interval=7)
    headers, project_id_b, pp_b = setup(client, interval=7)
    set_due(pp_a, timedelta(hours=-1))
    set_due(pp_b, timedelta(days=-5))
    body = mood(client, headers)
    assert body["mood"] == "ignored"
    assert body["project_plant_id"] == pp_b


def test_other_activity_overdue_one_day_is_not_thirsty(client):
    headers, project_id, pp = setup(client)
    due = (now() - timedelta(days=1)).isoformat()
    client.post(
        "/reminders",
        json={"project_plant_id": pp, "title": "Concima", "activity_type": "fertilizing", "due_date": due},
        headers=headers,
    )
    assert mood(client, headers)["mood"] == "happy"


def test_other_activity_overdue_three_days_is_ignored(client):
    headers, project_id, pp = setup(client)
    due = (now() - timedelta(days=3)).isoformat()
    client.post(
        "/reminders",
        json={"project_plant_id": pp, "title": "Concima", "activity_type": "fertilizing", "due_date": due},
        headers=headers,
    )
    assert mood(client, headers)["mood"] == "ignored"


def test_project_filter(client):
    headers, project_a, pp_a = setup(client, interval=7)
    headers, project_b, pp_b = setup(client, interval=7)
    set_due(pp_a, timedelta(hours=-1))
    assert mood(client, headers, project_id=project_a)["mood"] == "thirsty"
    assert mood(client, headers, project_id=project_b)["mood"] == "happy"


def test_foreign_project_is_404(client):
    headers_a, project_id, pp = setup(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    res = client.get("/buddy/message", params={"project_id": project_id}, headers=headers_b)
    assert res.status_code == 404


def test_other_users_reminders_are_ignored(client):
    headers_a, project_id, pp = setup(client, "a@example.com", interval=7)
    headers_b = auth_headers(client, "b@example.com")
    set_due(pp, timedelta(days=-5))
    assert mood(client, headers_b)["mood"] == "happy"


def test_watering_makes_florì_happy_again(client):
    headers, project_id, pp = setup(client, interval=7)
    set_due(pp, timedelta(days=-3))
    assert mood(client, headers)["mood"] == "ignored"
    water(client, headers, project_id, pp)
    assert mood(client, headers)["mood"] == "happy"