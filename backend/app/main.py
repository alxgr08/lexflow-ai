import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, auth, classification, documents, entities, system
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import register_exception_handlers
from app.ml.classifier import get_classifier
from app.ml.entities import get_nlp
from app.services import pipeline
from app.services.seed import run_seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    with SessionLocal() as db:
        run_seed(db)
    get_classifier()  # load the models once at startup, not on the first request
    get_nlp()
    pipeline.resume_pending()
    yield
    pipeline.shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Gestión documental inteligente: carga, extracción, clasificación y análisis de PDF.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )
    register_exception_handlers(app)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(classification.router)
    app.include_router(entities.router)
    app.include_router(analytics.router)
    app.include_router(system.router)
    return app


app = create_app()
