import pytest

from app.core.password_policy import check_password, validate_password


@pytest.mark.parametrize(
    "password",
    ["Verde&Rosa-2026", "Tr3no#Blu_Luna", "mAnGo!Fresco88", "Vaso.Giallo.47x"],
)
def test_password_valide(password):
    assert check_password(password, "gessy@example.com") == []


@pytest.mark.parametrize(
    "password",
    [
        "1234567a",          # corta e senza maiuscola/simbolo
        "12345678a",
        "abcdefghij",        # niente maiuscola, numero, simbolo
        "Password123!",      # password comune
        "P@ssw0rd2026",      # leet su parola comune
        "Qwerty!2345x",      # tastiera
        "Aaaa1111!!bb",      # ripetizioni
        "Ciao2026!Ciao",     # parola comune con contorno
        "Greenplan#1",       # nome app
    ],
)
def test_password_deboli(password):
    assert check_password(password, "gessy@example.com") != []


def test_password_con_email():
    assert "email" in " ".join(check_password("Gessy!Verde#47x", "gessy@example.com"))


def test_password_troppo_lunga():
    assert check_password("Aa1!" + "xYz" * 50)  # > 128


def test_validate_alza_valueerror():
    with pytest.raises(ValueError):
        validate_password("12345678")
    assert validate_password("Verde&Rosa-2026") == "Verde&Rosa-2026"