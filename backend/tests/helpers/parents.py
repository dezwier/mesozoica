"""Parent rows a test's data points at. Postgres enforces foreign keys; SQLite did not."""

from __future__ import annotations

from sqlmodel import Session

from app.shared.data_sources import DATA_SOURCE_FIELD
from app.features.specimens.models.dinosaur_type import DinosaurType
from app.features.specimens.models.fossil import Fossil
from app.features.sites.models.site import Site


def seed_dinosaurs(session: Session, *ids: int) -> None:
    for dino_id in ids:
        if session.get(DinosaurType, dino_id) is None:
            session.add(DinosaurType(id=dino_id, name=f"Dinosaur {dino_id}", wikipedia_page_id=900_000 + dino_id,
                                     wikipedia_title=f"Dinosaur {dino_id}"))
    session.commit()


def seed_sites(session: Session, *site_ids: int) -> None:
    for site_id in site_ids:
        if session.get(Site, site_id) is None:
            session.add(Site(site_id=site_id, latitude=40.0, longitude=-100.0, data_source=DATA_SOURCE_FIELD))
    session.commit()


def seed_fossils(session: Session, *fossil_ids: int, dinosaur_id: int = 1) -> None:
    seed_dinosaurs(session, dinosaur_id)
    for fossil_id in fossil_ids:
        if session.get(Fossil, fossil_id) is None:
            session.add(Fossil(id=fossil_id, dinosaur_id=dinosaur_id, identified_name=f"Fossil {fossil_id}"))
    session.commit()
