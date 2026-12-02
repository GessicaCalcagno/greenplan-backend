from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.password_policy import check_password
from app.core.security import DUMMY_HASH, create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.schemas.auth import (
    ChangePassword,
    ForgotPassword,
    Message,
    ResetPassword,
    Token,
    UserCreate,
    UserLogin,
    UserOut,
    UserUpdate,
)
from app.services.password_reset import create_reset_token, find_valid_token, send_reset_email

router = APIRouter(prefix="/auth", tags=["auth"])


def _password_non_sicura(password: str, email: str) -> None:
    problems = check_password(password, email)
    if problems:
        raise HTTPException(
            status_code=422,
            detail="Password non sicura: " + "; ".join(problems),
        )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email già registrata")
    user = User(email=email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email già registrata")
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(data: UserLogin, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    password_hash = user.password_hash if user else DUMMY_HASH
    password_ok = verify_password(data.password, password_hash)
    if user is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o password non corretti",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserOut)
def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.onboarding_completed = data.onboarding_completed
    db.commit()
    db.refresh(current_user)
    return current_user


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Elimina l'account e, a cascata, progetti, piante, diario e promemoria.

    Non chiede la password: chi ha una sessione aperta può eliminare l'account
    (così non serve ricordarla). Il frontend chiede comunque una conferma.
    """
    db.delete(current_user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: ChangePassword,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="La password attuale non è corretta"
        )
    if data.new_password == data.current_password:
        raise HTTPException(
            status_code=422,
            detail="La nuova password deve essere diversa da quella attuale",
        )
    _password_non_sicura(data.new_password, current_user.email)
    current_user.password_hash = hash_password(data.new_password)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/forgot-password", response_model=Message)
def forgot_password(data: ForgotPassword, db: Session = Depends(get_db)):
    """Risponde sempre allo stesso modo, così non si scopre quali email sono registrate."""
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is not None:
        token = create_reset_token(db, user)
        send_reset_email(user.email, token)
    return Message(message="Se l'email è registrata, ti abbiamo mandato un link per cambiare la password")


@router.post("/reset-password", response_model=Message)
def reset_password(data: ResetPassword, db: Session = Depends(get_db)):
    row = find_valid_token(db, data.token)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Il link non è valido o è scaduto"
        )
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Il link non è valido o è scaduto"
        )
    _password_non_sicura(data.new_password, user.email)
    user.password_hash = hash_password(data.new_password)
    row.used_at = datetime.now(timezone.utc)
    db.execute(
        delete(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id, PasswordResetToken.id != row.id
        )
    )
    db.commit()
    return Message(message="Password cambiata. Ora puoi accedere")
