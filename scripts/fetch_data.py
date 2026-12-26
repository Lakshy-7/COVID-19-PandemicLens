"""Download the public source data used by PandemicLens into data/raw/.

The committed files in data/raw/ were produced by this script, so you only need
to run it to rebuild them. It requires an internet connection:

    python scripts/fetch_data.py
"""
from __future__ import annotations

import csv
import hashlib
import io
import sys
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
GITHUB = "https://raw.githubusercontent.com"
JHU = f"{GITHUB}/CSSEGISandData/COVID-19/master/csse_covid_19_data/csse_covid_19_time_series"
WB = f"{GITHUB}/vis-society/World-Bank-Data-by-Indicators/master"
GAPMINDER = f"{GITHUB}/open-numbers/ddf--open_numbers--world_development_indicators/master"
# Indicators taken from the Open Numbers copy: (file path, column, World Bank code)
OPEN_NUMBERS = [
    ("datapoints/ddf--datapoints--sh_xpd_chex_gd_zs--by--geo--time.csv", "sh_xpd_chex_gd_zs", "SH.XPD.CHEX.GD.ZS"),
    ("datapoints/ddf--datapoints--sp_dyn_le00_in--by--geo--time.csv", "sp_dyn_le00_in", "SP.DYN.LE00.IN"),
]
COUNTRY_CODES = f"{GITHUB}/datasets/country-codes/main/data/country-codes.csv"

# (theme folder, column in the mirror, World Bank indicator code)
INDICATORS = [
    ("health", "Population, total", "SP.POP.TOTL"),
    ("economy-and-growth", "GDP per capita, PPP (current international $)", "NY.GDP.PCAP.PP.CD"),
    ("urban-development", "Urban population (% of total population)", "SP.URB.TOTL.IN.ZS"),
    ("urban-development", "Population living in slums (% of urban population)", "EN.POP.SLUM.UR.ZS"),
    ("agriculture-and-rural-development", "Rural population (% of total population)", "SP.RUR.TOTL.ZS"),
]
FIRST_YEAR, LAST_YEAR = 2000, 2019  # pre-pandemic values only


def download(url: str) -> str:
    print(f"  GET {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "pandemiclens-fetch"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return response.read().decode("utf-8-sig")


def fetch_jhu() -> None:
    for kind in ("confirmed", "deaths", "recovered"):
        name = f"time_series_covid19_{kind}_global.csv"
        (RAW / "jhu" / name).write_text(download(f"{JHU}/{name}"), encoding="utf-8", newline="")


def fetch_world_bank() -> None:
    rows: list[tuple[str, str, int, str]] = []
    cache: dict[str, str] = {}

    def theme(folder: str) -> list[dict[str, str]]:
        if folder not in cache:
            cache[folder] = download(f"{WB}/{folder}/{folder}.csv")
        return list(csv.DictReader(io.StringIO(cache[folder])))

    def keep(code: str, iso3: str, year: str, value: str) -> None:
        if value not in ("", None) and FIRST_YEAR <= int(year) <= LAST_YEAR:
            rows.append((iso3.upper(), code, int(year), value))

    for folder, column, code in INDICATORS:
        for row in theme(folder):
            keep(code, row["Country Code"], row["Year"], row[f"average_value_{column}"])

    for path, column, code in OPEN_NUMBERS:
        for row in csv.DictReader(io.StringIO(download(f"{GAPMINDER}/{path}"))):
            keep(code, row["geo"], row["time"], row[column])

    with open(RAW / "world_bank_indicators.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["iso3", "indicator", "year", "value"])
        writer.writerows(sorted(rows))


def fetch_country_codes() -> None:
    source = csv.DictReader(io.StringIO(download(COUNTRY_CODES)))
    columns = {
        "ISO3166-1-Alpha-3": "iso3",
        "ISO3166-1-numeric": "iso_numeric",
        "CLDR display name": "name",
        "official_name_en": "official_name",
        "UNTERM English Short": "short_name",
        "Continent": "continent",
    }
    with open(RAW / "country_codes.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns.values())
        for row in source:
            if row["ISO3166-1-Alpha-3"]:
                writer.writerow([row[column] for column in columns])


def write_checksums() -> None:
    lines = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(RAW).as_posix()}"
        for path in sorted(RAW.rglob("*.csv"))
    ]
    (RAW / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    (RAW / "jhu").mkdir(parents=True, exist_ok=True)
    try:
        fetch_jhu()
        fetch_world_bank()
        fetch_country_codes()
    except Exception as error:  # report any network or format problem plainly
        print(f"Download failed: {error}", file=sys.stderr)
        return 1
    write_checksums()
    print(f"Done. Files written to {RAW}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
