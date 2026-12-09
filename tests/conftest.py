"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.dependencies import build_services
from backend.main import app


@pytest.fixture(scope="session")
def services():
    return build_services()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
