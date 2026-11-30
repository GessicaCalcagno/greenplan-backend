import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.plant import Plant
from app.models.project import Project
from app.models.project_plant import ProjectPlant
from app.models.user import User
from app.schemas.compatibility import CompatibilityOut
from app.schemas.project_plant import (
    PlantStatus,
    ProjectPlantCreate,
    ProjectPlantOut,
    ProjectPlantUpdate,
)
from app.services.compatibility import evaluate
from app.services.plants import to_plant_out
from app.services.projects import get_owned_project
from app.services.care import sync_watering_reminder

router = APIRouter(prefix="/projects/{project_id}", tags=["project-plants"])


def _get_project_plant(db: Session, project: Project, project_plant_id: uuid.UUID) -> ProjectPlant:
    item = db.scalar(
        select(ProjectPlant).where(
            ProjectPlant.id == project_plant_id, ProjectPlant.project_id == project.id
        )
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Pianta del progetto non trovata")
    return item


def _to_out(item: ProjectPlant, project: Project) -> ProjectPlantOut:
    out = ProjectPlantOut.model_validate(item)
    out.plant = to_plant_out(item.plant, project)
    return out


@router.get("/plants", response_model=list[ProjectPlantOut])
def list_project_plants(
    project_id: uuid.UUID,
    plant_status: PlantStatus | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id)
    stmt = (
        select(ProjectPlant)
        .where(ProjectPlant.project_id == project.id)
        .options(selectinload(ProjectPlant.plant))
        .order_by(ProjectPlant.added_at)
    )
    if plant_status:
        stmt = stmt.where(ProjectPlant.status == plant_status)
    return [_to_out(item, project) for item in db.scalars(stmt).all()]


@router.post("/plants", response_model=ProjectPlantOut, status_code=status.HTTP_201_CREATED)
def add_project_plant(
    project_id: uuid.UUID,
    data: ProjectPlantCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id)
    if db.get(Plant, data.plant_id) is None:
        raise HTTPException(status_code=404, detail="Pianta non trovata")
    item = ProjectPlant(
        project_id=project.id,
        plant_id=data.plant_id,
        status=data.status,
        nickname=data.nickname,
        notes=data.notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_out(item, project)


@router.patch("/plants/{project_plant_id}", response_model=ProjectPlantOut)
def update_project_plant(
    project_id: uuid.UUID,
    project_plant_id: uuid.UUID,
    data: ProjectPlantUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id)
    item = _get_project_plant(db, project, project_plant_id)
    changes = data.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] is None:
        raise HTTPException(status_code=422, detail="'status' non può essere vuoto")
    new_status = changes.get("status", item.status)
    if new_status == "wishlist":
        if changes.get("watering_interval_days") is not None:
            raise HTTPException(
                status_code=422,
                detail="L'intervallo di irrigazione si imposta solo per le piante che possiedi",
            )
        changes["watering_interval_days"] = None
    for field, value in changes.items():
        setattr(item, field, value)
    if "watering_interval_days" in changes or "status" in changes:
        db.flush()
        sync_watering_reminder(db, item)
    db.commit()
    db.refresh(item)
    return _to_out(item, project)


@router.delete("/plants/{project_plant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_plant(
    project_id: uuid.UUID,
    project_plant_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id)
    db.delete(_get_project_plant(db, project, project_plant_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/compatibility/{plant_id}", response_model=CompatibilityOut)
def get_compatibility(
    project_id: uuid.UUID,
    plant_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id)
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(status_code=404, detail="Pianta non trovata")
    return evaluate(project, plant)