import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_reset_token(db: Session, user: User) -> str:
    """Crea un nuovo token e cancella quelli vecchi dello stesso utente."""
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES),
        )
    )
    db.commit()
    return token


def find_valid_token(db: Session, token: str) -> PasswordResetToken | None:
    row = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token))
    )
    if row is None or row.used_at is not None:
        return None
    expires_at = row.expires_at
    if expires_at.tzinfo is None:  # alcuni database restituiscono date senza fuso
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        return None
    return row


def send_reset_email(email: str, token: str) -> None:
    """MODALITÀ DEMO: invece di mandare una email, stampa il link nel terminale del backend.

    Per l'invio vero basta sostituire il corpo di questa funzione (SMTP, Resend, ...).
    """
    link = f"{settings.FRONTEND_URL}/reimposta-password?token={token}"
    print("\n" + "=" * 60, flush=True)
    print(f"[GreenPlan] Recupero password per {email}", flush=True)
    print(f"Link (valido {settings.RESET_TOKEN_EXPIRE_MINUTES} minuti):", flush=True)
    print(link, flush=True)
    print("=" * 60 + "\n", flush=True)
