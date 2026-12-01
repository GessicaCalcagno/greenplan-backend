import uuid
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

ActivityType = Literal["watering", "fertilizing", "pruning", "repotting", "pest_check", "maintenance"]
ReminderStatus = Literal["pending", "completed", "skipped"]


class ReminderCreate(BaseModel):
    project_plant_id: uuid.UUID
    title: str = Field(min_length=1, max_length=150)
    activity_type: ActivityType
    due_date: AwareDatetime
    message: str | None = Field(default=None, max_length=500)


class ReminderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["completed", "skipped"] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=150)
    due_date: AwareDatetime | None = None
    message: str | None = Field(default=None, max_length=500)


class ReminderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_plant_id: uuid.UUID
    title: str
    activity_type: str
    due_date: datetime
    status: str
    message: str | None
    created_at: datetime
    completed_at: datetime | None