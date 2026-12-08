"""FastAPI application factory. Run with:  uvicorn app.main:app"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1.collection import router as collection_router
from app.api.v1.routes import router
from app.core.config_files import get_config
from app.core.logging import configure_logging
from app.core.settings import get_settings
from app.repositories.object_store import ensure_buckets

log = logging.getLogger("edaip")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    config = get_config()  # fail fast on invalid YAML
    log.info(
        "EDAIP %s starting (env=%s, gates=%d, llm active=%s)",
        __version__,
        settings.env,
        len(config.gates.gates),
        config.llm.active,
    )
    try:
        ensure_buckets()
    except Exception as exc:  # storage may start after us; /health reports it
        log.warning("object storage not ready at startup: %s", exc)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="EDAIP API",
        version=__version__,
        description=(
            "Enterprise Data & AI Intelligence Platform. AI proposes; a person or a fixed rule approves."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(get_settings().cors_origins),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.include_router(collection_router)
    return app


app = create_app()
