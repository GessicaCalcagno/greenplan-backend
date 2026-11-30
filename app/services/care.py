from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.care_event import CareEvent
from app.models.project_plant import ProjectPlant
from app.models.reminder import Reminder


def _now() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _name(pp: ProjectPlant) -> str:
    return pp.nickname or pp.plant.common_name


def _pending_watering(db: Session, pp: ProjectPlant) -> list[Reminder]:
    return list(
        db.scalars(
            select(Reminder).where(
                Reminder.project_plant_id == pp.id,
                Reminder.activity_type == "watering",
                Reminder.status == "pending",
            )
        )
    )


def _last_watering(db: Session, pp: ProjectPlant) -> datetime | None:
    return db.scalar(
        select(func.max(CareEvent.done_at)).where(
            CareEvent.project_plant_id == pp.id, CareEvent.activity_type == "watering"
        )
    )


def _upsert_pending_watering(db: Session, pp: ProjectPlant, pending: list[Reminder]) -> Reminder:
    base = _last_watering(db, pp) or _now()
    due = base + timedelta(days=pp.watering_interval_days)
    name = _name(pp)
    message = f"Ehi! Controlla il terreno di {name}: potrebbe avere sete. Tocca la terra prima di annaffiare!"
    if pending:
        reminder = pending[0]
        for extra in pending[1:]:
            db.delete(extra)
    else:
        reminder = Reminder(project_plant_id=pp.id, activity_type="watering", status="pending")
        db.add(reminder)
    reminder.title = f"Annaffia {name}"[:150]
    reminder.due_date = due
    reminder.message = message
    return reminder


def sync_watering_reminder(db: Session, pp: ProjectPlant) -> Reminder | None:
    """Allinea il promemoria di irrigazione in attesa a intervallo e stato della pianta."""
    if pp.status != "owned":
        for reminder in db.scalars(
            select(Reminder).where(Reminder.project_plant_id == pp.id, Reminder.status == "pending")
        ):
            db.delete(reminder)
        return None
    pending = _pending_watering(db, pp)
    if pp.watering_interval_days is None:
        for reminder in pending:
            db.delete(reminder)
        return None
    return _upsert_pending_watering(db, pp, pending)


def register_care_event(
    db: Session,
    pp: ProjectPlant,
    activity_type: str,
    done_at: datetime | None = None,
    note: str | None = None,
) -> tuple[CareEvent, Reminder | None, bool]:
    """Registra l'intervento. Restituisce (evento, nuovo promemoria, suggest_reminder)."""
    event = CareEvent(
        project_plant_id=pp.id, activity_type=activity_type, done_at=done_at or _now(), note=note
    )
    db.add(event)
    db.flush()
    reminder, suggest = None, False
    if activity_type == "watering":
        for old in _pending_watering(db, pp):
            old.status = "completed"
            old.completed_at = _now()
        db.flush()
        if pp.watering_interval_days is None:
            suggest = True
        else:
            reminder = _upsert_pending_watering(db, pp, [])
    return event, reminder, suggest