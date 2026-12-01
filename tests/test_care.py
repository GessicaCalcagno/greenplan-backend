import uuid
from datetime import datetime, timedelta, timezone

from app.models.care_event import CareEvent
from app.models.reminder import Reminder
from tests.test_auth import auth_headers
from tests.test_project_plants import count, make_plant, make_project


def setup(client, email="gessy@example.com", status="owned", interval=None):
    headers = auth_headers(client, email)
    project_id = make_project(client, headers)
    plant_id = make_plant(external_id=uuid.uuid4().hex[:8])
    pp = client.post(
        f"/projects/{project_id}/plants",
        json={"plant_id": plant_id, "nickname": "Pippo", "status": status},
        headers=headers,
    ).json()["id"]
    if interval:
        client.patch(f"/projects/{project_id}/plants/{pp}", json={"watering_interval_days": interval}, headers=headers)
    return headers, project_id, pp


def events_url(project_id, pp):
    return f"/projects/{project_id}/plants/{pp}/care-events"


def water(client, headers, project_id, pp, **extra):
    return client.post(events_url(project_id, pp), json={"activity_type": "watering", **extra}, headers=headers)


def pending(client, headers, pp):
    return client.get("/reminders", params={"status": "pending", "project_plant_id": pp}, headers=headers).json()


def parse(value):
    return datetime.fromisoformat(value)


def close(a, b, seconds=120):
    return abs((a - b).total_seconds()) < seconds


def now():
    return datetime.now(timezone.utc)


# --- Annaffiata oggi e diario ---

def test_watering_without_interval_suggests_reminder(client):
    headers, project_id, pp = setup(client)
    res = water(client, headers, project_id, pp)
    assert res.status_code == 201
    body = res.json()
    assert body["activity_type"] == "watering"
    assert body["suggest_reminder"] is True
    assert body["next_reminder"] is None
    assert pending(client, headers, pp) == []


def test_setting_interval_creates_pending_reminder(client):
    headers, project_id, pp = setup(client, interval=7)
    reminders = pending(client, headers, pp)
    assert len(reminders) == 1
    assert reminders[0]["activity_type"] == "watering"
    assert close(parse(reminders[0]["due_date"]), now() + timedelta(days=7))
    assert "Pippo" in reminders[0]["message"]


def test_watering_closes_old_reminder_and_creates_next(client):
    headers, project_id, pp = setup(client, interval=7)
    old = pending(client, headers, pp)[0]
    body = water(client, headers, project_id, pp).json()
    assert body["suggest_reminder"] is False
    new = pending(client, headers, pp)
    assert len(new) == 1
    assert new[0]["id"] != old["id"]
    assert body["next_reminder"]["id"] == new[0]["id"]
    done = client.get("/reminders", params={"status": "completed", "project_plant_id": pp}, headers=headers).json()
    assert [r["id"] for r in done] == [old["id"]]
    assert close(parse(new[0]["due_date"]), parse(body["done_at"]) + timedelta(days=7))


def test_backdated_watering_sets_reminder_from_that_date(client):
    headers, project_id, pp = setup(client, interval=7)
    three_days_ago = now() - timedelta(days=3)
    res = water(client, headers, project_id, pp, done_at=three_days_ago.isoformat())
    assert res.status_code == 201
    assert close(parse(pending(client, headers, pp)[0]["due_date"]), three_days_ago + timedelta(days=7))


def test_future_done_at_rejected(client):
    headers, project_id, pp = setup(client)
    tomorrow = (now() + timedelta(days=1)).isoformat()
    assert water(client, headers, project_id, pp, done_at=tomorrow).status_code == 422


def test_care_event_on_wishlist_rejected(client):
    headers, project_id, pp = setup(client, status="wishlist")
    assert water(client, headers, project_id, pp).status_code == 422


def test_invalid_activity_type_rejected(client):
    headers, project_id, pp = setup(client)
    res = client.post(events_url(project_id, pp), json={"activity_type": "danza"}, headers=headers)
    assert res.status_code == 422


def test_diary_is_most_recent_first(client):
    headers, project_id, pp = setup(client)
    water(client, headers, project_id, pp, done_at=(now() - timedelta(days=5)).isoformat())
    client.post(
        events_url(project_id, pp),
        json={"activity_type": "pruning", "done_at": (now() - timedelta(days=1)).isoformat()},
        headers=headers,
    )
    events = client.get(events_url(project_id, pp), headers=headers).json()
    assert [e["activity_type"] for e in events] == ["pruning", "watering"]


def test_other_activity_does_not_touch_watering_reminder(client):
    headers, project_id, pp = setup(client, interval=7)
    before = pending(client, headers, pp)
    res = client.post(
        events_url(project_id, pp), json={"activity_type": "fertilizing", "note": "Concime liquido"}, headers=headers
    )
    assert res.status_code == 201
    assert res.json()["suggest_reminder"] is False
    assert pending(client, headers, pp) == before


def test_clearing_interval_removes_pending_reminder(client):
    headers, project_id, pp = setup(client, interval=7)
    client.patch(f"/projects/{project_id}/plants/{pp}", json={"watering_interval_days": None}, headers=headers)
    assert pending(client, headers, pp) == []


def test_moving_to_wishlist_removes_pending_reminder(client):
    headers, project_id, pp = setup(client, interval=7)
    client.patch(f"/projects/{project_id}/plants/{pp}", json={"status": "wishlist"}, headers=headers)
    assert pending(client, headers, pp) == []


def test_changing_interval_updates_the_same_reminder(client):
    headers, project_id, pp = setup(client, interval=7)
    first = pending(client, headers, pp)[0]
    client.patch(f"/projects/{project_id}/plants/{pp}", json={"watering_interval_days": 14}, headers=headers)
    second = pending(client, headers, pp)
    assert len(second) == 1
    assert second[0]["id"] == first["id"]
    assert close(parse(second[0]["due_date"]), now() + timedelta(days=14))


def test_delete_care_event_and_ownership(client):
    headers_a, project_id, pp = setup(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    event = water(client, headers_a, project_id, pp).json()
    assert client.delete(f"/care-events/{event['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/care-events/{event['id']}", headers=headers_a).status_code == 204
    assert client.get(events_url(project_id, pp), headers=headers_a).json() == []


def test_deleting_latest_watering_recomputes_reminder(client):
    headers, project_id, pp = setup(client, interval=7)
    older = now() - timedelta(days=3)
    water(client, headers, project_id, pp, done_at=older.isoformat())
    latest = water(client, headers, project_id, pp).json()
    client.delete(f"/care-events/{latest['id']}", headers=headers)
    reminders = pending(client, headers, pp)
    assert len(reminders) == 1
    assert close(parse(reminders[0]["due_date"]), older + timedelta(days=7))


def test_care_events_of_foreign_plant_are_404(client):
    headers_a, project_id, pp = setup(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    assert client.get(events_url(project_id, pp), headers=headers_b).status_code == 404
    assert water(client, headers_b, project_id, pp).status_code == 404


# --- /reminders ---

def reminder_payload(pp, **extra):
    data = {
        "project_plant_id": pp,
        "title": "Concima Pippo",
        "activity_type": "fertilizing",
        "due_date": (now() + timedelta(days=2)).isoformat(),
    }
    data.update(extra)
    return data


def test_manual_reminder_created(client):
    headers, project_id, pp = setup(client)
    res = client.post("/reminders", json=reminder_payload(pp), headers=headers)
    assert res.status_code == 201
    assert res.json()["status"] == "pending"


def test_manual_watering_reminder_rejected(client):
    headers, project_id, pp = setup(client)
    res = client.post("/reminders", json=reminder_payload(pp, activity_type="watering"), headers=headers)
    assert res.status_code == 422


def test_manual_reminder_on_wishlist_rejected(client):
    headers, project_id, pp = setup(client, status="wishlist")
    assert client.post("/reminders", json=reminder_payload(pp), headers=headers).status_code == 422


def test_completing_manual_reminder_creates_care_event(client):
    headers, project_id, pp = setup(client)
    reminder = client.post("/reminders", json=reminder_payload(pp), headers=headers).json()
    res = client.patch(f"/reminders/{reminder['id']}", json={"status": "completed"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "completed"
    assert res.json()["completed_at"] is not None
    events = client.get(events_url(project_id, pp), headers=headers).json()
    assert [e["activity_type"] for e in events] == ["fertilizing"]


def test_skipping_manual_reminder(client):
    headers, project_id, pp = setup(client)
    reminder = client.post("/reminders", json=reminder_payload(pp), headers=headers).json()
    res = client.patch(f"/reminders/{reminder['id']}", json={"status": "skipped"}, headers=headers)
    assert res.json()["status"] == "skipped"
    assert client.get(events_url(project_id, pp), headers=headers).json() == []


def test_skipping_watering_reminder_rejected(client):
    headers, project_id, pp = setup(client, interval=7)
    reminder = pending(client, headers, pp)[0]
    res = client.patch(f"/reminders/{reminder['id']}", json={"status": "skipped"}, headers=headers)
    assert res.status_code == 422


def test_completing_watering_reminder_acts_like_watering(client):
    headers, project_id, pp = setup(client, interval=7)
    old = pending(client, headers, pp)[0]
    res = client.patch(f"/reminders/{old['id']}", json={"status": "completed"}, headers=headers)
    assert res.status_code == 200
    events = client.get(events_url(project_id, pp), headers=headers).json()
    assert [e["activity_type"] for e in events] == ["watering"]
    new = pending(client, headers, pp)
    assert len(new) == 1
    assert new[0]["id"] != old["id"]


def test_cannot_close_a_reminder_twice(client):
    headers, project_id, pp = setup(client)
    reminder = client.post("/reminders", json=reminder_payload(pp), headers=headers).json()
    url = f"/reminders/{reminder['id']}"
    assert client.patch(url, json={"status": "completed"}, headers=headers).status_code == 200
    assert client.patch(url, json={"status": "completed"}, headers=headers).status_code == 422


def test_reminders_of_other_user_are_hidden(client):
    headers_a, project_id, pp = setup(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    reminder = client.post("/reminders", json=reminder_payload(pp), headers=headers_a).json()
    assert client.get("/reminders", headers=headers_b).json() == []
    assert client.patch(f"/reminders/{reminder['id']}", json={"status": "completed"}, headers=headers_b).status_code == 404
    assert client.delete(f"/reminders/{reminder['id']}", headers=headers_b).status_code == 404
    assert client.post("/reminders", json=reminder_payload(pp), headers=headers_b).status_code == 404


def test_reminders_filter_by_status(client):
    headers, project_id, pp = setup(client)
    first = client.post("/reminders", json=reminder_payload(pp), headers=headers).json()
    client.post("/reminders", json=reminder_payload(pp, title="Pota Pippo", activity_type="pruning"), headers=headers)
    client.patch(f"/reminders/{first['id']}", json={"status": "skipped"}, headers=headers)
    assert len(client.get("/reminders", params={"status": "pending"}, headers=headers).json()) == 1
    assert len(client.get("/reminders", params={"status": "skipped"}, headers=headers).json()) == 1
    assert len(client.get("/reminders", headers=headers).json()) == 2


def test_delete_reminder(client):
    headers, project_id, pp = setup(client)
    reminder = client.post("/reminders", json=reminder_payload(pp), headers=headers).json()
    assert client.delete(f"/reminders/{reminder['id']}", headers=headers).status_code == 204
    assert client.get("/reminders", headers=headers).json() == []


def test_deleting_project_cascades_diary_and_reminders(client):
    headers, project_id, pp = setup(client, interval=7)
    water(client, headers, project_id, pp)
    assert count(CareEvent) == 1
    assert count(Reminder) >= 1
    client.delete(f"/projects/{project_id}", headers=headers)
    assert count(CareEvent) == 0
    assert count(Reminder) == 0



# --- date senza fuso orario ---

def test_done_at_without_timezone_rejected(client):
    headers, project_id, pp = setup(client)
    res = water(client, headers, project_id, pp, done_at="2026-12-01T10:30")
    assert res.status_code == 422


def test_done_at_with_offset_is_accepted_and_correct(client):
    headers, project_id, pp = setup(client)
    local = datetime.now(timezone(timedelta(hours=1))).replace(microsecond=0) - timedelta(hours=1)
    res = water(client, headers, project_id, pp, done_at=local.isoformat())
    assert res.status_code < 300
    assert close(parse(res.json()["done_at"]), local)


def test_reminder_without_timezone_rejected(client):
    headers, project_id, pp = setup(client)
    payload = reminder_payload(pp, due_date="2026-12-01T10:30")
    assert client.post("/reminders", json=payload, headers=headers).status_code == 422


def test_reminder_with_offset_is_accepted_and_correct(client):
    headers, project_id, pp = setup(client)
    due = datetime.now(timezone(timedelta(hours=1))).replace(microsecond=0) + timedelta(days=2)
    res = client.post("/reminders", json=reminder_payload(pp, due_date=due.isoformat()), headers=headers)
    assert res.status_code < 300
    assert close(parse(res.json()["due_date"]), due)


def test_reminder_update_without_timezone_rejected(client):
    headers, project_id, pp = setup(client)
    reminder = client.post("/reminders", json=reminder_payload(pp), headers=headers).json()
    res = client.patch(f"/reminders/{reminder['id']}", json={"due_date": "2026-12-01T10:30"}, headers=headers)
    assert res.status_code == 422