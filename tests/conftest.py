import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import BASE_DIR, Settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    settings = Settings(host="127.0.0.1", port=8000, end_date=date(2020, 10, 5))
    with TestClient(create_app(settings, warm_up=False)) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def raw_dir():
    return BASE_DIR / "data" / "raw"
