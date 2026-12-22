import os
from typing import Any

import requests

NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
API_KEY_ENV = "NVD_API_KEY"
TIMEOUT = (3.05, 10)


class UnexpectedStatusError(Exception):
    """NVD відповів статусом, відмінним від 200, без HTTP-помилки."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"неочікуваний статус відповіді {status_code}")
        self.status_code = status_code


def build_headers() -> dict[str, str]:
    """Повернути заголовки запиту, з apiKey лише якщо ключ задано."""
    headers = {"Accept": "application/json"}
    key = (os.getenv(API_KEY_ENV) or "").strip()
    if key:
        headers["apiKey"] = key
    return headers


def fetch_response(cve_id: str) -> Any:
    """Виконати один GET-запит до NVD і повернути декодований JSON."""
    response = requests.get(
        NVD_API_URL,
        params={"cveId": cve_id},
        headers=build_headers(),
        timeout=TIMEOUT,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise UnexpectedStatusError(response.status_code)
    return response.json()
