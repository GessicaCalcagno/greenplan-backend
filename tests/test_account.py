from app.core.config import settings

PASSWORD = "Verde&Rosa-2026"
NUOVA = "Girasole#Blu19"
EMAIL = "gessy@example.com"


def register(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client, password=PASSWORD, email=EMAIL):
    return client.post("/auth/login", json={"email": email, "password": password})


def headers(client):
    register(client)
    return {"Authorization": f"Bearer {login(client).json()['access_token']}"}


def catch_tokens(monkeypatch):
    tokens = []
    monkeypatch.setattr("app.routers.auth.send_reset_email", lambda email, token: tokens.append(token))
    return tokens


# ---------- email ----------
def test_email_normalizzata(client):
    res = register(client, email="  Gessy@Example.COM ")
    assert res.status_code == 201
    assert res.json()["email"] == EMAIL
    assert login(client, email="GESSY@example.com").status_code == 200


def test_email_usa_e_getta_rifiutata(client):
    assert register(client, email="pippo@mailinator.com").status_code == 422
    assert register(client, email="pippo@sub.yopmail.com").status_code == 422


def test_email_troppo_lunga(client):
    assert register(client, email="a" * 250 + "@example.com").status_code == 422


# ---------- recupero password ----------
def test_forgot_password_stessa_risposta(client, monkeypatch):
    tokens = catch_tokens(monkeypatch)
    register(client)
    esiste = client.post("/auth/forgot-password", json={"email": EMAIL})
    non_esiste = client.post("/auth/forgot-password", json={"email": "nessuno@example.com"})
    assert esiste.status_code == non_esiste.status_code == 200
    assert esiste.json() == non_esiste.json()
    assert len(tokens) == 1


def test_reset_password_flusso_completo(client, monkeypatch):
    tokens = catch_tokens(monkeypatch)
    register(client)
    client.post("/auth/forgot-password", json={"email": EMAIL})
    res = client.post("/auth/reset-password", json={"token": tokens[0], "new_password": NUOVA})
    assert res.status_code == 200
    assert login(client, NUOVA).status_code == 200
    assert login(client, PASSWORD).status_code == 401


def test_reset_token_monouso(client, monkeypatch):
    tokens = catch_tokens(monkeypatch)
    register(client)
    client.post("/auth/forgot-password", json={"email": EMAIL})
    assert client.post("/auth/reset-password", json={"token": tokens[0], "new_password": NUOVA}).status_code == 200
    again = client.post("/auth/reset-password", json={"token": tokens[0], "new_password": "Altra#Pass-77x"})
    assert again.status_code == 400


def test_reset_token_sbagliato(client):
    res = client.post("/auth/reset-password", json={"token": "x" * 40, "new_password": NUOVA})
    assert res.status_code == 400


def test_reset_token_scaduto(client, monkeypatch):
    tokens = catch_tokens(monkeypatch)
    monkeypatch.setattr(settings, "RESET_TOKEN_EXPIRE_MINUTES", -1)
    register(client)
    client.post("/auth/forgot-password", json={"email": EMAIL})
    res = client.post("/auth/reset-password", json={"token": tokens[0], "new_password": NUOVA})
    assert res.status_code == 400


def test_reset_password_debole(client, monkeypatch):
    tokens = catch_tokens(monkeypatch)
    register(client)
    client.post("/auth/forgot-password", json={"email": EMAIL})
    for debole in ["password123", "gessy!Verde#47x", "SenzaNumeri!!ab"]:
        res = client.post("/auth/reset-password", json={"token": tokens[0], "new_password": debole})
        assert res.status_code == 422
    # il token non è stato consumato dai tentativi falliti
    assert client.post("/auth/reset-password", json={"token": tokens[0], "new_password": NUOVA}).status_code == 200


def test_nuovo_forgot_annulla_il_vecchio_link(client, monkeypatch):
    tokens = catch_tokens(monkeypatch)
    register(client)
    client.post("/auth/forgot-password", json={"email": EMAIL})
    client.post("/auth/forgot-password", json={"email": EMAIL})
    assert client.post("/auth/reset-password", json={"token": tokens[0], "new_password": NUOVA}).status_code == 400
    assert client.post("/auth/reset-password", json={"token": tokens[1], "new_password": NUOVA}).status_code == 200


# ---------- cambio password ----------
def test_change_password_ok(client):
    h = headers(client)
    res = client.post(
        "/auth/change-password", json={"current_password": PASSWORD, "new_password": NUOVA}, headers=h
    )
    assert res.status_code == 204
    assert login(client, NUOVA).status_code == 200
    assert login(client, PASSWORD).status_code == 401


def test_change_password_attuale_sbagliata_non_e_401(client):
    h = headers(client)
    res = client.post(
        "/auth/change-password", json={"current_password": "Sbagliata#12x", "new_password": NUOVA}, headers=h
    )
    assert res.status_code == 400  # 401 farebbe uscire l'utente dal frontend


def test_change_password_debole_o_uguale(client):
    h = headers(client)
    deboli = ["password123", PASSWORD]
    for nuova in deboli:
        res = client.post(
            "/auth/change-password", json={"current_password": PASSWORD, "new_password": nuova}, headers=h
        )
        assert res.status_code == 422


def test_change_password_serve_il_login(client):
    res = client.post("/auth/change-password", json={"current_password": PASSWORD, "new_password": NUOVA})
    assert res.status_code in (401, 403)


# ---------- eliminazione account ----------
def test_delete_account_ok(client):
    h = headers(client)
    res = client.delete("/auth/me", headers=h)
    assert res.status_code == 204
    assert login(client).status_code == 401
    assert client.get("/auth/me", headers=h).status_code == 401
    # la stessa email si può registrare di nuovo
    assert register(client).status_code == 201


def test_delete_account_serve_il_login(client):
    register(client)
    assert client.delete("/auth/me").status_code in (401, 403)
    assert login(client).status_code == 200  # l'account è ancora lì
