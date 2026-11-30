from sqlalchemy import func, select

from app.models.plant import Plant
from app.models.project_plant import ProjectPlant
from tests.conftest import TestingSession
from tests.test_auth import auth_headers


def make_plant(external_id="p1"):
    db = TestingSession()
    plant = Plant(
        provider="curated", external_id=external_id, common_name="Pianta di prova",
        archetype="aromatic", suitable_spaces=["outdoor"], light_needs=["full_sun"],
        wind_tolerance="high", min_temp_c=-5,
        toxicity={"pets": "toxic", "humans": "non_toxic", "source": "test"},
    )
    db.add(plant)
    db.commit()
    plant_id = str(plant.id)
    db.close()
    return plant_id


def make_project(client, headers, **extra):
    data = {
        "name": "Balcone", "space_type": "balcony", "sunlight": "full_sun",
        "sun_period": "afternoon", "wind_exposure": "low", "cover_type": "open",
        "climate_zone": "mediterranean",
    }
    data.update(extra)
    return client.post("/projects", json=data, headers=headers).json()["id"]


def count(model):
    db = TestingSession()
    total = db.scalar(select(func.count()).select_from(model))
    db.close()
    return total


def test_add_plant_with_nickname(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    res = client.post(
        f"/projects/{project_id}/plants",
        json={"plant_id": plant_id, "nickname": "  Pippo  "},
        headers=headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["nickname"] == "Pippo"
    assert body["status"] == "owned"
    assert body["photo_path"] is None
    assert body["plant"]["compatibility"]["level"] == "high"


def test_same_species_twice_is_two_specimens(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    for name in ("Pippo", "Pluto"):
        client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id, "nickname": name}, headers=headers)
    assert len(client.get(f"/projects/{project_id}/plants", headers=headers).json()) == 2


def test_unknown_plant_is_404(client):
    headers = auth_headers(client)
    project_id = make_project(client, headers)
    res = client.post(
        f"/projects/{project_id}/plants",
        json={"plant_id": "00000000-0000-0000-0000-000000000000"},
        headers=headers,
    )
    assert res.status_code == 404


def test_foreign_project_is_404(client):
    headers_a = auth_headers(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    project_id, plant_id = make_project(client, headers_a), make_plant()
    assert client.get(f"/projects/{project_id}/plants", headers=headers_b).status_code == 404
    res = client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id}, headers=headers_b)
    assert res.status_code == 404
    assert client.get(f"/projects/{project_id}/compatibility/{plant_id}", headers=headers_b).status_code == 404


def test_invalid_status_and_long_nickname(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    url = f"/projects/{project_id}/plants"
    assert client.post(url, json={"plant_id": plant_id, "status": "boh"}, headers=headers).status_code == 422
    assert client.post(url, json={"plant_id": plant_id, "nickname": "x" * 61}, headers=headers).status_code == 422


def test_list_filter_by_status(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    url = f"/projects/{project_id}/plants"
    client.post(url, json={"plant_id": plant_id, "status": "owned"}, headers=headers)
    client.post(url, json={"plant_id": plant_id, "status": "wishlist"}, headers=headers)
    wishlist = client.get(url, params={"plant_status": "wishlist"}, headers=headers).json()
    assert len(wishlist) == 1
    assert wishlist[0]["status"] == "wishlist"


def test_patch_nickname_and_interval(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    item = client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id}, headers=headers).json()
    res = client.patch(
        f"/projects/{project_id}/plants/{item['id']}",
        json={"nickname": "Gigi", "watering_interval_days": 7},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["nickname"] == "Gigi"
    assert res.json()["watering_interval_days"] == 7


def test_interval_out_of_range(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    item = client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id}, headers=headers).json()
    url = f"/projects/{project_id}/plants/{item['id']}"
    assert client.patch(url, json={"watering_interval_days": 0}, headers=headers).status_code == 422
    assert client.patch(url, json={"watering_interval_days": 91}, headers=headers).status_code == 422


def test_interval_not_allowed_on_wishlist(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    item = client.post(
        f"/projects/{project_id}/plants", json={"plant_id": plant_id, "status": "wishlist"}, headers=headers
    ).json()
    res = client.patch(
        f"/projects/{project_id}/plants/{item['id']}", json={"watering_interval_days": 7}, headers=headers
    )
    assert res.status_code == 422


def test_moving_to_wishlist_clears_interval(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    item = client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id}, headers=headers).json()
    url = f"/projects/{project_id}/plants/{item['id']}"
    client.patch(url, json={"watering_interval_days": 7}, headers=headers)
    res = client.patch(url, json={"status": "wishlist"}, headers=headers)
    assert res.json()["status"] == "wishlist"
    assert res.json()["watering_interval_days"] is None


def test_delete_keeps_catalog_plant(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    item = client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id}, headers=headers).json()
    res = client.delete(f"/projects/{project_id}/plants/{item['id']}", headers=headers)
    assert res.status_code == 204
    assert count(ProjectPlant) == 0
    assert count(Plant) == 1


def test_deleting_project_cascades(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    client.post(f"/projects/{project_id}/plants", json={"plant_id": plant_id}, headers=headers)
    assert count(ProjectPlant) == 1
    client.delete(f"/projects/{project_id}", headers=headers)
    assert count(ProjectPlant) == 0
    assert count(Plant) == 1


def test_compatibility_endpoint(client):
    headers = auth_headers(client)
    project_id, plant_id = make_project(client, headers), make_plant()
    res = client.get(f"/projects/{project_id}/compatibility/{plant_id}", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["level"] == "high"
    assert body["disclaimer"]
    assert {r["rule"] for r in body["reasons"]} >= {"space", "light", "frost"}


def test_compatibility_unknown_plant_is_404(client):
    headers = auth_headers(client)
    project_id = make_project(client, headers)
    res = client.get(
        f"/projects/{project_id}/compatibility/00000000-0000-0000-0000-000000000000", headers=headers
    )
    assert res.status_code == 404


def test_pet_toxicity_in_project_plants_follows_has_pets(client):
    headers = auth_headers(client)
    plant_id = make_plant()
    no_pets = make_project(client, headers, has_pets=False)
    pets = make_project(client, headers, has_pets=True)
    a = client.post(f"/projects/{no_pets}/plants", json={"plant_id": plant_id}, headers=headers).json()
    b = client.post(f"/projects/{pets}/plants", json={"plant_id": plant_id}, headers=headers).json()
    assert "pets" not in a["plant"]["toxicity"]
    assert b["plant"]["toxicity"]["pets"] == "toxic"
    assert [w["rule"] for w in b["plant"]["compatibility"]["warnings"]] == ["pets"]
    assert a["plant"]["compatibility"]["warnings"] == []


def test_plants_list_with_project_adds_compatibility(client):
    headers = auth_headers(client)
    plant_id = make_plant()
    project_id = make_project(client, headers)
    with_project = client.get("/plants", params={"project_id": project_id}, headers=headers).json()
    without = client.get("/plants", headers=headers).json()
    assert with_project[0]["compatibility"]["level"] == "high"
    assert without[0]["compatibility"] is None
    assert with_project[0]["id"] == plant_id