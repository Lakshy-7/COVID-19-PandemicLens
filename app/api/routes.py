"""REST API. Every parameter is validated; unknown countries return 404."""
from __future__ import annotations

from enum import Enum

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

from app.ml.clustering import K_RANGE
from app.ml.forecasting import MAX_HORIZON
from app.services.analytics import OUTCOME_FIELDS, SOCIO_FIELDS

router = APIRouter(prefix="/api")
MAX_COMPARE = 8

SocioField = Enum("SocioField", {k: k for k in SOCIO_FIELDS}, type=str)
Outcome = Enum("Outcome", {k: k for k in OUTCOME_FIELDS}, type=str)


class Metric(str, Enum):
    confirmed = "confirmed"
    deaths = "deaths"


class Mode(str, Enum):
    daily = "daily"
    cumulative = "cumulative"


class Model(str, Enum):
    auto = "auto"
    naive = "naive"
    trend = "trend"
    ridge = "ridge"
    gbm = "gbm"


class Method(str, Enum):
    pearson = "pearson"
    spearman = "spearman"


def services(request: Request):
    return request.app.state.services


def require_country(request: Request, name: str) -> str:
    if name not in services(request).analytics.table.index:
        raise HTTPException(404, f"Unknown country: {name!r}")
    return name


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/overview")
def overview(request: Request):
    return services(request).analytics.overview()


@router.get("/countries")
def countries(request: Request):
    return services(request).analytics.summary_records()


@router.get("/countries/{name}/series")
def country_series(request: Request, name: str, window: int = Query(7, ge=1, le=30)):
    analytics = services(request).analytics
    require_country(request, name)
    frame = analytics.country_series(name, window)
    body = {column: [float(v) for v in frame[column]] for column in frame}
    body["dates"] = [d.date().isoformat() for d in frame.index]
    summary = next(r for r in analytics.summary_records() if r["country"] == name)
    return {"country": name, "window": window, "summary": summary, "series": body}


@router.get("/countries/{name}/export")
def export_country(request: Request, name: str):
    require_country(request, name)
    frame = services(request).analytics.country_series(name, 7)
    frame.index.name = "date"
    safe = "".join(c if c.isalnum() else "_" for c in name)
    return Response(frame.to_csv(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{safe}_covid19.csv"'})


@router.get("/compare")
def compare(request: Request,
            country: list[str] = Query(..., description="Repeat for each country"),
            metric: Metric = Metric.confirmed, mode: Mode = Mode.daily, per_million: bool = True,
            since: int | None = Query(None, ge=1, le=1_000_000, description="Align at the Nth confirmed case")):
    names = list(dict.fromkeys(country))
    if len(names) > MAX_COMPARE:
        raise HTTPException(422, f"Compare at most {MAX_COMPARE} countries at a time")
    for name in names:
        require_country(request, name)
    return services(request).analytics.compare(names, metric.value, mode.value, per_million, since)


@router.get("/forecast")
def forecast(request: Request, country: str, metric: Metric = Metric.confirmed,
             horizon: int = Query(14, ge=1, le=MAX_HORIZON), model: Model = Model.auto):
    require_country(request, country)
    try:
        return services(request).forecasts.get(metric.value).forecast(country, horizon, model.value)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/forecast/leaderboard")
def leaderboard(request: Request, metric: Metric = Metric.confirmed,
                horizon: int = Query(14, ge=1, le=MAX_HORIZON)):
    forecaster = services(request).forecasts.get(metric.value)
    return {"rows": forecaster.leaderboard(horizon), "auto_model": forecaster.best_model(horizon),
            "holdout_origins": [forecaster.dates[o].date().isoformat() for o in sorted(forecaster.holdout)]}


@router.get("/clusters")
def clusters(request: Request, k: int | None = Query(None, ge=K_RANGE.start, le=K_RANGE.stop - 1)):
    return services(request).clusters.result(k)


@router.get("/socio/scatter")
def scatter(request: Request, x: SocioField = SocioField.gdp_per_capita, y: Outcome = Outcome.deaths_per_million,
            min_cases: int = Query(5000, ge=0, le=1_000_000), log_x: bool = False,
            method: Method = Method.pearson):
    return services(request).analytics.scatter(x.value, y.value, min_cases, log_x, method.value)


@router.get("/socio/correlations")
def correlations(request: Request, min_cases: int = Query(5000, ge=0, le=1_000_000),
                 method: Method = Method.pearson):
    analytics = services(request).analytics
    return {**analytics.correlations(min_cases, method.value), "replication": analytics.replication()}


@router.get("/socio/drivers")
def drivers(request: Request, target: Outcome = Outcome.deaths_per_million):
    return services(request).drivers.analyse(target.value)


@router.get("/quality")
def quality(request: Request):
    return services(request).analytics.quality()


@router.get("/fields")
def fields():
    return {"socio": SOCIO_FIELDS, "outcomes": OUTCOME_FIELDS}
