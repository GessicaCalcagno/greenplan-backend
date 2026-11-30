import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Numeric, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Plant(Base):
    __tablename__ = "plants"
    __table_args__ = (UniqueConstraint("provider", "external_id", name="uq_plants_provider_external_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(30), nullable=False, default="curated")
    external_id: Mapped[str] = mapped_column(String(100), nullable=False)
    scientific_name: Mapped[str | None] = mapped_column(String(255))
    common_name: Mapped[str] = mapped_column(String(255), nullable=False)
    archetype: Mapped[str | None] = mapped_column(String(20))
    suitable_spaces: Mapped[list | None] = mapped_column(JSONB)
    light_needs: Mapped[list | None] = mapped_column(JSONB)
    water_need: Mapped[str | None] = mapped_column(String(10))
    min_temp_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    wind_tolerance: Mapped[str | None] = mapped_column(String(10))
    toxicity: Mapped[dict | None] = mapped_column(JSONB)
    care_data: Mapped[dict | None] = mapped_column(JSONB)
    image_url: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )