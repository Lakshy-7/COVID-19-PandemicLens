# Data sources

Downloaded on 26 December 2026 by `scripts/fetch_data.py`. `SHA256SUMS` records the exact files.

| File | Source | Notes |
|---|---|---|
| `jhu/*.csv` | Johns Hopkins CSSE, `csse_covid_19_time_series` (original repository) | Unmodified. Covers 2020-01-22 to 2023-03-09; the app cuts it at the configured end date. |
| `world_bank_indicators.csv` | GitHub copies of World Bank indicators (vis-society; Open Numbers) | Filtered to seven indicators and the years 2000-2019. |
| `country_codes.csv` | datasets/country-codes | Six columns kept. |

## Why copies for some sources

The reference project downloaded from the World Bank API and Datahub. Neither was
reachable when this project was built, so public GitHub copies were used.

## Checks performed

* Global confirmed cases on 2020-10-05: 35,550,803 (the reference study reports "nearing 35 million").
* Correlations recomputed with the reference study's filters have the same sign as the
  published ones; differences range from 0.01 to 0.11.
* 2019 population was compared with a second copy (datasets/population): the median ratio
  over 263 entries was 0.998, but only about half agreed within 2%, which suggests the two
  copies are of different revisions. Treat per-capita figures as approximate.

## Limitations

* JHU counts are reported cases, not infections. Testing differed hugely by country.
* The JHU files are the final archived version, so values for 2020 include later corrections
  and can differ from what was published on the day.
* Recovery data is missing for some countries and stops entirely in August 2021.
* Indicators are the latest value up to 2019; the year differs by country.
  Slum population is missing for many countries. Taiwan and Holy See have no population value.
* Cruise ships, Olympic events and Antarctica are excluded.
