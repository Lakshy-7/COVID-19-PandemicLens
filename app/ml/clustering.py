"""Group countries by the shape and severity of their epidemic (K-Means + PCA)."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.services.analytics import Analytics, daily_new

FEATURES = {
    "log_cases_pm": "Cases per million (log)",
    "log_deaths_pm": "Deaths per million (log)",
    "cfr": "Case fatality ratio (%)",
    "days_to_100": "Days until 100th case",
    "days_since_peak": "Days since peak",
    "current_vs_peak": "Current level vs. peak",
    "momentum": "Last 14 days vs. previous 14 (log)",
}
K_RANGE = range(2, 8)


class ClusterService:
    def __init__(self, analytics: Analytics, min_cases: int = 5000):
        data, table = analytics.data, analytics.table
        eligible = table[(table["confirmed"] >= min_cases) & table["population"].notna()]
        if len(eligible) < 20:
            raise ValueError("Not enough countries with data to cluster")
        new = daily_new(data.confirmed[eligible.index]).rolling(7, min_periods=1).mean()
        frame = pd.DataFrame(index=eligible.index)
        frame["log_cases_pm"] = np.log10(eligible["cases_per_million"])
        frame["log_deaths_pm"] = np.log10(eligible["deaths_per_million"] + 1)
        frame["cfr"] = eligible["cfr"].clip(upper=eligible["cfr"].quantile(0.97))
        frame["days_to_100"] = (data.confirmed[eligible.index] >= 100).to_numpy().argmax(axis=0)
        frame["days_since_peak"] = len(new) - 1 - new.to_numpy().argmax(axis=0)
        frame["current_vs_peak"] = new.iloc[-1] / new.max()
        frame["momentum"] = np.log((new.iloc[-14:].mean() + 1) / (new.iloc[-28:-14].mean() + 1))
        self.frame = frame
        self.table = eligible
        self.scaled = StandardScaler().fit_transform(frame[list(FEATURES)])
        pca = PCA(n_components=2, random_state=42)
        self.points = pca.fit_transform(self.scaled)
        self.explained = [float(v) for v in pca.explained_variance_ratio_]
        self.silhouettes = {k: float(silhouette_score(self.scaled, self._labels(k))) for k in K_RANGE}
        self.best_k = max(self.silhouettes, key=self.silhouettes.get)

    @lru_cache(maxsize=16)
    def _labels(self, k: int) -> tuple:
        labels = KMeans(n_clusters=k, n_init=20, random_state=42).fit_predict(self.scaled)
        # Number clusters from fewest to most deaths per million so colours are stable.
        order = np.argsort([self.frame["log_deaths_pm"].to_numpy()[labels == i].mean() for i in range(k)])
        rank = {int(old): new for new, old in enumerate(order)}
        return tuple(rank[int(v)] for v in labels)

    def result(self, k: int | None) -> dict:
        k = k or self.best_k
        labels = np.array(self._labels(k))
        overall_mean, overall_std = self.frame.mean(), self.frame.std().replace(0, 1)
        clusters = []
        for i in range(k):
            members = self.frame[labels == i]
            z = (members.mean() - overall_mean) / overall_std
            traits = [f"{'higher' if z[f] > 0 else 'lower'} {FEATURES[f].split(' (')[0].lower()}"
                      for f in z.abs().sort_values(ascending=False).index[:3] if abs(z[f]) >= 0.3]
            clusters.append({
                "id": i, "size": int(len(members)),
                "description": ", ".join(traits) if traits else "close to the average on every feature",
                "medians": {
                    "Cases per million": float(self.table["cases_per_million"][labels == i].median()),
                    "Deaths per million": float(self.table["deaths_per_million"][labels == i].median()),
                    "Case fatality ratio (%)": float(self.table["cfr"][labels == i].median()),
                    "Days since peak": float(members["days_since_peak"].median()),
                },
                "countries": sorted(members.index),
            })
        points = [{"country": name, "x": float(p[0]), "y": float(p[1]), "cluster": int(c)}
                  for name, p, c in zip(self.frame.index, self.points, labels)]
        return {"k": k, "best_k": self.best_k, "silhouettes": self.silhouettes, "clusters": clusters,
                "points": points, "explained_variance": self.explained, "features": list(FEATURES.values())}
