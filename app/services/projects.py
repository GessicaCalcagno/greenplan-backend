import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import User

PROJECT_FIELDS = [
    "name", "description", "space_type", "area_m2", "orientation", "sunlight",
    "sun_period", "wind_exposure", "cover_type", "climate_zone", "has_pets",
]
OUTDOOR_ONLY_FIELDS = ["climate_zone", "wind_exposure", "cover_type", "sun_period"]


def validate_project_values(values: dict) -> None:
    """Coerenza luce / periodo di sole, solo per gli spazi esterni. Alza ValueError."""
    if values.get("space_type") == "indoor":
        return
    sunlight, period = values.get("sunlight"), values.get("sun_period")
    if sunlight is None or period is None:
        return
    if period == "none" and sunlight != "shade":
        raise ValueError("Se il sole non arriva mai, la luce deve essere 'shade'")
    if sunlight == "shade" and period not in ("none", "morning"):
        raise ValueError("Con luce 'shade' il periodo di sole può essere solo 'none' o 'morning'")
    if sunlight == "full_sun" and period not in ("all_day", "afternoon"):
        raise ValueError("Con luce 'full_sun' il periodo di sole può essere solo 'all_day' o 'afternoon'")


def normalize_project_values(values: dict) -> None:
    """Per gli interni i campi solo da esterno non si usano: si salva null."""
    if values.get("space_type") == "indoor":
        for field in OUTDOOR_ONLY_FIELDS:
            values[field] = None


def get_owned_project(db: Session, user: User, project_id: uuid.UUID) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id, Project.user_id == user.id))
    if project is None:
        raise HTTPException(status_code=404, detail="Progetto non trovato")
    return project