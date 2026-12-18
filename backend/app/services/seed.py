"""Idempotent reference data: document categories and the optional initial admin."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import Category, User, UserRole

logger = logging.getLogger(__name__)

CATEGORIES: list[tuple[str, str, str]] = [
    ("contrato", "Contratos", "Acuerdos entre partes con obligaciones y contraprestaciones"),
    ("solicitud_arbitraje", "Solicitudes de arbitraje", "Peticiones para iniciar un proceso arbitral"),
    ("solicitud_conciliacion", "Solicitudes de conciliación", "Peticiones para iniciar una conciliación"),
    ("acta", "Actas", "Constancias de audiencias, sesiones o acuerdos"),
    ("resolucion", "Resoluciones", "Decisiones emitidas por un tribunal o autoridad"),
    ("informe", "Informes", "Reportes técnicos, periciales o de gestión"),
    ("administrativo", "Documentos administrativos", "Cartas, oficios, memorandos y similares"),
    ("otros", "Otros", "Documentos que no encajan en las categorías anteriores"),
]


def seed_categories(db: Session) -> None:
    existing = set(db.scalars(select(Category.slug)).all())
    db.add_all(
        Category(slug=slug, name=name, description=description)
        for slug, name, description in CATEGORIES
        if slug not in existing
    )
    db.commit()


def seed_admin(db: Session) -> None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        return
    email = settings.admin_email.lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        return
    db.add(
        User(
            name=settings.admin_name,
            email=email,
            password_hash=hash_password(settings.admin_password),
            role=UserRole.ADMIN,
        )
    )
    db.commit()
    logger.info("Initial admin user created")


def run_seed(db: Session) -> None:
    seed_categories(db)
    seed_admin(db)
