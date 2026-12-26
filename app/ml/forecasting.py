"""Short-term forecasting of the 7-day average of daily new cases or deaths.

Four models are compared with a rolling-origin backtest:

* naive  - the latest 7-day average stays flat (the baseline to beat)
* trend  - damped log-linear extrapolation of the last three weeks
* ridge  - linear regression on lagged features, pooled over all countries
* gbm    - gradient boosted trees on the same pooled features

Each model only ever sees data up to its forecast origin. The model for a country
is chosen on older origins and then scored on newer holdout origins, so the
reported error is not the error that was used to make the choice. "Auto" picks
one model per forecast length (lowest median error across countries on the older
origins), which is far less noisy than picking separately for every country.
"""
from __future__ import annotations

import threading

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.services.analytics import daily_new

MODELS = ("naive", "trend", "ridge", "gbm")
MODEL_LABELS = {"naive": "Flat baseline", "trend": "Damped trend", "ridge": "Ridge regression",
                "gbm": "Gradient boosting"}
MAX_HORIZON = 28
STEP = 14
HOLDOUT_ORIGINS = 3
SELECTION_ORIGINS = 5
WARMUP = 35  # days of history needed to build features
MIN_TOTAL = {"confirmed": 1000, "deaths": 100}


def smooth_new(cumulative: pd.DataFrame) -> np.ndarray:
    """7-day average of daily new values, shape (days, countries)."""
    return daily_new(cumulative).rolling(7, min_periods=1).mean().to_numpy(dtype=float)


def features(log_y: np.ndarray, t: int) -> np.ndarray:
    """Features for every country using only rows <= t."""
    level = log_y[t]
    lags = [level - log_y[t - k] for k in (1, 3, 7, 14, 21, 28)]
    acceleration = (level - log_y[t - 7]) - (log_y[t - 7] - log_y[t - 14])
    volatility = np.std(np.diff(log_y[t - 14: t + 1], axis=0), axis=0)
    return np.column_stack([level, *lags, acceleration, volatility])


class Forecaster:
    def __init__(self, cumulative: pd.DataFrame, metric: str):
        self.metric = metric
        self.dates = cumulative.index
        self.names = list(cumulative.columns)
        self.y = smooth_new(cumulative)
        self.log_y = np.log1p(self.y)
        totals = cumulative.iloc[-1].to_numpy()
        self.eligible = totals >= MIN_TOTAL[metric]
        self.cumulative = cumulative.to_numpy()

        last = len(self.dates) - 1
        newest = last - MAX_HORIZON
        self.holdout = [newest - STEP * k for k in range(HOLDOUT_ORIGINS)]
        first_allowed = min(self.holdout) - MAX_HORIZON  # selection targets end before the holdout starts
        self.selection = [first_allowed - STEP * k for k in range(SELECTION_ORIGINS)]
        self.selection = [o for o in self.selection if o >= WARMUP + 2 * MAX_HORIZON]
        if not self.selection:
            raise ValueError("Not enough history to backtest the forecasting models")

        self._backtests = {o: self._predict_all(o) for o in (*self.selection, *self.holdout)}
        self._final = self._predict_all(last)
        self._score()

    # ---------- models ----------
    def _training_data(self, origin: int) -> tuple[np.ndarray, np.ndarray]:
        xs, ys = [], []
        for t in range(WARMUP, origin, 3):
            base = features(self.log_y, t)
            active = self.y[t] >= 1
            for h in (1, 3, 5, 7, 10, 14, 18, 21, 25, 28):
                if t + h > origin:  # never learn from the future
                    break
                xs.append(np.column_stack([base[active], np.full(active.sum(), h)]))
                ys.append(self.log_y[t + h][active] - self.log_y[t][active])
        return np.vstack(xs), np.concatenate(ys)

    def _predict_all(self, origin: int) -> dict[str, np.ndarray]:
        """Forecast horizons 1..MAX_HORIZON for every country; arrays are (horizon, countries)."""
        horizons = np.arange(1, MAX_HORIZON + 1)
        level = self.log_y[origin]
        out = {"naive": np.tile(self.y[origin], (MAX_HORIZON, 1))}

        window = self.log_y[origin - 20: origin + 1]
        x = np.arange(len(window)) - (len(window) - 1) / 2
        slope = (x[:, None] * (window - window.mean(axis=0))).sum(axis=0) / (x ** 2).sum()
        damped = np.cumsum(0.93 ** horizons)
        out["trend"] = np.expm1(level + np.outer(damped, np.clip(slope, -0.2, 0.2))).clip(min=0)

        train_x, train_y = self._training_data(origin)
        base = features(self.log_y, origin)
        estimators = {
            "ridge": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
            "gbm": HistGradientBoostingRegressor(max_iter=150, learning_rate=0.05, max_leaf_nodes=15,
                                                 min_samples_leaf=80, l2_regularization=1.0, random_state=42,
                                                 loss="absolute_error", early_stopping=False),
        }
        for name, estimator in estimators.items():
            estimator.fit(train_x, train_y)
            rows = np.vstack([np.column_stack([base, np.full(len(base), h)]) for h in horizons])
            change = np.clip(estimator.predict(rows), -3, 3).reshape(MAX_HORIZON, len(base))
            out[name] = np.expm1(level + change).clip(min=0)
        return out

    # ---------- evaluation ----------
    def _wape(self, origins: list[int], model: str, horizon: int) -> np.ndarray:
        """Weighted absolute percentage error per country over the given origins."""
        errors = np.zeros(len(self.names))
        actual_sum = np.zeros(len(self.names))
        for origin in origins:
            actual = self.y[origin + 1: origin + horizon + 1]
            errors += np.abs(self._backtests[origin][model][:horizon] - actual).sum(axis=0)
            actual_sum += actual.sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(actual_sum >= horizon, 100 * errors / actual_sum, np.nan)

    def _log_residuals(self, origins: list[int], model: str) -> np.ndarray:
        chunks = []
        for origin in origins:
            active = self.eligible & (self.y[origin] >= 1)
            actual = self.log_y[origin + 1: origin + MAX_HORIZON + 1][:, active]
            chunks.append(actual - np.log1p(self._backtests[origin][model][:, active]))
        return np.concatenate(chunks, axis=1)

    def _score(self) -> None:
        # 80% interval: 10th-90th percentile of selection-period errors, per forecast day.
        self.bands = {m: np.quantile(self._log_residuals(self.selection, m), [0.1, 0.9], axis=1) for m in MODELS}
        self.coverage = {}
        for model in MODELS:
            residual = self._log_residuals(self.holdout, model)
            low, high = self.bands[model]
            inside = (residual >= low[:, None]) & (residual <= high[:, None])
            self.coverage[model] = 100 * float(inside.mean())

    def best_model(self, horizon: int) -> str:
        """Model with the lowest median error across countries on the selection origins."""
        def median_error(model: str) -> float:
            scores = self._wape(self.selection, model, horizon)[self.eligible]
            return float(np.nanmedian(scores))

        return min(MODELS, key=median_error)

    def leaderboard(self, horizon: int) -> list[dict]:
        """Median holdout error across eligible countries for each model."""
        baseline = self._wape(self.holdout, "naive", horizon)
        rows = []
        for model in MODELS:
            scores = self._wape(self.holdout, model, horizon)
            mask = self.eligible & np.isfinite(scores) & np.isfinite(baseline)
            rows.append({
                "model": model, "label": MODEL_LABELS[model],
                "median_wape": float(np.median(scores[mask])),
                "beats_baseline_pct": None if model == "naive" else
                float(100 * np.mean(scores[mask] < baseline[mask])),
                "interval_coverage_pct": self.coverage[model],
                "countries": int(mask.sum()),
            })
        return sorted(rows, key=lambda r: r["median_wape"])

    def forecast(self, country: str, horizon: int, model: str = "auto") -> dict:
        index = self.names.index(country)
        if not self.eligible[index]:
            raise ValueError(f"{country} has fewer than {MIN_TOTAL[self.metric]} total {self.metric}; "
                             "too little data for a meaningful forecast")
        chosen = self.best_model(horizon) if model == "auto" else model
        values = self._final[chosen][:horizon, index]
        low, high = self.bands[chosen][:, :horizon]
        log_values = np.log1p(values)
        lower = np.expm1(log_values + low).clip(min=0)
        upper = np.expm1(log_values + high).clip(min=0)

        scores = []
        for name in MODELS:
            holdout = self._wape(self.holdout, name, horizon)[index]
            selection = self._wape(self.selection, name, horizon)[index]
            scores.append({"model": name, "label": MODEL_LABELS[name],
                           "selection_wape": float(selection) if np.isfinite(selection) else None,
                           "holdout_wape": float(holdout) if np.isfinite(holdout) else None})

        origin = max(self.holdout)
        future = pd.date_range(self.dates[-1] + pd.Timedelta(days=1), periods=horizon)
        history = 120
        return {
            "country": country, "metric": self.metric, "horizon": horizon,
            "model": chosen, "model_label": MODEL_LABELS[chosen], "auto": model == "auto",
            "history": {"dates": [d.date().isoformat() for d in self.dates[-history:]],
                        "values": [round(float(v), 2) for v in self.y[-history:, index]]},
            "forecast": {"dates": [d.date().isoformat() for d in future],
                         "values": [round(float(v), 2) for v in values],
                         "lower": [round(float(v), 2) for v in lower],
                         "upper": [round(float(v), 2) for v in upper]},
            "backtest": {"dates": [d.date().isoformat() for d in self.dates[origin + 1: origin + horizon + 1]],
                         "predicted": [round(float(v), 2) for v in
                                       self._backtests[origin][chosen][:horizon, index]]},
            "scores": scores,
            "interval_coverage_pct": self.coverage[chosen],
        }


class ForecastService:
    """Builds one Forecaster per metric on first use and caches it."""

    def __init__(self, data):
        self.data = data
        self._cache: dict[str, Forecaster] = {}
        self._lock = threading.Lock()

    def get(self, metric: str) -> Forecaster:
        with self._lock:
            if metric not in self._cache:
                self._cache[metric] = Forecaster(getattr(self.data, metric), metric)
            return self._cache[metric]
