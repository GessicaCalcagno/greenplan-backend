import uuid
from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.reminder import ActivityType, ReminderOut


class CareEventCreate(BaseModel):
    activity_type: ActivityType
    done_at: AwareDatetime | None = None
    note: str | None = Field(default=None, max_length=1000)


class CareEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_plant_id: uuid.UUID
    activity_type: str
    done_at: datetime
    note: str | None
    created_at: datetime


class CareEventCreated(CareEventOut):
    suggest_reminder: bool = False
    next_reminder: ReminderOut | None = None