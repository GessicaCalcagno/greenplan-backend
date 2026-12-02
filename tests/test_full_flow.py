import uuid
from datetime import timedelta

from tests.test_buddy import mood, set_due
from tests.test_care import events_url, pending, water
from tests.test_project_plants import make_plant


def test_full_user_journey(client):
    # 1. Registrazione e login
    credentials = {"email": "gessy@example.com", "password": "Verde&Rosa-2026"}
    assert client.post("/auth/register", json=credentials).status_code == 201
    token = client.post("/auth/login", json=credentials).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Onboarding
    assert client.get("/auth/me", headers=headers).json()["onboarding_completed"] is False
    done = client.patch("/auth/me", json={"onboarding_completed": True}, headers=headers)
    assert done.json()["onboarding_completed"] is True

    # 3. Primo progetto (questionario)
    project = client.post(
        "/projects",
        json={
            "name": "Balcone sud", "space_type": "balcony", "sunlight": "full_sun",
            "sun_period": "afternoon", "wind_exposure": "medium", "cover_type": "open",
            "climate_zone": "adriatic", "has_pets": False,
        },
        headers=headers,
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    # 4. Ricerca piante con compatibilità
    plant_id = make_plant(external_id=uuid.uuid4().hex[:8])
    found = client.get("/plants", params={"project_id": project_id}, headers=headers).json()
    assert found[0]["compatibility"]["level"] in ("high", "partial", "low")
    direct = client.get(f"/projects/{project_id}/compatibility/{plant_id}", headers=headers)
    assert direct.status_code == 200

    # 5. Aggiungo la pianta con un nome
    item = client.post(
        f"/projects/{project_id}/plants",
        json={"plant_id": plant_id, "nickname": "Pippo", "status": "owned"},
        headers=headers,
    ).json()
    pp = item["id"]

    # 6. Intervallo di irrigazione scelto dall'utente: nasce il promemoria
    client.patch(f"/projects/{project_id}/plants/{pp}", json={"watering_interval_days": 7}, headers=headers)
    assert len(pending(client, headers, pp)) == 1
    assert mood(client, headers)["mood"] == "happy"

    # 7. Passa il tempo: Florì avvisa
    set_due(pp, timedelta(hours=-1))
    thirsty = mood(client, headers)
    assert thirsty["mood"] == "thirsty"
    assert "Pippo" in thirsty["message"]

    # 8. «Annaffiata oggi»: diario, nuovo promemoria, Florì contenta
    result = water(client, headers, project_id, pp, note="Fatto stamattina")
    assert result.status_code == 201
    assert result.json()["next_reminder"] is not None
    assert len(client.get(events_url(project_id, pp), headers=headers).json()) == 1
    assert mood(client, headers)["mood"] == "happy"

    # 9. Elimino il progetto: sparisce tutto
    assert client.delete(f"/projects/{project_id}", headers=headers).status_code == 204
    assert client.get(f"/projects/{project_id}", headers=headers).status_code == 404
    assert client.get("/reminders", headers=headers).json() == []