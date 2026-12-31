"""FastAPI application factory."""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import Settings, get_settings
from app.database import Database
from app.logging_config import configure_logging
from app.responses import ApiError, err, ok

log = logging.getLogger("conferenceiq")

API_PREFIX = "/api/v1"


def _clean_validation_errors(errors: list) -> list:
    out = []
    for e in errors:
        out.append(
            {
                "field": ".".join(str(p) for p in e.get("loc", []) if p not in ("body", "query", "path")),
                "message": e.get("msg", ""),
                "type": e.get("type", ""),
            }
        )
    return out


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    db = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.create_all()
        if settings.seed_on_startup:
            from app.services import dataset_service

            with db.transaction() as s:
                if dataset_service.is_empty(s):
                    dataset_service.load_dataset(s, "primary")
                    log.info("database empty: loaded primary dataset")
        log.info("ConferenceIQ started (db=%s)", settings.database_url)
        yield
        db.engine.dispose()
        log.info("ConferenceIQ stopped; database connections closed")

    app = FastAPI(title="ConferenceIQ API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = db

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        t0 = time.perf_counter()
        response = await call_next(request)
        log.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, response.status_code,
                 (time.perf_counter() - t0) * 1000)
        return response

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status_code, content=err(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=err("VALIDATION_ERROR", "Request validation failed", _clean_validation_errors(exc.errors())),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(status_code=exc.status_code, content=err(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("unhandled error: %s", exc)
        return JSONResponse(status_code=500, content=err("INTERNAL_ERROR", "An unexpected error occurred"))

    @app.get(f"{API_PREFIX}/health")
    def health():
        return ok({"status": "ok", "app": settings.app_name, "version": "1.0.0"})

    from app.routers import register_routers

    register_routers(app, API_PREFIX)
    return app


app = create_app()  # uvicorn app.main:app
