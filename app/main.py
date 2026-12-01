from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.db.session import engine
from app.routers import auth, buddy, care_events, plants, project_plants, projects, reminders

app = FastAPI(title="GreenPlan API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(plants.router)
app.include_router(project_plants.router)
app.include_router(care_events.router)
app.include_router(reminders.router)
app.include_router(buddy.router)


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError:
        raise HTTPException(status_code=503, detail="Database non raggiungibile")
    return {"status": "ok", "database": "ok"}