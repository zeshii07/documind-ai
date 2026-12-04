
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.chat import router as chat_router
from app.api.session import router as session_router
from app.database.postgres import engine


app = FastAPI(
    title="DocuMind AI",
    description="AI-powered Document Intelligence Platform",
    version="0.1.0"
)


# CORS configuration for the Next.js frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# Register API routers.
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(session_router)


@app.get("/")
async def root():
    return {
        "message": "Welcome to DocuMind AI",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "DocuMind AI Backend"
    }


@app.get("/health/db")
async def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "connected",
            "database": "PostgreSQL",
            "message": "Database connection successful"
        }

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        ) from error
