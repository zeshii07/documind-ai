
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.postgres import get_db
from app.models import Conversation, Document, Message, User
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    MessageResponse,
)
from app.services.rag_service import rag_service


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/chat",
    tags=["Chat"]
)


def get_owned_conversation(
    conversation_id: int,
    user_id: int,
    db: Session
) -> Conversation:
    """Return a conversation only if it belongs to the authenticated user."""

    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id
    ).first()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return conversation


# --------------------------------------------------
# LIST CONVERSATIONS
# GET /api/chat/
# --------------------------------------------------

@router.get("/", response_model=list[ConversationSummary])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.created_at.desc(), Conversation.id.desc())
        .all()
    )

    return [
        ConversationSummary(
            id=conversation.id,
            title=conversation.title,
            created_at=conversation.created_at,
            message_count=len(conversation.messages)
        )
        for conversation in conversations
    ]


# --------------------------------------------------
# CREATE CONVERSATION
# POST /api/chat/
# --------------------------------------------------

@router.post(
    "/",
    response_model=ConversationSummary,
    status_code=status.HTTP_201_CREATED
)
def create_conversation(
    request: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    title = request.title.strip() or "New Conversation"

    conversation = Conversation(
        user_id=current_user.id,
        title=title
    )

    try:
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        return ConversationSummary(
            id=conversation.id,
            title=conversation.title,
            created_at=conversation.created_at,
            message_count=0
        )

    except Exception as error:
        db.rollback()
        logger.exception("Conversation creation failed")

        raise HTTPException(
            status_code=500,
            detail="Could not create conversation."
        ) from error


# --------------------------------------------------
# GET CONVERSATION AND MESSAGES
# GET /api/chat/{conversation_id}
# --------------------------------------------------

@router.get(
    "/{conversation_id}",
    response_model=ConversationDetail
)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    conversation = get_owned_conversation(
        conversation_id=conversation_id,
        user_id=current_user.id,
        db=db
    )

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.asc(), Message.id.asc())
        .all()
    )

    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        messages=[
            MessageResponse.model_validate(message)
            for message in messages
        ]
    )


# --------------------------------------------------
# DELETE CONVERSATION
# DELETE /api/chat/{conversation_id}
# --------------------------------------------------

@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    conversation = get_owned_conversation(
        conversation_id=conversation_id,
        user_id=current_user.id,
        db=db
    )

    try:
        db.delete(conversation)
        db.commit()

        return {
            "message": "Conversation deleted successfully.",
            "conversation_id": conversation_id,
            "status": "success"
        }

    except Exception as error:
        db.rollback()
        logger.exception("Conversation deletion failed")

        raise HTTPException(
            status_code=500,
            detail="Could not delete conversation."
        ) from error


# --------------------------------------------------
# ASK QUESTION AND SAVE MESSAGES
# POST /api/chat/ask
# --------------------------------------------------

@router.post(
    "/ask",
    response_model=ChatResponse
)
def ask_question(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    # Verify document ownership when a specific document is selected.
    document_id = None

    if request.document_id is not None:
        try:
            document_id = int(request.document_id)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        document = db.query(Document).filter(
            Document.id == document_id,
            Document.user_id == current_user.id
        ).first()

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

    # Continue an existing conversation or create a new one.
    if request.conversation_id is not None:
        conversation = get_owned_conversation(
            conversation_id=request.conversation_id,
            user_id=current_user.id,
            db=db
        )
    else:
        conversation = Conversation(
            user_id=current_user.id,
            title=question[:60] or "New Conversation"
        )

        db.add(conversation)

        try:
            db.flush()
        except Exception as error:
            db.rollback()
            logger.exception("Could not initialize conversation")

            raise HTTPException(
                status_code=500,
                detail="Could not initialize conversation."
            ) from error

    try:
        # Run the existing RAG pipeline.
        result = rag_service.ask(
            question=question,
            user_id=str(current_user.id),
            top_k=request.top_k,
            document_id=(
                str(document_id)
                if document_id is not None
                else None
            )
        )

        # Build and validate the API response.
        response = ChatResponse(
            conversation_id=conversation.id,
            **result
        )

        # Save the user's question.
        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            content=question
        )

        # Save the assistant's response and source references.
        assistant_message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=response.answer,
            sources=[
                source.model_dump()
                for source in response.sources
            ]
        )

        db.add_all([
            user_message,
            assistant_message
        ])

        # Update the title using the first question if needed.
        if conversation.title == "New Conversation":
            conversation.title = question[:60] or "New Conversation"

        db.commit()

        return response

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except RuntimeError as error:
        db.rollback()
        logger.exception("RAG generation service failed")

        raise HTTPException(
            status_code=502,
            detail="The AI service is temporarily unavailable."
        ) from error

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        logger.exception("Unexpected chat endpoint error")

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your question."
        ) from error
