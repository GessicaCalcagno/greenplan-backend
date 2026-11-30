import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.plant import Plant
from app.models.user import User
from app.schemas.plant import Archetype, PlantOut
from app.services.plants import to_plant_out
from app.services.projects import get_owned_project

router = APIRouter(prefix="/plants", tags=["plants"])


@router.get("", response_model=list[PlantOut])
def list_plants(
    query: str | None = None,
    archetype: Archetype | None = None,
    limit: int = Query(50, ge=1, le=100),
    project_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id) if project_id else None
    stmt = select(Plant)
    if query:
        stmt = stmt.where(
            or_(
                Plant.common_name.icontains(query, autoescape=True),
                Plant.scientific_name.icontains(query, autoescape=True),
            )
        )
    if archetype:
        stmt = stmt.where(Plant.archetype == archetype)
    plants = db.scalars(stmt.order_by(Plant.common_name).limit(limit)).all()
    return [to_plant_out(p, project) for p in plants]


@router.get("/{plant_id}", response_model=PlantOut)
def get_plant(
    plant_id: uuid.UUID,
    project_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id) if project_id else None
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(status_code=404, detail="Pianta non trovata")
    return to_plant_out(plant, project)