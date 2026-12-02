
import logging

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.rag_service import rag_service


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/chat",
    tags=["Chat"]
)


# -------------------------------
# Request schema
# -------------------------------

class ChatRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=5000
    )

    document_id: str | None = None

    top_k: int = Field(
        default=5,
        ge=1,
        le=20
    )


# -------------------------------
# Response schemas
# -------------------------------

class SourceReference(BaseModel):

    document_id: str
    page_number: int | None = None
    chunk_index: int | None = None
    similarity: float


class ChatResponse(BaseModel):

    question: str
    answer: str
    sources: list[SourceReference]
    retrieved_chunks: int
    model: str


# -------------------------------
# Ask endpoint
# -------------------------------

@router.post(
    "/ask",
    response_model=ChatResponse
)
def ask_question(
    request: ChatRequest,
    user_id: str = Query(..., min_length=1)
):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:

        result = rag_service.ask(
            question=question,
            user_id=str(user_id),
            top_k=request.top_k,
            document_id=(
                str(request.document_id)
                if request.document_id is not None
                else None
            )
        )

        return ChatResponse(**result)

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except RuntimeError as error:

        logger.exception("RAG generation service failed")

        raise HTTPException(
            status_code=502,
            detail="The AI service is temporarily unavailable."
        ) from error

    except Exception as error:

        logger.exception("Unexpected chat endpoint error")

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your question."
        ) from error
