from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.postgres import get_db
from app.models import User


router = APIRouter(
    prefix="/api/session",
    tags=["Session"]
)


@router.get("/dev")
def get_development_session(
    db: Session = Depends(get_db)
):
    """
    Return the configured development user's ID.

    This endpoint is available only when DEV_MODE=true.
    It is not intended for production authentication.
    """

    if not settings.DEV_MODE:
        raise HTTPException(
            status_code=404,
            detail="Development session is disabled."
        )

    if settings.DEV_USER_ID is None:
        raise HTTPException(
            status_code=503,
            detail="DEV_USER_ID is not configured."
        )

    user = db.query(User).filter(
        User.id == settings.DEV_USER_ID
    ).first()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Configured development user was not found."
        )

    return {
        "user_id": user.id,
        "mode": "development"
    }