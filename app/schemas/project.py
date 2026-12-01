import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SpaceType = Literal["balcony", "terrace", "garden", "indoor"]
Orientation = Literal["north", "east", "south", "west"]
Sunlight = Literal["full_sun", "partial_shade", "shade"]
SunPeriod = Literal["morning", "afternoon", "all_day", "none"]
Level = Literal["low", "medium", "high"]
CoverType = Literal["covered", "partial", "open"]
ClimateZone = Literal["alpine", "po_valley", "apennine", "adriatic", "ligurian_tyrrhenian", "mediterranean"]

ProjectName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ProjectCreate(BaseModel):
    name: ProjectName
    description: str | None = None
    space_type: SpaceType
    area_m2: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=2)
    orientation: Orientation | None = None
    sunlight: Sunlight | None = None
    sun_period: SunPeriod | None = None
    wind_exposure: Level | None = None
    cover_type: CoverType | None = None
    climate_zone: ClimateZone | None = None
    has_pets: bool = False


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ProjectName | None = None
    description: str | None = None
    space_type: SpaceType | None = None
    area_m2: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=2)
    orientation: Orientation | None = None
    sunlight: Sunlight | None = None
    sun_period: SunPeriod | None = None
    wind_exposure: Level | None = None
    cover_type: CoverType | None = None
    climate_zone: ClimateZone | None = None
    has_pets: bool | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    space_type: SpaceType
    area_m2: Decimal | None
    orientation: Orientation | None
    sunlight: Sunlight | None
    sun_period: SunPeriod | None
    wind_exposure: Level | None
    cover_type: CoverType | None
    climate_zone: ClimateZone | None
    has_pets: bool
    created_at: datetime
    updated_at: datetime