import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT_DIR / '.env'

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)


def _to_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'y', 'on'}


def _to_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_float(value: str, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    base_url: str
    request_timeout: int
    max_response_time_ms: int
    retry_total: int
    retry_backoff_factor: float
    start_mock_server: bool
    mock_server_startup_timeout: int


SETTINGS = Settings(
    base_url=os.getenv('BASE_URL', 'http://127.0.0.1:5001').rstrip('/'),
    request_timeout=_to_int(os.getenv('REQUEST_TIMEOUT'), 10),
    max_response_time_ms=_to_int(os.getenv('MAX_RESPONSE_TIME_MS'), 1500),
    retry_total=_to_int(os.getenv('RETRY_TOTAL'), 2),
    retry_backoff_factor=_to_float(os.getenv('RETRY_BACKOFF_FACTOR'), 0.2),
    start_mock_server=_to_bool(os.getenv('START_MOCK_SERVER'), True),
    mock_server_startup_timeout=_to_int(os.getenv('MOCK_SERVER_STARTUP_TIMEOUT'), 30),
)


def schema_path(file_name: str) -> Path:
    return ROOT_DIR / 'schemas' / file_name

