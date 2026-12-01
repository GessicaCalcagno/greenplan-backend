import json
from pathlib import Path

from sqlalchemy import select

import app.models  # noqa: F401
from app.db.session import SessionLocal
from app.models.plant import Plant

SEED_FILE = Path(__file__).resolve().parent.parent / "app" / "data" / "plants_seed.json"
COLUMNS = set(Plant.__table__.columns.keys())


def main() -> None:
    items = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    db = SessionLocal()
    try:
        for item in items:
            unknown = set(item) - COLUMNS
            if unknown:
                raise ValueError(f"{item.get('external_id')}: chiavi sconosciute {unknown}")

            plant = db.scalar(
                select(Plant).where(Plant.provider == "curated", Plant.external_id == item["external_id"])
            )
            if plant is None:
                plant = Plant(provider="curated", external_id=item["external_id"])
                db.add(plant)
            for key, value in item.items():
                if key != "external_id":
                    setattr(plant, key, value)
        db.commit()
        print(f"Caricate {len(items)} piante.")
    finally:
        db.close()


if __name__ == "__main__":
    main()