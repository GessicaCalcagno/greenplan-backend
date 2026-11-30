import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.plant import PlantOut

PlantStatus = Literal["owned", "wishlist"]


def _clean_nickname(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class ProjectPlantCreate(BaseModel):
    plant_id: uuid.UUID
    status: PlantStatus = "owned"
    nickname: str | None = Field(default=None, max_length=60)
    notes: str | None = None

    _clean = field_validator("nickname")(_clean_nickname)


class ProjectPlantUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nickname: str | None = Field(default=None, max_length=60)
    status: PlantStatus | None = None
    notes: str | None = None
    watering_interval_days: int | None = Field(default=None, ge=1, le=90)

    _clean = field_validator("nickname")(_clean_nickname)


class ProjectPlantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    plant_id: uuid.UUID
    nickname: str | None
    photo_path: str | None
    status: PlantStatus
    watering_interval_days: int | None
    notes: str | None
    added_at: datetime
    updated_at: datetime
    plant: PlantOut