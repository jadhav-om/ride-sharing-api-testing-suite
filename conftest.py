import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict
from urllib.parse import urlparse

import pytest
import requests

from utils.api_client import APIClient
from utils.config import SETTINGS, schema_path
from utils.test_data import create_login_payload, create_user_payload

ROOT_DIR = Path(__file__).resolve().parent
_MOCK_SERVER_PROCESS = None


def _health_url() -> str:
    return f"{SETTINGS.base_url}/health"


def _is_server_up() -> bool:
    try:
        response = requests.get(_health_url(), timeout=1.5)
        return response.status_code == 200
    except requests.RequestException:
        return False


def _wait_for_server(timeout_seconds: int) -> None:
    start = time.time()
    while time.time() - start < timeout_seconds:
        if _is_server_up():
            return
        time.sleep(0.5)
    raise RuntimeError(f'Mock server is not healthy at {SETTINGS.base_url} after {timeout_seconds}s')


def _is_local_target() -> bool:
    base = urlparse(SETTINGS.base_url)
    return base.hostname in {'127.0.0.1', 'localhost'}


def pytest_sessionstart(session):
    global _MOCK_SERVER_PROCESS

    # Under xdist, run startup only in controller process.
    if hasattr(session.config, 'workerinput'):
        return

    if not SETTINGS.start_mock_server or not _is_local_target():
        return

    if _is_server_up():
        return

    _MOCK_SERVER_PROCESS = subprocess.Popen(
        [sys.executable, '-m', 'mock_service.app'],
        cwd=str(ROOT_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _wait_for_server(SETTINGS.mock_server_startup_timeout)


def pytest_sessionfinish(session, exitstatus):
    # Under xdist, shutdown only in controller process.
    if hasattr(session.config, 'workerinput'):
        return

    if _MOCK_SERVER_PROCESS is None:
        return

    if _MOCK_SERVER_PROCESS.poll() is None:
        _MOCK_SERVER_PROCESS.terminate()
        try:
            _MOCK_SERVER_PROCESS.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _MOCK_SERVER_PROCESS.kill()


@pytest.fixture(scope='session')
def schemas() -> Dict[str, Dict]:
    return {
        'user': json.loads(schema_path('user_schema.json').read_text(encoding='utf-8')),
        'ride': json.loads(schema_path('ride_schema.json').read_text(encoding='utf-8')),
        'payment': json.loads(schema_path('payment_schema.json').read_text(encoding='utf-8')),
    }


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def registered_user(api_client, schemas):
    payload = create_user_payload()
    response, _ = api_client.post(
        '/api/v1/users/register',
        json=payload,
        expected_status=201,
        schema=schemas['user'],
    )
    user = response.json()
    user['password'] = payload['password']
    return user


@pytest.fixture
def auth_context(api_client, registered_user):
    login_payload = create_login_payload(registered_user['email'], registered_user['password'])
    response, _ = api_client.post('/api/v1/auth/login', json=login_payload, expected_status=200)
    token_data = response.json()
    token = token_data['access_token']

    return {
        'user': registered_user,
        'token': token,
        'headers': {'Authorization': f'Bearer {token}'},
    }

