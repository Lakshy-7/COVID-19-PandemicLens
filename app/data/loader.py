"""Load the raw files and turn them into one clean, validated in-memory dataset."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

# Rows in the JHU files that are not countries (ships, events, research stations).
NON_COUNTRIES = ("Diamond Princess", "MS Zaandam", "Summer Olympics 2020", "Winter Olympics 2022", "Antarctica")

# JHU spellings that do not appear in the country-code table.
ISO3_ALIASES = {
    "Burma": "MMR", "Congo (Brazzaville)": "COG", "Congo (Kinshasa)": "COD", "Cote d'Ivoire": "CIV",
    "Korea, North": "PRK", "Korea, South": "KOR", "Kosovo": "XKX", "Taiwan*": "TWN", "Turkey": "TUR",
    "United Kingdom": "GBR", "West Bank and Gaza": "PSE",
}
DISPLAY_NAMES = {
    "Burma": "Myanmar", "Congo (Brazzaville)": "Congo (Republic)", "Congo (Kinshasa)": "DR Congo",
    "Korea, North": "North Korea", "Korea, South": "South Korea", "Taiwan*": "Taiwan", "US": "United States",
}
CONTINENTS = {"AF": "Africa", "AS": "Asia", "EU": "Europe", "NA": "North America", "OC": "Oceania",
              "SA": "South America"}
CONTINENT_FIXES = {"XKX": "EU", "TWN": "AS"}

INDICATORS = {
    "SP.POP.TOTL": "population",
    "NY.GDP.PCAP.PP.CD": "gdp_per_capita",
    "SH.XPD.CHEX.GD.ZS": "health_expenditure",
    "SP.DYN.LE00.IN": "life_expectancy",
    "SP.URB.TOTL.IN.ZS": "urban_pct",
    "SP.RUR.TOTL.ZS": "rural_pct",
    "EN.POP.SLUM.UR.ZS": "slum_pct",
}


class DataError(RuntimeError):
    """Raised when a source file is missing or does not have the expected shape."""


@dataclass
class Dataset:
    dates: pd.DatetimeIndex
    confirmed: pd.DataFrame  # cumulative, one column per country
    deaths: pd.DataFrame
    recovered: pd.DataFrame
    countries: pd.DataFrame  # indexed by country name: iso3, continent, coordinates, indicators

    @property
    def names(self) -> list[str]:
        return list(self.confirmed.columns)


def _read_jhu(path: Path, end: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (cumulative series by country, mean coordinates by country)."""
    if not path.exists():
        raise DataError(f"Missing data file: {path}. Run: python scripts/fetch_data.py")
    raw = pd.read_csv(path)
    required = {"Province/State", "Country/Region", "Lat", "Long"}
    if not required.issubset(raw.columns):
        raise DataError(f"{path.name} is missing columns {sorted(required - set(raw.columns))}")
    raw = raw[~raw["Country/Region"].isin(NON_COUNTRIES)]
    date_columns = [c for c in raw.columns if c not in required]
    series = raw.groupby("Country/Region")[date_columns].sum(min_count=1).T
    series.index = pd.to_datetime(series.index, format="%m/%d/%y")
    series = series.sort_index().loc[: pd.Timestamp(end)]
    series = series.ffill().fillna(0).astype("int64")
    series = series.rename(columns=DISPLAY_NAMES)
    series.columns.name = None

    # Prefer the national row (no province) for coordinates, else the average of provinces.
    national = raw[raw["Province/State"].isna()].set_index("Country/Region")[["Lat", "Long"]]
    average = raw.groupby("Country/Region")[["Lat", "Long"]].mean()
    coords = national.combine_first(average).rename(index=DISPLAY_NAMES)
    return series, coords


def _country_table(raw_dir: Path, jhu_names: list[str], end: date) -> pd.DataFrame:
    codes = pd.read_csv(raw_dir / "country_codes.csv", keep_default_na=False)  # "NA" = North America
    lookup: dict[str, str] = {}
    for column in ("official_name", "short_name", "name"):
        lookup.update({n: iso for n, iso in zip(codes[column], codes["iso3"]) if n})
    lookup.update(ISO3_ALIASES)
    by_iso = codes.set_index("iso3")

    rows = []
    for jhu_name in jhu_names:
        iso3 = lookup.get(jhu_name)
        code = CONTINENT_FIXES.get(iso3) or (by_iso.at[iso3, "continent"] if iso3 in by_iso.index else "")
        numeric = by_iso.at[iso3, "iso_numeric"] if iso3 in by_iso.index else ""
        rows.append({
            "country": DISPLAY_NAMES.get(jhu_name, jhu_name),
            "iso3": iso3,
            "iso_numeric": str(numeric).split(".")[0].zfill(3) if str(numeric) else "",
            "continent": CONTINENTS.get(code, "Other"),
        })
    table = pd.DataFrame(rows).set_index("country")

    # Latest pre-pandemic value of each World Bank indicator, with its year.
    wb = pd.read_csv(raw_dir / "world_bank_indicators.csv")
    wb = wb[wb["year"] <= min(end.year, 2019)].sort_values("year")
    latest = wb.groupby(["iso3", "indicator"]).tail(1)
    values = latest.pivot(index="iso3", columns="indicator", values="value")
    years = latest.pivot(index="iso3", columns="indicator", values="year")
    for code, column in INDICATORS.items():
        table[column] = table["iso3"].map(values[code]) if code in values else np.nan
        table[f"{column}_year"] = table["iso3"].map(years[code]) if code in years else np.nan
    return table


def load_dataset(raw_dir: Path, end: date) -> Dataset:
    jhu = raw_dir / "jhu"
    frames, coords = {}, None
    for kind in ("confirmed", "deaths", "recovered"):
        frames[kind], kind_coords = _read_jhu(jhu / f"time_series_covid19_{kind}_global.csv", end)
        if kind == "confirmed":
            coords = kind_coords
    confirmed = frames["confirmed"]
    if confirmed.empty:
        raise DataError("No observations on or before the configured end date")
    deaths = frames["deaths"].reindex(index=confirmed.index, columns=confirmed.columns, fill_value=0)
    recovered = frames["recovered"].reindex(index=confirmed.index, columns=confirmed.columns, fill_value=0)

    reverse = {v: k for k, v in DISPLAY_NAMES.items()}
    jhu_names = [reverse.get(name, name) for name in confirmed.columns]
    countries = _country_table(raw_dir, jhu_names, end)
    countries = countries.join(coords.rename(columns={"Lat": "lat", "Long": "lon"}))
    return Dataset(confirmed.index, confirmed, deaths, recovered, countries.loc[confirmed.columns])
