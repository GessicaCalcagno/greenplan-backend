"""Regole di sicurezza per le password di GreenPlan.

Le stesse regole sono replicate nel frontend (src/lib/password.js):
se ne cambi una, cambiala in entrambi i posti.
"""

import re

MIN_LENGTH = 10
MAX_LENGTH = 128

# Password e parole molto comuni (inglese + italiano + legate all'app).
COMMON_WORDS = frozenset(
    {
        "password", "passw0rd", "passwd", "qwerty", "qwertyuiop", "azerty",
        "admin", "administrator", "root", "login", "welcome", "letmein",
        "iloveyou", "monkey", "dragon", "master", "sunshine", "princess",
        "football", "baseball", "superman", "batman", "trustno", "shadow",
        "ciao", "ciaociao", "ciaobello", "ciaocomestai", "amore", "tiamo",
        "tvb", "password", "parola", "parolachiave", "segreto", "segreta",
        "juventus", "milan", "inter", "napoli", "roma", "lazio", "fiorentina",
        "italia", "perugia", "ancona", "umbria", "marche",
        "greenplan", "florì", "flori", "piante", "pianta", "fiori", "fiore",
        "giardino", "balcone", "terrazzo", "arkemis",
        "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre",
        "estate", "inverno", "primavera", "autunno",
    }
)

_LEET = str.maketrans({"@": "a", "4": "a", "0": "o", "1": "i", "!": "i",
                       "3": "e", "$": "s", "5": "s", "7": "t"})

_KEYBOARD_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm", "1234567890")
_ALPHABET = "abcdefghijklmnopqrstuvwxyz"


def _has_sequence(text: str, run: int = 4) -> bool:
    """True se contiene `run` caratteri consecutivi in sequenza (1234, abcd,
    4321, dcba) oppure tasti vicini sulla tastiera (qwer, asdf)."""
    t = text.lower()
    for source in (*_KEYBOARD_ROWS, _ALPHABET):
        for forward in (source, source[::-1]):
            for i in range(len(forward) - run + 1):
                if forward[i : i + run] in t:
                    return True
    return False


def _has_repetition(text: str, run: int = 4) -> bool:
    return re.search(r"(.)\1{%d,}" % (run - 1), text) is not None


def _is_common(password: str) -> bool:
    lowered = password.lower()
    # due letture: senza trucchi (Ciao2026!) e con le sostituzioni (P@ssw0rd)
    for text in (lowered, lowered.translate(_LEET)):
        base = re.sub(r"[^a-zàèéìòù]", "", text)
        if len(base) < 4:
            continue
        if base in COMMON_WORDS:
            return True
        # parola comune con poco "contorno" (es. Password2026!, ciao1234)
        if any(w in base and len(base) - len(w) <= 4 for w in COMMON_WORDS if len(w) >= 4):
            return True
    return False


def check_password(password: str, email: str | None = None) -> list[str]:
    """Ritorna la lista dei problemi (vuota = password accettabile)."""
    problems: list[str] = []
    if len(password) < MIN_LENGTH:
        problems.append(f"almeno {MIN_LENGTH} caratteri")
    if len(password) > MAX_LENGTH:
        problems.append(f"al massimo {MAX_LENGTH} caratteri")
    if not any(c.islower() for c in password):
        problems.append("almeno una lettera minuscola")
    if not any(c.isupper() for c in password):
        problems.append("almeno una lettera maiuscola")
    if not any(c.isdigit() for c in password):
        problems.append("almeno un numero")
    if not any(not c.isalnum() and not c.isspace() for c in password):
        problems.append("almeno un simbolo (per esempio ! ? % & *)")
    if _has_sequence(password):
        problems.append("niente sequenze come 1234, abcd o qwerty")
    if _has_repetition(password):
        problems.append("niente caratteri ripetuti (aaaa, 1111)")
    if _is_common(password):
        problems.append("non può essere una password comune")
    if email:
        local = email.split("@")[0].lower()
        if len(local) >= 3 and local in password.lower():
            problems.append("non deve contenere la tua email")
    return problems


def validate_password(password: str, email: str | None = None) -> str:
    """Per i validator Pydantic: alza ValueError se la password non va bene."""
    problems = check_password(password, email)
    if problems:
        raise ValueError("Password non sicura: " + "; ".join(problems))
    return password