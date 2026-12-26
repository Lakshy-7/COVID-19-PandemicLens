# PandemicLens

## Live Demo

**Try PandemicLens online:** [https://covid-19-pandemiclens.onrender.com](https://covid-19-pandemiclens.onrender.com)

> The hosted demo may take a short time to wake up after inactivity on Render's free instance.

**PandemicLens** is an interactive COVID-19 analytics dashboard built with FastAPI, Python and machine learning. It brings historical pandemic data together in one place so users can explore country-level trends, compare regions, inspect data quality, and evaluate short-term forecasting models.

> **Dataset period:** 22 January – 5 October 2020. This project is an educational analysis of historical data, not a source of current COVID-19 or medical guidance.

![PandemicLens overview](docs/screenshots/overview.png)

## Features

| Module | Capabilities |
|---|---|
| **Overview** | Global and continent-level summaries, interactive world map, rankings, searchable country table |
| **Country Explorer** | Daily and cumulative cases/deaths, smoothing, date filters, log scale, CSV export |
| **Country Comparison** | Compare up to 8 countries, per-capita metrics, alignment by date of first reported case |
| **Forecasting** | 1–28 day forecasts, four model approaches, uncertainty intervals, backtesting and model leaderboard |
| **Country Clusters** | K-Means clustering, silhouette scores and PCA visualisation |
| **Socio-economic Analysis** | Scatter plots, Pearson/Spearman correlations, cross-validated regression and replication checks |
| **Data Quality** | Missing values, reporting spikes, downward revisions and source information |

## Tech stack

- **Backend:** Python, FastAPI, Uvicorn
- **Data and machine learning:** pandas, NumPy, scikit-learn
- **Frontend:** HTML, CSS, JavaScript (ES modules), Apache ECharts
- **Testing:** pytest, HTTPX

The application runs locally without an API key, database, frontend build step or internet connection. Internet is only needed if you choose to download source data again or install dependencies.

## Run locally on Windows

**Recommended:** Python 3.11. The Windows dependency constraints pin compatible package versions.

1. Install [Python 3.11](https://www.python.org/downloads/) and make sure the Python launcher (`py`) is available.
2. Open this repository folder in VS Code.
3. Open **Terminal → New Terminal** and run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-windows.txt
.\.venv\Scripts\python.exe run.py
```

4. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. The launcher normally opens it automatically.
5. Press `Ctrl+C` in the terminal to stop the server.

If the `py` launcher is unavailable, use the full path to your Python 3.11 executable to create the virtual environment.

### Windows troubleshooting

| Issue | What to try |
|---|---|
| `py` is not recognised | Reinstall Python 3.11 with the Python launcher, or use the full path to `python.exe`. |
| Port 8000 is already in use | Run ` .\.venv\Scripts\python.exe run.py --port 8001` (without the leading space). |
| A package installation fails | Confirm the environment uses Python 3.11 and install with `-c constraints-windows.txt`. |
| Forecast page takes a moment on first visit | Models are trained in memory when the application starts. |

API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Run tests

Install the development dependencies and run the test suite:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints-windows.txt
.\.venv\Scripts\python.exe -m pytest
```

The tests cover data loading and checksums, API endpoints, input validation, forecast output and checks that forecasting does not use future observations.

## Forecasting methodology and evaluation

The forecasting target is the 7-day average of daily new cases or deaths. Four approaches are evaluated: a flat baseline, a damped log-linear trend, ridge regression and gradient boosting. The latter two are pooled across countries. The automatic selection uses older validation periods; the figures below are from later holdout periods.

Median weighted absolute percentage error across countries (lower is better):

| New cases | 7 days | 14 days | 28 days |
|---|---:|---:|---:|
| Gradient boosting | **13.9%** | **23.2%** | **36.0%** |
| Flat baseline | 16.6% | 25.1% | 39.9% |

| New deaths | 7 days | 14 days | 28 days |
|---|---:|---:|---:|
| Gradient boosting | 22.5% | 33.2% | 41.7% |
| Flat baseline | **21.0%** | **32.6%** | **41.5%** |

The results should be interpreted cautiously. The improvement over the baseline is modest for cases, while the baseline is as good as or better than gradient boosting for deaths. The holdout contains only three forecast dates from one phase of the pandemic, so these results are indicative rather than proof of general predictive performance. Gradient boosting beats the baseline in fewer than 60% of countries.

## Additional findings and limitations

- Country clusters overlap (silhouette score approximately 0.26).
- Socio-economic indicators explain only part of the variation in cases and deaths per million (cross-validated R² approximately 0.3–0.4), and explain very little of the case fatality ratio. These are country-level associations, not causal conclusions.
- Reported cases are not the same as total infections; testing and reporting practices varied substantially between countries.
- Historical JHU data includes later revisions and may differ from figures published at the time.
- Recovery data is incomplete for some countries and stops in August 2021.
- World Bank indicators use the latest available value up to 2019; the observation year varies by country, and some indicators have substantial missing data.
- Per-capita figures are approximate because population source copies can differ.

## Data sources

The dashboard uses historical data from Johns Hopkins CSSE, World Bank indicator datasets and country-code reference data. See [data/raw/SOURCES.md](data/raw/SOURCES.md) for source details, processing notes, checks and limitations.

To download the source files again (requires internet):

```powershell
.\.venv\Scripts\python.exe scripts/fetch_data.py
```

Upstream datasets can change. Re-fetching may update the recorded checksums and may affect reproducibility.

## Configuration

Configuration is optional. Copy `.env.example` to `.env` to change the host, port or analysis end date. The default end date is **2020-10-05**. The supported end-date range is documented in the example file.

No API keys or secrets are required.

## Project structure

```text
pandemiclens/
├── run.py                  # application entry point
├── app/
│   ├── main.py             # FastAPI application
│   ├── config.py           # configuration
│   ├── api/routes.py       # API endpoints and validation
│   ├── data/loader.py      # data loading and cleaning
│   ├── services/analytics.py
│   └── ml/                 # forecasting, clustering and drivers
├── frontend/               # dashboard HTML, CSS, JavaScript and chart assets
├── data/raw/               # source datasets, checksums and provenance
├── scripts/                # data download and map utilities
├── tests/                  # automated tests
└── docs/screenshots/       # dashboard screenshots
```

Forecasting models are trained in memory at application startup; pre-trained model files are not required.

## Screenshots

| Country Explorer | Compare |
|---|---|
| ![Country Explorer](docs/screenshots/explorer.png) | ![Compare](docs/screenshots/compare.png) |
| **Forecast** | **Clusters** |
| ![Forecast](docs/screenshots/forecast.png) | ![Clusters](docs/screenshots/clusters.png) |
| **Socio-economic Analysis** | **Dark Theme** |
| ![Socio-economic Analysis](docs/screenshots/socio.png) | ![Dark theme](docs/screenshots/overview-dark.png) |

## Verification

- The project has been run locally on Windows with Python 3.11 and the versions pinned in `constraints-windows.txt`.
- The automated test suite and browser checks were previously exercised in a Linux/Chromium environment. A complete Windows test-suite pass is not claimed here.

## License and acknowledgements

The project source code is released under the [MIT License](LICENSE). 
