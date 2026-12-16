"""Chat endpoint. Thin handler; the pipeline lives in services/conversation/chat_service."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.conversation import chat_service
from app.services.conversation.context_manager import SessionStore, get_session_store
from app.services.llm.intent_extractor import (
    IntentExtractor,
    LLMNotConfiguredError,
    LLMUnavailableError,
    get_intent_extractor,
)

router = APIRouter(prefix="/chat", tags=["chat"])


def _extractor() -> IntentExtractor | None:
    # Returns None instead of raising so invalid requests still get 422 before the 503 below.
    try:
        return get_intent_extractor()
    except LLMNotConfiguredError:
        return None


@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Annotated[Session, Depends(get_db)],
    extractor: Annotated[IntentExtractor | None, Depends(_extractor)],
    store: Annotated[SessionStore, Depends(get_session_store)],
) -> ChatResponse:
    
    if extractor is None:
        raise HTTPException(
            status_code=503,
            detail="Chat is not configured: set LLM_PROVIDER and LLM_MODEL; cloud providers also need LLM_API_KEY.",
        )
    try:
        return chat_service.handle_message(db, request, extractor, store)
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=502, detail="The language model is unavailable right now. Try again.") from exc
