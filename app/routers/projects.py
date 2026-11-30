import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate
from app.services.projects import (
    PROJECT_FIELDS,
    get_owned_project,
    normalize_project_values,
    validate_project_values,
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(
        select(Project).where(Project.user_id == user.id).order_by(Project.created_at.desc())
    ).all()


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    data: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    values = data.model_dump()
    try:
        validate_project_values(values)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    normalize_project_values(values)
    project = Project(user_id=user.id, **values)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    return get_owned_project(db, user, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(db, user, project_id)
    changes = data.model_dump(exclude_unset=True)
    for field in ("name", "space_type", "has_pets"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"'{field}' non può essere vuoto")
    values = {field: getattr(project, field) for field in PROJECT_FIELDS} | changes
    try:
        validate_project_values(values)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    normalize_project_values(values)
    for field in PROJECT_FIELDS:
        setattr(project, field, values[field])
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    project = get_owned_project(db, user, project_id)
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)