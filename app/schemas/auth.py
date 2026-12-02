import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.email_policy import normalize_email, validate_email_address
from app.core.password_policy import validate_password


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def email_normalizzata(cls, v):
        return normalize_email(v)

    @field_validator("email")
    @classmethod
    def email_valida(cls, v):
        return validate_email_address(str(v))

    @model_validator(mode="after")
    def password_sicura(self):
        validate_password(self.password, str(self.email))
        return self


class UserLogin(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email", mode="before")
    @classmethod
    def email_normalizzata(cls, v):
        return normalize_email(v)


class ForgotPassword(BaseModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def email_normalizzata(cls, v):
        return normalize_email(v)


class ResetPassword(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePassword(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class Message(BaseModel):
    message: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    onboarding_completed: bool


class UserUpdate(BaseModel):
    onboarding_completed: bool


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
