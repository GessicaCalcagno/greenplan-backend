import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ProjectPlant(Base):
    """Una riga = un esemplare di pianta in un progetto."""

    __tablename__ = "project_plants"
    __table_args__ = (
        CheckConstraint("status IN ('owned','wishlist')", name="ck_project_plants_status"),
        CheckConstraint(
            "watering_interval_days IS NULL OR (watering_interval_days BETWEEN 1 AND 90)",
            name="ck_project_plants_interval",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False
    )
    nickname: Mapped[str | None] = mapped_column(String(60))
    photo_path: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="owned")
    watering_interval_days: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    project: Mapped["Project"] = relationship(back_populates="project_plants")
    plant: Mapped["Plant"] = relationship()
    care_events: Mapped[list["CareEvent"]] = relationship(
        back_populates="project_plant", cascade="all, delete-orphan", passive_deletes=True
    )
    reminders: Mapped[list["Reminder"]] = relationship(
        back_populates="project_plant", cascade="all, delete-orphan", passive_deletes=True
    )
    