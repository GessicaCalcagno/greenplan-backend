import pytest

from tests.test_auth import auth_headers


def payload(**extra):
    data = {"name": "Balcone", "space_type": "balcony"}
    data.update(extra)
    return data


def test_requires_auth(client):
    assert client.get("/projects").status_code == 401


def test_create_minimal(client):
    res = client.post("/projects", json=payload(), headers=auth_headers(client))
    assert res.status_code == 201
    assert res.json()["has_pets"] is False


def test_create_full_outdoor(client):
    res = client.post(
        "/projects",
        json=payload(
            area_m2="6.5", orientation="south", sunlight="full_sun", sun_period="all_day",
            wind_exposure="high", cover_type="open", climate_zone="adriatic", has_pets=True,
        ),
        headers=auth_headers(client),
    )
    assert res.status_code == 201
    body = res.json()
    assert body["climate_zone"] == "adriatic"
    assert body["has_pets"] is True


def test_indoor_ignores_outdoor_fields(client):
    res = client.post(
        "/projects",
        json=payload(
            space_type="indoor", orientation="south", sunlight="partial_shade",
            climate_zone="adriatic", wind_exposure="high", cover_type="open", sun_period="all_day",
        ),
        headers=auth_headers(client),
    )
    assert res.status_code == 201
    body = res.json()
    assert body["sunlight"] == "partial_shade"
    assert body["orientation"] == "south"
    assert body["climate_zone"] is None
    assert body["wind_exposure"] is None
    assert body["cover_type"] is None
    assert body["sun_period"] is None


@pytest.mark.parametrize(
    "sunlight,period",
    [("full_sun", "none"), ("full_sun", "morning"), ("shade", "afternoon"),
     ("shade", "all_day"), ("partial_shade", "none")],
)
def test_invalid_sun_combination(client, sunlight, period):
    res = client.post(
        "/projects", json=payload(sunlight=sunlight, sun_period=period), headers=auth_headers(client)
    )
    assert res.status_code == 422


@pytest.mark.parametrize(
    "bad",
    [{"name": ""}, {"area_m2": 0}, {"area_m2": -3}, {"space_type": "cantina"}, {"climate_zone": "marte"}],
)
def test_invalid_fields(client, bad):
    res = client.post("/projects", json=payload(**bad), headers=auth_headers(client))
    assert res.status_code == 422


def test_missing_space_type(client):
    res = client.post("/projects", json={"name": "Senza tipo"}, headers=auth_headers(client))
    assert res.status_code == 422


def test_user_sees_only_own_projects(client):
    headers_a = auth_headers(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    project = client.post("/projects", json=payload(), headers=headers_a).json()
    assert len(client.get("/projects", headers=headers_a).json()) == 1
    assert client.get("/projects", headers=headers_b).json() == []
    assert client.get(f"/projects/{project['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/projects/{project['id']}", headers=headers_b).status_code == 404


def test_patch_validates_merged_values(client):
    headers = auth_headers(client)
    project = client.post(
        "/projects", json=payload(sunlight="full_sun", sun_period="all_day"), headers=headers
    ).json()
    bad = client.patch(f"/projects/{project['id']}", json={"sun_period": "none"}, headers=headers)
    assert bad.status_code == 422
    ok = client.patch(f"/projects/{project['id']}", json={"name": "Terrazzo"}, headers=headers)
    assert ok.status_code == 200
    assert ok.json()["name"] == "Terrazzo"


def test_patch_to_indoor_clears_outdoor_fields(client):
    headers = auth_headers(client)
    project = client.post(
        "/projects", json=payload(climate_zone="adriatic", wind_exposure="high"), headers=headers
    ).json()
    res = client.patch(f"/projects/{project['id']}", json={"space_type": "indoor"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["climate_zone"] is None


def test_patch_null_name_rejected(client):
    headers = auth_headers(client)
    project = client.post("/projects", json=payload(), headers=headers).json()
    res = client.patch(f"/projects/{project['id']}", json={"name": None}, headers=headers)
    assert res.status_code == 422


def test_delete_project(client):
    headers = auth_headers(client)
    project = client.post("/projects", json=payload(), headers=headers).json()
    assert client.delete(f"/projects/{project['id']}", headers=headers).status_code == 204
    assert client.get(f"/projects/{project['id']}", headers=headers).status_code == 404