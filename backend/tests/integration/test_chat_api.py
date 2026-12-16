"""POST /chat end to end with a scripted (mocked) LLM and synthetic PostGIS data.

All records are SYNTHETIC test fixtures near 0°N 0°E — not real destinations. No paid API calls.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.routes.chat import _extractor
from app.main import app
from app.schemas.chat import Constraints, ExtractedIntent
from app.services.conversation.context_manager import SessionStore, get_session_store
from app.services.llm.intent_extractor import InvalidLLMOutputError, LLMUnavailableError
from app.services.locations.importer import import_records
from tests.unit.test_context_manager import extracted

FIXTURES = [
    {
        "name": name,
        "category": "food",
        "latitude": 0.0,
        "longitude": lng,
        "attributes": {"synthetic": True, "amenity": "restaurant", "cuisine": cuisine},
        "source_name": "synthetic-test-fixture",
        "source_ref": f"test:{name}",
        "provenance": {"note": "synthetic test data"},
    }
    for name, lng, cuisine in [
        ("Synthetic Thai", 0.006, ["thai"]),  # ~667 m
        ("Synthetic Burger", 0.001, ["burger"]),  # ~111 m
        ("Synthetic Pizza", 0.003, ["pizza"]),  # ~334 m
    ]
]
HERE = {"latitude": 0.0, "longitude": 0.0}


class ScriptedExtractor:
    """Returns queued results in order and records what it was given."""

    def __init__(self) -> None:
        self.queue: list[ExtractedIntent | Exception] = []
        self.seen_previous: list[Constraints | None] = []

    def extract(self, message: str, previous: Constraints | None) -> ExtractedIntent:
        self.seen_previous.append(previous)
        item = self.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def llm(client: TestClient) -> Iterator[ScriptedExtractor]:
    fake = ScriptedExtractor()
    store = SessionStore()
    app.dependency_overrides[_extractor] = lambda: fake
    app.dependency_overrides[get_session_store] = lambda: store
    yield fake


def send(client: TestClient, message: str, session_id: str | None = "s1", **extra: Any) -> dict[str, Any]:
    response = client.post("/api/v1/chat", json={"message": message, "session_id": session_id, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_follow_ups_refine_the_search(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    import_records(db, FIXTURES)
    llm.queue = [
        extracted(budget=12),
        extracted(follow_up_action="refine", food_preference=["asian"]),
        extracted(intent="find_study_space"),  # unrelated new request
    ]

    first = send(client, "Find food under $12", location=HERE)
    assert first["intent"]["budget"] == 12
    assert [r["name"] for r in first["recommendations"]][0] == "Synthetic Burger"
    assert first["recommendation_debug"]["recommendations"] == first["recommendations"]
    assert first["recommendation_debug"]["candidates_considered"] >= len(first["recommendations"])
    assert any("Price information" in w for w in first["warnings"])

    second = send(client, "Only Asian food", location=HERE)
    assert second["intent"]["budget"] == 12 and second["intent"]["food_preference"] == ["asian"]
    assert second["recommendations"][0]["name"] == "Synthetic Thai"
    assert "preference_match" in second["recommendations"][0]["reasons"]
    assert llm.seen_previous[1] is not None and llm.seen_previous[1].budget == 12

    third = send(client, "Where can I study?", location=HERE)
    assert third["intent"]["budget"] is None and third["intent"]["intent"] == "find_study_space"


def test_sessions_are_isolated(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    llm.queue = [extracted(budget=12), extracted(follow_up_action="refine", open_now=True)]
    send(client, "food under 12", session_id="a")
    other = send(client, "open now", session_id="b")
    assert other["intent"]["budget"] is None and other["intent"]["open_now"] is True


def test_new_session_id_is_issued(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    llm.queue = [extracted()]
    body = send(client, "hungry", session_id=None)
    assert len(body["session_id"]) == 32


def test_no_location_asks_for_it_but_keeps_context(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    llm.queue = [extracted(budget=12)]
    body = send(client, "food under 12")
    assert body["recommendations"] == [] and "location" in body["message"]
    assert body["intent"]["budget"] == 12
    assert body["recommendation_debug"] is None


def test_clarification_question_is_returned(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    llm.queue = [extracted(intent="general", clarification_question="What are you looking for?")]
    body = send(client, "hmm", location=HERE)
    assert body["needs_clarification"] is True and body["message"] == "What are you looking for?"
    assert body["recommendations"] == []


def test_invalid_llm_output_asks_to_rephrase_and_keeps_context(
    client: TestClient, db: Session, llm: ScriptedExtractor
) -> None:
    llm.queue = [extracted(budget=12), InvalidLLMOutputError("bad"), extracted(follow_up_action="refine", open_now=True)]
    send(client, "food under 12")
    body = send(client, "asdfgh")
    assert body["needs_clarification"] is True and body["intent"]["budget"] == 12
    assert send(client, "open now")["intent"]["budget"] == 12


def test_llm_unavailable_is_502(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    llm.queue = [LLMUnavailableError("timeout")]
    response = client.post("/api/v1/chat", json={"message": "food"})
    assert response.status_code == 502


def test_unsupported_transport_warns(client: TestClient, db: Session, llm: ScriptedExtractor) -> None:
    llm.queue = [extracted(transportation="driving")]
    body = send(client, "drive me to food", location=HERE)
    assert any("Only walking is supported" in w for w in body["warnings"])


def test_not_configured_is_503(client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config

    monkeypatch.setattr(config.get_settings(), "llm_provider", "openai")
    monkeypatch.setattr(config.get_settings(), "llm_api_key", "")
    response = client.post("/api/v1/chat", json={"message": "food"})
    assert response.status_code == 503


@pytest.mark.parametrize(
    "payload",
    [{"message": ""}, {"message": "x" * 1001}, {"message": "hi", "session_id": "bad id!"}, {"message": "hi", "location": {"latitude": 99, "longitude": 0}}],
)
def test_invalid_requests(client: TestClient, payload: dict[str, Any]) -> None:
    assert client.post("/api/v1/chat", json=payload).status_code == 422
