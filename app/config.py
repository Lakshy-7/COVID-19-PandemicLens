"""Application settings, overridable through environment variables or a .env file."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]


def _load_env_file(path: Path) -> None:
    """Minimal .env reader: KEY=VALUE lines; real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    end_date: date
    raw_dir: Path = BASE_DIR / "data" / "raw"
    frontend_dir: Path = BASE_DIR / "frontend"


def get_settings() -> Settings:
    _load_env_file(BASE_DIR / ".env")
    raw_end = os.getenv("PANDEMICLENS_END_DATE", "2020-10-05")
    raw_port = os.getenv("PANDEMICLENS_PORT", "8000")
    try:
        end_date = date.fromisoformat(raw_end)
    except ValueError as error:
        raise SystemExit(f"PANDEMICLENS_END_DATE must be YYYY-MM-DD, got {raw_end!r}") from error
    if not date(2020, 8, 1) <= end_date <= date(2021, 8, 4):
        raise SystemExit("PANDEMICLENS_END_DATE must be between 2020-08-01 and 2021-08-04 (recovery data stops after that)")
    if not raw_port.isdigit() or not 1 <= int(raw_port) <= 65535:
        raise SystemExit(f"PANDEMICLENS_PORT must be a number from 1 to 65535, got {raw_port!r}")
    return Settings(host=os.getenv("PANDEMICLENS_HOST", "127.0.0.1"), port=int(raw_port), end_date=end_date)
