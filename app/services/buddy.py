import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.project_plant import ProjectPlant
from app.models.reminder import Reminder
from app.models.user import User
from app.schemas.buddy import BuddyMessage

THIRSTY_MESSAGES = [
    "Ehi! Controlla il terreno di {name}: potrebbe avere sete. Tocca la terra prima di annaffiare!",
    "Psst... {name} ti sta guardando con gli occhioni. Controlla la terra: se è asciutta, è ora di un sorso!",
    "{name} ha un po' di sete! Infila un dito nella terra e controlla prima di annaffiare.",
]
IGNORED_MESSAGES = [
    "Ehi... mi stai ignorando? {name} e io abbiamo bisogno di coccole.",
    "Ciao, ci sei? {name} ti aspetta da un po'. Una carezza e un controllo alla terra?",
    "Sono qui che aspetto... {name} sente la tua mancanza. Passiamo a trovarlo?",
]
HAPPY_MESSAGES = [
      "Tutto tranquillo! Le tue piante stanno bene, ottimo lavoro!",
    "Che bella giornata verde! Nessuna pianta ha sete, per ora.",
    "Evviva! Oggi non c'è nulla da fare. Goditi il tuo angolo verde!",
]


def _name(item: ProjectPlant) -> str:
    return item.nickname or item.plant.common_name


def get_buddy_message(
    db: Session, user: User, project_id: uuid.UUID | None = None, rng: random.Random | None = None
) -> BuddyMessage:
    rng = rng or random
    now = datetime.now(timezone.utc)
    stmt = (
        select(Reminder)
        .join(ProjectPlant, Reminder.project_plant_id == ProjectPlant.id)
        .join(Project, ProjectPlant.project_id == Project.id)
        .where(Project.user_id == user.id, Reminder.status == "pending", Reminder.due_date <= now)
        .order_by(Reminder.due_date)
    )
    if project_id is not None:
        stmt = stmt.where(Project.id == project_id)
    overdue = list(db.scalars(stmt))

    ignored = [r for r in overdue if r.due_date < now - timedelta(days=2)]
    if ignored:
        item = ignored[0].project_plant
        return BuddyMessage(
            mood="ignored",
            message=rng.choice(IGNORED_MESSAGES).format(name=_name(item)),
            project_plant_id=item.id,
        )

    thirsty = [r for r in overdue if r.activity_type == "watering"]
    if thirsty:
        item = thirsty[0].project_plant
        return BuddyMessage(
            mood="thirsty",
            message=rng.choice(THIRSTY_MESSAGES).format(name=_name(item)),
            project_plant_id=item.id,
        )

    return BuddyMessage(mood="happy", message=rng.choice(HAPPY_MESSAGES))