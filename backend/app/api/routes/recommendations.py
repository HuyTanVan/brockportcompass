"""Recommendation endpoint: structured constraints in, deterministic explainable ranking out."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.recommendation import service

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("", response_model=RecommendationResponse)
def recommend(request: RecommendationRequest, db: Annotated[Session, Depends(get_db)]) -> RecommendationResponse:
    return service.recommend(db, request)
