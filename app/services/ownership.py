import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.project_plant import ProjectPlant
from app.models.user import User


def get_user_project_plant(db: Session, user: User, project_plant_id: uuid.UUID) -> ProjectPlant:
    item = db.scalar(
        select(ProjectPlant)
        .join(Project, ProjectPlant.project_id == Project.id)
        .where(ProjectPlant.id == project_plant_id, Project.user_id == user.id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Pianta del progetto non trovata")
    return item