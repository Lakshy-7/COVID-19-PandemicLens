"""Descriptive analytics: totals, time series, rankings, socio-economics and data quality."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.data.loader import Dataset

# Correlations printed in the reference study's notebook (snapshot taken in October 2020).
REFERENCE_CORRELATIONS = [
    ("rural_pct", "cases_per_million", -0.46),
    ("health_expenditure", "deaths_per_million", 0.38),
    ("life_expectancy", "cases_per_million", 0.36),
    ("gdp_per_capita", "cases_per_million", 0.38),
    ("life_expectancy", "deaths_per_million", 0.39),
    ("cfr", "deaths_per_million", 0.63),
]

SOCIO_FIELDS = {
    "gdp_per_capita": "GDP per capita, PPP ($)",
    "health_expenditure": "Health expenditure (% of GDP)",
    "life_expectancy": "Life expectancy (years)",
    "urban_pct": "Urban population (%)",
    "rural_pct": "Rural population (%)",
    "slum_pct": "Urban population in slums (%)",
    "population": "Population",
}
OUTCOME_FIELDS = {
    "cases_per_million": "Cases per million",
    "deaths_per_million": "Deaths per million",
    "cfr": "Case fatality ratio (%)",
}


def clean(value):
    """Convert numpy scalars and NaN/inf into JSON-safe Python values."""
    if value is None:
        return None
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    return value


def records(frame: pd.DataFrame) -> list[dict]:
    return [{k: clean(v) for k, v in row.items()} for row in frame.to_dict("records")]


def daily_new(cumulative: pd.DataFrame | pd.Series):
    """Daily increments. Negative values (source revisions) are clipped to zero."""
    diff = cumulative.diff()
    diff.iloc[0] = cumulative.iloc[0]
    return diff.clip(lower=0)


class Analytics:
    def __init__(self, data: Dataset):
        self.data = data
        self.table = self._country_summary()

    # ---------- country summary ----------
    def _country_summary(self) -> pd.DataFrame:
        d = self.data
        t = d.countries.copy()
        t["confirmed"] = d.confirmed.iloc[-1]
        t["deaths"] = d.deaths.iloc[-1]
        recovered = d.recovered.iloc[-1].astype(float)
        # Several countries never published recoveries; a zero there means "not reported".
        recovered[(recovered == 0) & (t["confirmed"] > 1000)] = np.nan
        t["recovered"] = recovered
        t["active"] = (t["confirmed"] - t["deaths"] - t["recovered"]).clip(lower=0)
        t["cfr"] = 100 * t["deaths"] / t["confirmed"].replace(0, np.nan)
        for source, target in (("confirmed", "cases_per_million"), ("deaths", "deaths_per_million")):
            t[target] = t[source] / t["population"] * 1e6
        new_cases = daily_new(d.confirmed)
        t["new_cases_7d"] = new_cases.tail(7).mean()
        previous = new_cases.iloc[-14:-7].mean()
        t["weekly_change_pct"] = 100 * (t["new_cases_7d"] - previous) / previous.where(previous >= 1)
        return t

    def summary_records(self) -> list[dict]:
        columns = ["iso3", "iso_numeric", "continent", "lat", "lon", "population", "confirmed", "deaths",
                   "recovered", "active", "cfr", "cases_per_million", "deaths_per_million",
                   "new_cases_7d", "weekly_change_pct"]
        frame = self.table[columns].rename_axis("country").reset_index()
        return records(frame)

    # ---------- world ----------
    def overview(self) -> dict:
        d, t = self.data, self.table
        world = pd.DataFrame({"confirmed": d.confirmed.sum(axis=1), "deaths": d.deaths.sum(axis=1),
                              "recovered": d.recovered.sum(axis=1)})
        new = daily_new(world["confirmed"])
        continents = {}
        for continent in sorted(t["continent"].unique()):
            members = t.index[t["continent"] == continent]
            continents[continent] = daily_new(d.confirmed[members].sum(axis=1)).rolling(7, min_periods=1).mean()
        last = world.iloc[-1]
        return {
            "as_of": d.dates[-1].date().isoformat(),
            "start": d.dates[0].date().isoformat(),
            "countries": int((t["confirmed"] > 0).sum()),
            "totals": {
                "confirmed": int(last["confirmed"]),
                "deaths": int(last["deaths"]),
                "recovered": int(last["recovered"]),
                "cfr": float(100 * last["deaths"] / last["confirmed"]),
                "new_cases_7d": float(new.tail(7).mean()),
            },
            "dates": [x.date().isoformat() for x in d.dates],
            "world": {k: [int(v) for v in world[k]] for k in world},
            "daily_new_7d": [float(v) for v in new.rolling(7, min_periods=1).mean().round(1)],
            "continents": {k: [float(v) for v in s.round(1)] for k, s in continents.items()},
        }

    # ---------- series ----------
    def series(self, country: str, metric: str) -> pd.Series:
        """Cumulative series for one country (metric: confirmed, deaths or recovered)."""
        return getattr(self.data, metric)[country]

    def country_series(self, country: str, window: int) -> pd.DataFrame:
        d = self.data
        frame = pd.DataFrame(index=d.dates)
        for metric in ("confirmed", "deaths", "recovered"):
            cumulative = self.series(country, metric)
            frame[metric] = cumulative
            frame[f"new_{metric}"] = daily_new(cumulative)
            frame[f"new_{metric}_avg"] = frame[f"new_{metric}"].rolling(window, min_periods=1).mean().round(2)
        return frame

    def compare(self, countries: list[str], metric: str, mode: str, per_million: bool, since: int | None) -> dict:
        output = []
        for name in countries:
            cumulative = self.series(name, "deaths" if metric == "deaths" else "confirmed").astype(float)
            values = cumulative if mode == "cumulative" else daily_new(cumulative).rolling(7, min_periods=1).mean()
            if since is not None:
                reached = self.data.confirmed[name] >= since
                values = values[reached]
            population = self.table.at[name, "population"]
            if per_million:
                if not np.isfinite(population):
                    output.append({"country": name, "values": [], "note": "No population figure available"})
                    continue
                values = values / population * 1e6
            output.append({"country": name, "values": [clean(round(float(v), 3)) for v in values],
                           "note": None if len(values) else f"Never reached {since} confirmed cases"})
        axis = (list(range(max((len(s["values"]) for s in output), default=0))) if since is not None
                else [x.date().isoformat() for x in self.data.dates])
        return {"x": axis, "series": output}

    # ---------- socio-economic ----------
    def socio_frame(self, min_cases: int) -> pd.DataFrame:
        return self.table[(self.table["confirmed"] >= min_cases) & self.table["population"].notna()]

    def scatter(self, x: str, y: str, min_cases: int, log_x: bool, method: str) -> dict:
        frame = self.socio_frame(min_cases)[[x, y, "continent"]].dropna()
        excluded = 0
        if log_x:  # a logarithm only exists for positive values
            excluded = int((frame[x] <= 0).sum())
            frame = frame[frame[x] > 0]
        xs = np.log10(frame[x]) if log_x else frame[x]
        result = {"n": int(len(frame)), "excluded_non_positive": excluded, "r": None, "slope": None,
                  "intercept": None}
        if len(frame) >= 3 and xs.nunique() > 1 and frame[y].nunique() > 1:
            if method == "spearman":
                result["r"] = float(xs.rank().corr(frame[y].rank()))
            else:
                result["r"] = float(xs.corr(frame[y]))
            slope, intercept = np.polyfit(xs, frame[y], 1)
            result.update(slope=float(slope), intercept=float(intercept))
        result["points"] = records(frame.rename(columns={x: "x", y: "y"}).rename_axis("country").reset_index()) \
            if x != y else []
        return result

    def correlations(self, min_cases: int, method: str) -> dict:
        fields = [f for f in (*SOCIO_FIELDS, *OUTCOME_FIELDS)]
        frame = self.socio_frame(min_cases)[fields].astype(float)
        if method == "spearman":
            frame = frame.rank()
        matrix = frame.corr(min_periods=10)
        labels = {**SOCIO_FIELDS, **OUTCOME_FIELDS}
        return {"fields": fields, "labels": [labels[f] for f in fields], "n": int(len(frame)),
                "matrix": [[clean(round(float(v), 3)) for v in row] for row in matrix.to_numpy()]}

    def replication(self) -> list[dict]:
        """Recompute the reference study's correlations with its filters (>5000 cases, no Yemen)."""
        frame = self.table[(self.table["confirmed"] > 5000) & (self.table.index != "Yemen")
                           & self.table["population"].notna()]
        labels = {**SOCIO_FIELDS, **OUTCOME_FIELDS}
        rows = []
        for a, b, reported in REFERENCE_CORRELATIONS:
            filled = frame[[a, b]].fillna(frame[[a, b]].median())
            r = float(filled[a].corr(filled[b]))
            rows.append({"x": labels[a], "y": labels[b], "reference": reported, "ours": clean(round(r, 2)),
                         "difference": clean(round(r - reported, 2))})
        return rows

    # ---------- data quality ----------
    def quality(self) -> dict:
        d = self.data
        revisions, spikes = [], []
        for metric in ("confirmed", "deaths"):
            frame = getattr(d, metric)
            diff = frame.diff()
            for country in frame.columns:
                for day, value in diff[country][diff[country] < 0].items():
                    revisions.append({"country": country, "metric": metric, "date": day.date().isoformat(),
                                      "change": int(value)})
        new = daily_new(d.confirmed)
        baseline = new.shift(1).rolling(14, min_periods=14)
        median = baseline.median()
        q1, q3 = baseline.quantile(0.25), baseline.quantile(0.75)
        # A spike is far above both the typical level and the normal spread of the previous fortnight.
        flags = (new > 500) & (new > 4 * median) & (new > q3 + 5 * (q3 - q1))
        for country in new.columns:
            for day in new.index[flags[country]]:
                spikes.append({"country": country, "date": day.date().isoformat(), "value": int(new.at[day, country]),
                               "typical": int(median.at[day, country])})
        t = self.table
        return {
            "negative_revisions": sorted(revisions, key=lambda r: r["change"]),
            "spikes": sorted(spikes, key=lambda r: r["value"], reverse=True),
            "no_recovered_data": sorted(t.index[t["recovered"].isna()]),
            "missing_indicators": {label: int(t[field].isna().sum()) for field, label in SOCIO_FIELDS.items()},
            "countries_total": int(len(t)),
        }
