import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.project import Project
from app.models.project_plant import ProjectPlant
from app.models.reminder import Reminder
from app.models.user import User
from app.schemas.reminder import ReminderCreate, ReminderOut, ReminderStatus, ReminderUpdate
from app.services.care import as_utc, register_care_event
from app.services.ownership import get_user_project_plant

router = APIRouter(prefix="/reminders", tags=["reminders"])


def _get_user_reminder(db: Session, user: User, reminder_id: uuid.UUID) -> Reminder:
    reminder = db.scalar(
        select(Reminder)
        .join(ProjectPlant, Reminder.project_plant_id == ProjectPlant.id)
        .join(Project, ProjectPlant.project_id == Project.id)
        .where(Reminder.id == reminder_id, Project.user_id == user.id)
    )
    if reminder is None:
        raise HTTPException(status_code=404, detail="Promemoria non trovato")
    return reminder


@router.get("", response_model=list[ReminderOut])
def list_reminders(
    status_filter: ReminderStatus | None = Query(None, alias="status"),
    project_plant_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = (
        select(Reminder)
        .join(ProjectPlant, Reminder.project_plant_id == ProjectPlant.id)
        .join(Project, ProjectPlant.project_id == Project.id)
        .where(Project.user_id == user.id)
    )
    if status_filter:
        stmt = stmt.where(Reminder.status == status_filter)
    if project_plant_id:
        stmt = stmt.where(Reminder.project_plant_id == project_plant_id)
    return db.scalars(stmt.order_by(Reminder.due_date)).all()


@router.post("", response_model=ReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder(
    data: ReminderCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    item = get_user_project_plant(db, user, data.project_plant_id)
    if item.status != "owned":
        raise HTTPException(status_code=422, detail="I promemoria sono solo per le piante che possiedi")
    if data.activity_type == "watering":
        raise HTTPException(
            status_code=422, detail="Per l'irrigazione imposta l'intervallo sulla pianta"
        )
    reminder = Reminder(
        project_plant_id=item.id,
        title=data.title,
        activity_type=data.activity_type,
        due_date=as_utc(data.due_date),
        message=data.message,
    )
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.patch("/{reminder_id}", response_model=ReminderOut)
def update_reminder(
    reminder_id: uuid.UUID,
    data: ReminderUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    reminder = _get_user_reminder(db, user, reminder_id)
    changes = data.model_dump(exclude_unset=True)
    for field in ("status", "title", "due_date"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"'{field}' non può essere vuoto")
    new_status = changes.pop("status", None)
    if "due_date" in changes:
        changes["due_date"] = as_utc(changes["due_date"])
    for field, value in changes.items():
        setattr(reminder, field, value)

    if new_status:
        if reminder.status != "pending":
            raise HTTPException(status_code=422, detail="Il promemoria è già chiuso")
        if new_status == "completed":
            register_care_event(db, reminder.project_plant, reminder.activity_type)
            if reminder.status == "pending":
                reminder.status = "completed"
                reminder.completed_at = datetime.now(timezone.utc)
        else:
            if reminder.activity_type == "watering":
                raise HTTPException(
                    status_code=422,
                    detail="L'irrigazione non si salta: usa «Annaffiata oggi» o cambia l'intervallo",
                )
            reminder.status = "skipped"
    db.commit()
    db.refresh(reminder)
    return reminder


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reminder(
    reminder_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    db.delete(_get_user_reminder(db, user, reminder_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)