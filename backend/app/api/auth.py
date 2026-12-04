
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password
)
from app.database.postgres import get_db
from app.models import User
from app.schemas.auth import UserLogin, UserRegister, UserResponse


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


# -----------------------------------------------
# USER REGISTRATION
# -----------------------------------------------

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists."
        )

    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password)
    )

    db.add(new_user)

    try:
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists."
        )

    return new_user


# -----------------------------------------------
# USER LOGIN
# -----------------------------------------------

@router.post(
    "/login",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK
)
def login_user(
    user_data: UserLogin,
    response: Response,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if user is None or not verify_password(
        user_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password."
        )

    access_token = create_access_token(
        subject=user.id
    )

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=not settings.DEV_MODE,
        samesite="lax",
        path="/"
    )

    return user


# -----------------------------------------------
# GET CURRENT AUTHENTICATED USER
# -----------------------------------------------

@router.get(
    "/me",
    response_model=UserResponse
)
def get_me(
    current_user: User = Depends(get_current_user)
):
    return current_user


# -----------------------------------------------
# USER LOGOUT
# -----------------------------------------------

@router.post("/logout")
def logout_user(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=not settings.DEV_MODE,
        samesite="lax"
    )

    return {
        "message": "Successfully logged out."
    }
