from app.models.plant import Plant
from app.models.project import Project
from app.schemas.compatibility import CompatibilityOut
from app.schemas.plant import PlantOut
from app.services.compatibility import evaluate


def to_plant_out(plant: Plant, project: Project | None = None) -> PlantOut:
    """Scheda pianta. Con un progetto: tossicità per animali solo se has_pets, più la compatibilità."""
    out = PlantOut.model_validate(plant)
    show_pets = project is not None and project.has_pets
    if out.toxicity:
        out.toxicity = {k: v for k, v in out.toxicity.items() if k != "pets" or show_pets}
    if project is not None:
        out.compatibility = CompatibilityOut(**evaluate(project, plant))
    return out