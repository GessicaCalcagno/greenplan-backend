import uuid
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.compatibility import CompatibilityOut

Archetype = Literal[
    "aromatic", "succulent", "flower", "shrub", "climber", "tree", "foliage", "grass", "edible"
]


class PlantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    external_id: str
    scientific_name: str | None
    common_name: str
    archetype: str | None
    suitable_spaces: list | None
    light_needs: list | None
    water_need: str | None
    min_temp_c: Decimal | None
    wind_tolerance: str | None
    toxicity: dict | None
    care_data: dict | None
    image_url: str | None
    verified: bool
    compatibility: CompatibilityOut | None = None