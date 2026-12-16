from app.database import Base, SessionLocal, engine
from app.models import Project
from app.registry import LANGUAGES, TEMPLATES, VOICES

Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    if not db.query(Project).filter(Project.name == "Welcome project").first():
        db.add(Project(name="Welcome project", description="Starter project for trying the mock video pipeline"))
        db.commit()
print(f"Seeded registry: {len(LANGUAGES)} languages, {len(VOICES)} voices, "
      f"{len(TEMPLATES)} templates; created Welcome project when absent.")
