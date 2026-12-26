"""FastAPI application: loads the data once, serves the API and the dashboard."""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from app.api.routes import router
from app.config import Settings, get_settings
from app.data.loader import load_dataset
from app.ml.clustering import ClusterService
from app.ml.drivers import DriverService
from app.ml.forecasting import ForecastService
from app.services.analytics import Analytics

log = logging.getLogger("pandemiclens")


@dataclass
class Services:
    analytics: Analytics
    forecasts: ForecastService
    clusters: ClusterService
    drivers: DriverService


def build_services(settings: Settings) -> Services:
    data = load_dataset(settings.raw_dir, settings.end_date)
    analytics = Analytics(data)
    return Services(analytics, ForecastService(data), ClusterService(analytics), DriverService(analytics))


def _warm_up(services: Services) -> None:
    """Train the forecasting models in the background so the first visit is fast."""
    try:
        for metric in ("confirmed", "deaths"):
            services.forecasts.get(metric)
        log.info("Forecasting models are ready")
    except Exception:  # the request that needs the model will report the error
        log.exception("Background model training failed")


def create_app(settings: Settings | None = None, warm_up: bool = True) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.services = build_services(settings)
        if warm_up:
            threading.Thread(target=_warm_up, args=(app.state.services,), daemon=True).start()
        yield

    app = FastAPI(title="PandemicLens API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=2000)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception):
        log.exception("Unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "Internal server error. See the terminal for details."}, status_code=500)

    @app.middleware("http")
    async def revalidate_static(request: Request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    app.include_router(router)
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app
