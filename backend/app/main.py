from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.api.documents import router as documents_router
from app.database.postgres import engine

app = FastAPI(
    title="DocuMind AI",
    description="AI-powered Document Intelligence Platform",
    version="0.1.0"
)

app.include_router(documents_router)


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