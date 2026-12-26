import hashlib
from datetime import date

import pandas as pd
import pytest

from app.data.loader import NON_COUNTRIES, DataError, load_dataset
from app.services.analytics import daily_new


@pytest.fixture(scope="module")
def data(raw_dir):
    return load_dataset(raw_dir, date(2020, 10, 5))


def test_raw_files_match_recorded_checksums(raw_dir):
    for line in (raw_dir / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        content = (raw_dir / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(content).hexdigest() == digest, name


def test_window_and_totals(data):
    assert data.dates[0] == pd.Timestamp("2020-01-22")
    assert data.dates[-1] == pd.Timestamp("2020-10-05")
    # The reference study reports "nearing 35 million" at this date.
    assert 34e6 < data.confirmed.iloc[-1].sum() < 36.5e6


def test_dataset_is_clean(data):
    assert not set(NON_COUNTRIES) & set(data.names)
    assert data.confirmed.isna().sum().sum() == 0
    assert data.countries["iso3"].notna().all()
    assert data.countries["iso3"].is_unique
    assert (data.countries["continent"] != "Other").all()


def test_two_congos_stay_separate(data):
    assert {"DR Congo", "Congo (Republic)"} <= set(data.names)


def test_daily_new_never_negative():
    frame = pd.DataFrame({"a": [5, 9, 7, 12]})
    assert daily_new(frame)["a"].tolist() == [5, 4, 0, 5]


def test_missing_file_has_helpful_error(tmp_path):
    with pytest.raises(DataError, match="fetch_data"):
        load_dataset(tmp_path, date(2020, 10, 5))
