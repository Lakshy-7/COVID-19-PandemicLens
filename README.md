# PandemicLens

A COVID-19 analytics dashboard with a FastAPI backend: explore outbreaks in 185 countries and territories,
compare them, forecast the next four weeks with honestly backtested models, cluster countries,
and study how pre-pandemic socio-economic indicators relate to outcomes.

Data covers **22 January to 5 October 2020**. This is a study of historical data, not current health information.

![Overview](docs/screenshots/overview.png)

## Features

| Page | What you can do |
|---|---|
| Overview | Headline totals, continent trends, zoomable world map, rankings, searchable and sortable country table |
| Country explorer | Daily and cumulative trends, smoothing window, date range, log scale, CSV download |
| Compare | Up to 8 countries, per million people, aligned at the Nth case |
| Forecast | 1 to 28 days ahead for cases or deaths, four models, 80% interval, backtest and leaderboard |
| Country clusters | K-Means with silhouette scores and a PCA view |
| Socio-economics | Scatter plots, Pearson or Spearman matrix, cross-validated regression, replication check |
| Data & quality | Sources, downward revisions, reporting spikes, missing values |

## Technology

Python, FastAPI, pandas, NumPy, scikit-learn; plain JavaScript (ES modules), Apache ECharts, HTML and CSS; pytest.
No database, build step, API key or internet connection is needed to run the app.

## Setup on Windows (VS Code, PowerShell)

Requires [Python](https://www.python.org/downloads/) 3.10 or newer (tick "Add python.exe to PATH" when installing).
Open the project folder in VS Code, then **Terminal > New Terminal**:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

The dashboard opens at <http://127.0.0.1:8000>. Press `Ctrl+C` to stop.
These commands call the virtual environment's Python directly, so no script activation is needed.

| Problem | Fix |
|---|---|
| `python` is not recognised | Use `py` in the first command, or reinstall Python with "Add to PATH" |
| Port 8000 is in use | `.\.venv\Scripts\python.exe run.py --port 8001` |
| Forecast page waits on first visit | The models train once per start; this takes a few seconds |

API documentation is at <http://127.0.0.1:8000/docs> (this page loads its styling from the internet).

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

The tests cover data loading and checksums, every API endpoint, input validation, forecast output
and a check that forecasts cannot see future data.

## Forecasting method and results

The target is the 7-day average of daily new values. Four models are compared: a flat baseline,
a damped log-linear trend, ridge regression and gradient boosting (the last two pooled over all countries).
"Auto" chooses one model per forecast length using older test periods; the figures below come from
later holdout periods. Median weighted absolute percentage error across countries, lower is better:

| New cases | 7 days | 14 days | 28 days |
|---|---|---|---|
| Gradient boosting | **13.9%** | **23.2%** | **36.0%** |
| Flat baseline | 16.6% | 25.1% | 39.9% |

| New deaths | 7 days | 14 days | 28 days |
|---|---|---|---|
| Gradient boosting | 22.5% | 33.2% | 41.7% |
| Flat baseline | **21.0%** | **32.6%** | **41.5%** |

"Auto" does not always pick the holdout winner, because it only looks at older periods: for 28-day case
forecasts it picks the flat baseline, and for 14 and 28-day death forecasts it picks gradient boosting.

The gain over the baseline for cases is modest, and for deaths the baseline is as good or better.
The holdout is only three forecast dates in one phase of the pandemic, so these figures are indicative.
The gradient boosting model beats the baseline in under 60% of countries.

## Other findings to read with care

* Clusters overlap (silhouette about 0.26).
* Socio-economic indicators explain only part of cases and deaths per million (cross-validated R² about 0.3 to 0.4)
  and almost none of the case fatality ratio. These are associations between countries, not causes.

## Data

See [data/raw/SOURCES.md](data/raw/SOURCES.md). Case data comes from Johns Hopkins CSSE; the World Bank indicators
are GitHub copies. To download again: `.\.venv\Scripts\python.exe scripts\fetch_data.py` (needs internet; upstream
files may have changed, in which case checksums are rewritten).

## Configuration

Optional: copy `.env.example` to `.env` to change host, port or the last day analysed (2020-08-01 to 2021-08-04).
Results and screenshots in this README use the default, 2020-10-05.

## Project structure

```
pandemiclens/
├── run.py                  # start the app
├── app/
│   ├── main.py             # FastAPI application
│   ├── config.py           # settings
│   ├── api/routes.py       # REST endpoints and validation
│   ├── data/loader.py      # cleaning and joining
│   ├── services/analytics.py
│   └── ml/                 # forecasting, clustering, drivers
├── frontend/               # dashboard (HTML, CSS, JS, map, chart library)
├── data/raw/               # source data, checksums, provenance
├── scripts/                # download data, rebuild map
├── tests/
└── docs/screenshots/
```

Models are trained in memory at start-up, so there are no model files to ship.

## Screenshots

| Country explorer | Compare |
|---|---|
| ![Explorer](docs/screenshots/explorer.png) | ![Compare](docs/screenshots/compare.png) |
| **Forecast** | **Clusters** |
| ![Forecast](docs/screenshots/forecast.png) | ![Clusters](docs/screenshots/clusters.png) |
| **Socio-economics** | **Dark theme** |
| ![Socio](docs/screenshots/socio.png) | ![Dark](docs/screenshots/overview-dark.png) |

## Tested on

Linux with Python 3.13, in a Chromium browser. It has not been run on a Windows machine;
the dependencies publish Windows packages for Python 3.10 to 3.14.

## License and credits

Code: MIT, see [LICENSE](LICENSE). Data and libraries: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
