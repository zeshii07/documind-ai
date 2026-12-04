
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# -------------------------
# Conversation schemas
# -------------------------

class ConversationCreate(BaseModel):
    title: str = Field(
        default="New Conversation",
        min_length=1,
        max_length=255
    )


class ConversationSummary(BaseModel):
    id: int
    title: str
    created_at: datetime
    message_count: int


class ConversationDetail(BaseModel):
    id: int
    title: str
    created_at: datetime
    messages: list["MessageResponse"]


# -------------------------
# Message schemas
# -------------------------

class SourceReference(BaseModel):
    document_id: str
    page_number: int | None = None
    chunk_index: int | None = None
    similarity: float


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    sources: list[SourceReference] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# Chat request / response
# -------------------------

class ChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000
    )

    document_id: str | None = None

    conversation_id: int | None = Field(
        default=None,
        gt=0
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20
    )


class ChatResponse(BaseModel):
    conversation_id: int
    question: str
    answer: str
    sources: list[SourceReference]
    retrieved_chunks: int
    model: str
