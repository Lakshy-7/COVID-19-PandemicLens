"""How well do pre-pandemic country indicators explain the outcomes? (Cross-validated.)"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import RepeatedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.services.analytics import SOCIO_FIELDS, Analytics

PREDICTORS = ["gdp_per_capita", "health_expenditure", "life_expectancy", "urban_pct", "population"]
LOG_PREDICTORS = ["gdp_per_capita", "population"]


class DriverService:
    def __init__(self, analytics: Analytics):
        self.analytics = analytics

    @lru_cache(maxsize=4)
    def analyse(self, target: str) -> dict:
        frame = self.analytics.socio_frame(1000)
        frame = frame[frame[target].notna()]
        x = frame[PREDICTORS].astype(float).copy()
        x[LOG_PREDICTORS] = np.log10(x[LOG_PREDICTORS])
        y = frame[target].to_numpy(dtype=float)
        y = y if target == "cfr" else np.log10(y + 1)
        folds = RepeatedKFold(n_splits=5, n_repeats=5, random_state=42)
        models = {
            "Ridge regression": make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                              RidgeCV(alphas=np.logspace(-2, 3, 20))),
            "Random forest": make_pipeline(SimpleImputer(strategy="median"), RandomForestRegressor(
                n_estimators=150, min_samples_leaf=5, random_state=42)),
        }
        results = []
        for name, model in models.items():
            scores = cross_val_score(model, x, y, cv=folds, scoring="r2")
            results.append({"model": name, "r2_mean": float(scores.mean()), "r2_std": float(scores.std())})
        best = max(results, key=lambda r: r["r2_mean"])
        fitted = models[best["model"]].fit(x, y)
        importance = permutation_importance(fitted, x, y, n_repeats=20, random_state=42)
        ranked = sorted(({"feature": SOCIO_FIELDS[f], "importance": float(max(v, 0))}
                         for f, v in zip(PREDICTORS, importance.importances_mean)),
                        key=lambda r: r["importance"], reverse=True)
        return {"target": target, "n": int(len(frame)), "models": results, "best_model": best["model"],
                "importance": ranked, "log_target": target != "cfr"}
