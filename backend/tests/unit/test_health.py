"""Unit tests for the health endpoint. The DB session is mocked, so no database is required."""

from collections.abc import Callable, Iterator
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.database.session import get_db
from app.main import app


def _override_db(session: MagicMock) -> Callable[[], Iterator[MagicMock]]:
    def _get_db() -> Iterator[MagicMock]:
        yield session

    return _get_db


def _get_health(session: MagicMock) -> dict:
    app.dependency_overrides[get_db] = _override_db(session)
    try:
        response = TestClient(app).get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    return response.json()


def test_health_ok_when_database_reachable() -> None:
    session = MagicMock()
    session.execute.return_value.scalar_one.return_value = "3.4.3"

    body = _get_health(session)

    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["postgis_version"] == "3.4.3"


def test_health_degraded_when_database_unavailable() -> None:
    session = MagicMock()
    session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("down"))

    body = _get_health(session)

    assert body["status"] == "degraded"
    assert body["database"] == "unavailable"
    assert body["postgis_version"] is None
