from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CitationResponse(BaseModel):
    filename: str
    chunk_id: str
    document_id: str
    page_number: int | None = None
    chunk_index: int


class SupportingChunkResponse(BaseModel):
    source_label: str
    filename: str
    chunk_id: str
    document_id: str
    page_number: int | None = None
    chunk_index: int
    score: float
    text: str


class MessageResponse(ORMModel):
    id: str
    session_id: str
    role: str
    content: str
    created_at: datetime


class ChatQueryRequest(BaseModel):
    session_id: str
    question: str = Field(min_length=1)
    document_ids: list[str] = Field(default_factory=list)
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatQueryResponse(BaseModel):
    answer: str
    citations: list[CitationResponse]
    supporting_chunks: list[SupportingChunkResponse]
    retrieved_count: int
    message: MessageResponse
