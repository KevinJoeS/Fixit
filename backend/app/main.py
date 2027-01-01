"""FixIt API."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.ai.llm import get_language_model
from app.api.routes import dashboard, devices, diagnosis, images, profile, repair, reports, system
from app.core.config import get_settings
from app.core.errors import AppError
from app.database.base import Base
from app.database.session import get_session_factory
from app.database.session import get_engine
import app.models  # noqa: F401 - register ORM models before create_all
from app.diagnostic_rules.loader import get_categories
from app.services import profile as profiles
from app.services.safety.engine import get_safety_engine
from app.services.safety.rule_check import check_rule_text
from app.services.troubleshooting.rule_store import sync_rules
from app.services.vision.registry import get_vision_provider

logger = logging.getLogger("fixit")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Refuses to start with broken or unsafe rules, then loads the models once."""
    categories, safety = get_categories(), get_safety_engine()
    check_rule_text(categories, safety)
    settings = get_settings()
    if settings.demo_mode:
        Base.metadata.create_all(get_engine())
    with get_session_factory().begin() as db:
        added = sync_rules(db, categories, safety)
        user = profiles.current(db)
        if settings.demo_mode:
            from app.demo_seed import seed_demo_data
            seeded = seed_demo_data(db, user)
            logger.info("Demo mode enabled; seeded %d sample devices.", seeded)
    model, vision = get_language_model(), get_vision_provider()
    logger.info(
        "Rules ready (%d new versions). Language model: %s. Vision: %s.",
        added,
        model.model if model else "none, using rules",
        f"{vision.provider}, {vision.model}" if vision else "none",
    )
    yield


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    app = FastAPI(
        title="FixIt API",
        version="1.0.0",
        description="Device troubleshooting, repairability assessment and e-waste estimates.",
        lifespan=lifespan,
        # This page loads scripts from a public CDN. In production it would share its origin with the web app,
        # and those scripts could read everything in it.
        docs_url=None if settings.environment == "production" else "/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_host_list, www_redirect=False)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"code": exc.code, "message": exc.message}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = {}
        for error in exc.errors():
            location = [str(part) for part in error["loc"] if part not in ("body", "query", "path")]
            fields.setdefault(".".join(location) or "form", error["msg"].removeprefix("Value error, "))
        content = {"code": "invalid_input", "message": "Some of the details need correcting.", "fields": fields}
        return JSONResponse(jsonable_encoder(content), status_code=422)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        content = {"code": "server_error", "message": "Something went wrong on the server. Try again in a moment."}
        return JSONResponse(content, status_code=500)

    for module in (system, profile, devices, images, diagnosis, repair, reports, dashboard):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
