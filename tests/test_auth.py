def register(client, email="gessy@example.com", password="Verde&Rosa-2026"):
    return client.post("/auth/register", json={"email": email, "password": password})


def auth_headers(client, email="gessy@example.com", password="Verde&Rosa-2026"):
    register(client, email, password)
    res = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_register_ok(client):
    res = register(client)
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "gessy@example.com"
    assert body["onboarding_completed"] is False
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_email(client):
    register(client)
    assert register(client).status_code == 409


def test_register_short_password(client):
    assert register(client, password="corta").status_code == 422


def test_register_invalid_email(client):
    assert register(client, email="non-una-email").status_code == 422


def test_login_ok(client):
    register(client)
    res = client.post("/auth/login", json={"email": "gessy@example.com", "password": "Verde&Rosa-2026"})
    assert res.status_code == 200
    assert res.json()["token_type"] == "bearer"


def test_login_wrong_password(client):
    register(client)
    res = client.post("/auth/login", json={"email": "gessy@example.com", "password": "sbagliata1"})
    assert res.status_code == 401


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_invalid_token(client):
    res = client.get("/auth/me", headers={"Authorization": "Bearer finto"})
    assert res.status_code == 401


def test_me_ok(client):
    res = client.get("/auth/me", headers=auth_headers(client))
    assert res.status_code == 200
    assert res.json()["email"] == "gessy@example.com"


def test_patch_onboarding(client):
    headers = auth_headers(client)
    res = client.patch("/auth/me", json={"onboarding_completed": True}, headers=headers)
    assert res.status_code == 200
    assert res.json()["onboarding_completed"] is True
    assert client.get("/auth/me", headers=headers).json()["onboarding_completed"] is True

import pytest


@pytest.mark.parametrize(
    "password",
    ["password123", "12345678aA!", "Password123!", "gessy!Verde#47x", "senzamaiuscole1!"],
)
def test_register_password_debole(client, password):
    assert register(client, password=password).status_code == 422
