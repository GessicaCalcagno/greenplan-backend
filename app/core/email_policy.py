"""Controlli sull'indirizzo email. Gli stessi sono nel frontend (src/lib/email.js)."""

MAX_EMAIL_LENGTH = 254

# Servizi di email usa e getta più diffusi.
DISPOSABLE_DOMAINS = frozenset(
    {
        "mailinator.com", "guerrillamail.com", "guerrillamail.net", "guerrillamail.org",
        "10minutemail.com", "10minutemail.net", "tempmail.com", "temp-mail.org",
        "temp-mail.io", "tempmail.net", "throwawaymail.com", "yopmail.com",
        "yopmail.fr", "trashmail.com", "trashmail.net", "getnada.com",
        "nada.email", "maildrop.cc", "dispostable.com", "sharklasers.com",
        "grr.la", "fakeinbox.com", "mailnesia.com", "mintemail.com",
        "mytemp.email", "emailondeck.com", "spambox.us", "mohmal.com",
        "burnermail.io", "discard.email", "tempail.com", "moakt.com",
    }
)


def normalize_email(value):
    """Toglie gli spazi e mette tutto in minuscolo."""
    return value.strip().lower() if isinstance(value, str) else value


def validate_email_address(email: str) -> str:
    if len(email) > MAX_EMAIL_LENGTH:
        raise ValueError("L'email è troppo lunga")
    domain = email.rsplit("@", 1)[-1]
    if any(domain == d or domain.endswith("." + d) for d in DISPOSABLE_DOMAINS):
        raise ValueError("Usa un indirizzo email vero: quelli usa e getta non sono accettati")
    return email
