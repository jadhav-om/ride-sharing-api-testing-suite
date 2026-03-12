import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import requests
from jsonschema import validate
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils.config import SETTINGS

logger = logging.getLogger(__name__)

SchemaInput = Union[Dict[str, Any], str, Path, None]


class APIClient:
    def __init__(self, base_url: Optional[str] = None) -> None:
        self.base_url = (base_url or SETTINGS.base_url).rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({'Content-Type': 'application/json'})

        retry_strategy = Retry(
            total=SETTINGS.retry_total,
            backoff_factor=SETTINGS.retry_backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)

    def _load_schema(self, schema: SchemaInput) -> Optional[Dict[str, Any]]:
        if schema is None:
            return None

        if isinstance(schema, dict):
            return schema

        schema_path = Path(schema)
        if not schema_path.exists():
            raise FileNotFoundError(f'Schema file not found: {schema_path}')

        return json.loads(schema_path.read_text(encoding='utf-8'))

    def request(
        self,
        method: str,
        endpoint: str,
        expected_status: Optional[int] = None,
        schema: SchemaInput = None,
        max_response_time_ms: Optional[int] = None,
        **kwargs: Any,
    ) -> Tuple[requests.Response, float]:
        url = f'{self.base_url}{endpoint}'
        timeout = kwargs.pop('timeout', SETTINGS.request_timeout)
        threshold_ms = max_response_time_ms or SETTINGS.max_response_time_ms

        start = time.perf_counter()
        response = self.session.request(method=method, url=url, timeout=timeout, **kwargs)
        elapsed_ms = (time.perf_counter() - start) * 1000

        logger.info('%s %s -> %s (%.2f ms)', method.upper(), endpoint, response.status_code, elapsed_ms)

        assert elapsed_ms <= threshold_ms, (
            f'Response time exceeded threshold for {method.upper()} {endpoint}: '
            f'{elapsed_ms:.2f} ms > {threshold_ms} ms'
        )

        if expected_status is not None:
            assert response.status_code == expected_status, (
                f'Expected status {expected_status}, got {response.status_code}. '
                f'Body: {response.text}'
            )

        loaded_schema = self._load_schema(schema)
        if loaded_schema is not None:
            validate(instance=response.json(), schema=loaded_schema)

        return response, elapsed_ms

    def get(self, endpoint: str, **kwargs: Any) -> Tuple[requests.Response, float]:
        return self.request('GET', endpoint, **kwargs)

    def post(self, endpoint: str, **kwargs: Any) -> Tuple[requests.Response, float]:
        return self.request('POST', endpoint, **kwargs)

    def put(self, endpoint: str, **kwargs: Any) -> Tuple[requests.Response, float]:
        return self.request('PUT', endpoint, **kwargs)

    def patch(self, endpoint: str, **kwargs: Any) -> Tuple[requests.Response, float]:
        return self.request('PATCH', endpoint, **kwargs)

    def delete(self, endpoint: str, **kwargs: Any) -> Tuple[requests.Response, float]:
        return self.request('DELETE', endpoint, **kwargs)

