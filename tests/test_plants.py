from app.models.plant import Plant
from tests.conftest import TestingSession
from tests.test_auth import auth_headers


def seed_test_plants():
    db = TestingSession()
    db.add_all(
        [
            Plant(
                provider="curated", external_id="pianta-esterno", common_name="Pianta Esterno",
                archetype="aromatic", suitable_spaces=["outdoor"],
                toxicity={"pets": "toxic", "humans": "non_toxic", "source": "test"},
            ),
            Plant(
                provider="curated", external_id="pianta-interno", common_name="Pianta Interno",
                archetype="foliage", suitable_spaces=["indoor"],
                toxicity={"pets": "non_toxic", "humans": "toxic", "source": "test"},
            ),
        ]
    )
    db.commit()
    db.close()


def test_plants_require_auth(client):
    assert client.get("/plants").status_code == 401


def test_list_search_and_filter(client):
    seed_test_plants()
    headers = auth_headers(client)
    assert len(client.get("/plants", headers=headers).json()) == 2
    found = client.get("/plants", params={"query": "esterno"}, headers=headers).json()
    assert [p["external_id"] for p in found] == ["pianta-esterno"]
    by_type = client.get("/plants", params={"archetype": "foliage"}, headers=headers).json()
    assert [p["external_id"] for p in by_type] == ["pianta-interno"]


def test_get_plant_404(client):
    headers = auth_headers(client)
    res = client.get("/plants/00000000-0000-0000-0000-000000000000", headers=headers)
    assert res.status_code == 404


def test_pet_toxicity_hidden_without_project(client):
    seed_test_plants()
    plants = client.get("/plants", headers=auth_headers(client)).json()
    for plant in plants:
        assert "pets" not in plant["toxicity"]
        assert "humans" in plant["toxicity"]


def test_pet_toxicity_follows_has_pets(client):
    seed_test_plants()
    headers = auth_headers(client)
    no_pets = client.post("/projects", json={"name": "A", "space_type": "indoor"}, headers=headers).json()
    pets = client.post(
        "/projects", json={"name": "B", "space_type": "indoor", "has_pets": True}, headers=headers
    ).json()
    without = client.get("/plants", params={"project_id": no_pets["id"]}, headers=headers).json()
    with_pets = client.get("/plants", params={"project_id": pets["id"]}, headers=headers).json()
    assert all("pets" not in p["toxicity"] for p in without)
    assert all("pets" in p["toxicity"] for p in with_pets)


def test_plants_with_foreign_project_is_404(client):
    headers_a = auth_headers(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    project = client.post("/projects", json={"name": "A", "space_type": "indoor"}, headers=headers_a).json()
    res = client.get("/plants", params={"project_id": project["id"]}, headers=headers_b)
    assert res.status_code == 404