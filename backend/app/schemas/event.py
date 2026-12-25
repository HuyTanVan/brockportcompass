"""Response schema for campus events."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class EventOut(BaseModel):
    id: str
    name: str
    organization: str | None
    starts_at: datetime
    ends_at: datetime
    # The place exactly as the organizer wrote it.
    place: str | None
    # The matching record in our database. Null = no match, so no marker or route.
    location_id: uuid.UUID | None
    url: str
