import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.core.password_policy import validate_password


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def password_sicura(self):
        validate_password(self.password, str(self.email))
        return self


class UserLogin(BaseModel):
    email: EmailStr
    password: str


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