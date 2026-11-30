import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.care_event import CareEvent
from app.models.project import Project
from app.models.project_plant import ProjectPlant
from app.models.user import User
from app.schemas.care_event import CareEventCreate, CareEventCreated, CareEventOut
from app.schemas.reminder import ReminderOut
from app.services.care import as_utc, register_care_event, sync_watering_reminder
from app.services.ownership import get_user_project_plant

router = APIRouter(tags=["care-events"])


def _plant_in_project(db: Session, user: User, project_id: uuid.UUID, project_plant_id: uuid.UUID):
    item = get_user_project_plant(db, user, project_plant_id)
    if item.project_id != project_id:
        raise HTTPException(status_code=404, detail="Pianta del progetto non trovata")
    return item


def _validated_done_at(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    value = as_utc(value)
    if value > datetime.now(timezone.utc) + timedelta(minutes=1):
        raise HTTPException(status_code=422, detail="La data non può essere nel futuro")
    return value


@router.get("/projects/{project_id}/plants/{project_plant_id}/care-events", response_model=list[CareEventOut])
def list_care_events(
    project_id: uuid.UUID,
    project_plant_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = _plant_in_project(db, user, project_id, project_plant_id)
    return db.scalars(
        select(CareEvent)
        .where(CareEvent.project_plant_id == item.id)
        .order_by(CareEvent.done_at.desc())
        .limit(limit)
    ).all()


@router.post(
    "/projects/{project_id}/plants/{project_plant_id}/care-events",
    response_model=CareEventCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_care_event(
    project_id: uuid.UUID,
    project_plant_id: uuid.UUID,
    data: CareEventCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = _plant_in_project(db, user, project_id, project_plant_id)
    if item.status != "owned":
        raise HTTPException(status_code=422, detail="Il diario è solo per le piante che possiedi")
    done_at = _validated_done_at(data.done_at)
    event, reminder, suggest = register_care_event(db, item, data.activity_type, done_at, data.note)
    db.commit()
    db.refresh(event)
    out = CareEventCreated.model_validate(event)
    out.suggest_reminder = suggest
    if reminder is not None:
        db.refresh(reminder)
        out.next_reminder = ReminderOut.model_validate(reminder)
    return out


@router.delete("/care-events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_care_event(
    event_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    event = db.scalar(
        select(CareEvent)
        .join(ProjectPlant, CareEvent.project_plant_id == ProjectPlant.id)
        .join(Project, ProjectPlant.project_id == Project.id)
        .where(CareEvent.id == event_id, Project.user_id == user.id)
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Intervento non trovato")
    item = event.project_plant
    was_watering = event.activity_type == "watering"
    db.delete(event)
    db.flush()
    if was_watering:
        sync_watering_reminder(db, item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)