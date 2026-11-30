import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.buddy import BuddyMessage
from app.services.buddy import get_buddy_message
from app.services.projects import get_owned_project

router = APIRouter(prefix="/buddy", tags=["buddy"])


@router.get("/message", response_model=BuddyMessage)
def buddy_message(
    project_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if project_id is not None:
        get_owned_project(db, user, project_id)
    return get_buddy_message(db, user, project_id)