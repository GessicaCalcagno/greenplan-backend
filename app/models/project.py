import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("space_type IN ('balcony','terrace','garden','indoor')", name="ck_projects_space_type"),
        CheckConstraint("area_m2 IS NULL OR area_m2 > 0", name="ck_projects_area_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    space_type: Mapped[str] = mapped_column(String(20), nullable=False)
    area_m2: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    orientation: Mapped[str | None] = mapped_column(String(10))
    sunlight: Mapped[str | None] = mapped_column(String(20))
    sun_period: Mapped[str | None] = mapped_column(String(20))
    wind_exposure: Mapped[str | None] = mapped_column(String(10))
    cover_type: Mapped[str | None] = mapped_column(String(10))
    climate_zone: Mapped[str | None] = mapped_column(String(30))
    has_pets: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="projects")
    project_plants: Mapped[list["ProjectPlant"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )