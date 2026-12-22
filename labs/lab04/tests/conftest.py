import json
from typing import Any

import pytest

from labs.lab04.tests.factories import SAMPLE_PATH


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")


@pytest.fixture(scope="session")
def sample_text() -> str:
    """Текст синтетичної відповіді NVD."""
    return SAMPLE_PATH.read_text(encoding="utf-8")


@pytest.fixture
def sample_payload(sample_text: str) -> dict[str, Any]:
    """Нова копія синтетичної відповіді для кожного тесту."""
    return json.loads(sample_text)
