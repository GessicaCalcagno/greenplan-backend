import uuid
from typing import Literal

from pydantic import BaseModel


class BuddyMessage(BaseModel):
    mood: Literal["happy", "thirsty", "ignored"]
    message: str
    project_plant_id: uuid.UUID | None = None