from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class MessageSummaryResponse(ORMModel):
    id: str
    role: str
    content: str
    created_at: datetime


class SessionCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)


class SessionResponse(ORMModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime | None


class SessionDetailResponse(SessionResponse):
    messages: list[MessageSummaryResponse]


class SessionMessagesResponse(BaseModel):
    session_id: str
    messages: list[MessageSummaryResponse]


class SessionListResponse(ORMModel):
    sessions: list[SessionResponse]
