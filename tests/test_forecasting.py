from datetime import date

import numpy as np
import pytest

from app.data.loader import load_dataset
from app.ml.forecasting import MAX_HORIZON, MODELS, Forecaster


@pytest.fixture(scope="module")
def data(raw_dir):
    return load_dataset(raw_dir, date(2020, 10, 5))


@pytest.fixture(scope="module")
def forecaster(data):
    return Forecaster(data.confirmed, "confirmed")


@pytest.mark.parametrize("model", ["auto", *MODELS])
@pytest.mark.parametrize("horizon", [1, 14, MAX_HORIZON])
def test_forecast_shape_and_bounds(forecaster, model, horizon):
    result = forecaster.forecast("India", horizon, model)
    values = np.array(result["forecast"]["values"])
    lower, upper = np.array(result["forecast"]["lower"]), np.array(result["forecast"]["upper"])
    assert len(values) == len(result["forecast"]["dates"]) == horizon
    assert np.isfinite(values).all() and (values >= 0).all()
    assert (lower <= upper).all()
    assert result["forecast"]["dates"][0] == "2020-10-06"


def test_no_future_leakage(data, forecaster):
    """Changing data after an origin must not change the forecast made at that origin."""
    origin = forecaster.holdout[0]
    altered = data.confirmed.copy()
    altered.iloc[origin + 1:] *= 3
    other = Forecaster(altered, "confirmed")
    for model in MODELS:
        np.testing.assert_allclose(other._backtests[origin][model], forecaster._backtests[origin][model])


def test_selection_ends_before_holdout(forecaster):
    assert max(forecaster.selection) + MAX_HORIZON <= min(forecaster.holdout)


def test_leaderboard(forecaster):
    rows = forecaster.leaderboard(14)
    assert {r["model"] for r in rows} == set(MODELS)
    assert all(0 < r["median_wape"] < 200 and 50 < r["interval_coverage_pct"] <= 100 for r in rows)
