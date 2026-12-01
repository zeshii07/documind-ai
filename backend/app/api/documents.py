
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile
)

from sqlalchemy.orm import Session

from app.database.postgres import get_db
from app.models import Document, DocumentChunk, User
from app.schemas.document import DocumentResponse

from app.services.document_processing_service import (
    process_document_file
)

from app.services.vectore_store_service import (
    vector_store_service
)


router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"]
)

BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage"

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


# --------------------------------------------------
# 1. UPLOAD DOCUMENT
# --------------------------------------------------

@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=201
)
async def upload_document(
    user_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    user = db.get(User, user_id)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    original_filename = Path(
        file.filename or ""
    ).name

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are supported"
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit"
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    unique_filename = f"{uuid4().hex}{extension}"

    user_storage = STORAGE_DIR / str(user_id)
    user_storage.mkdir(parents=True, exist_ok=True)

    file_path = user_storage / unique_filename

    file_path.write_bytes(content)

    document = Document(
        user_id=user_id,
        filename=original_filename,
        storage_path=str(file_path.relative_to(BASE_DIR)),
        file_type=extension.lstrip("."),
        file_size=len(content),
        status="pending"
    )

    try:
        db.add(document)
        db.commit()
        db.refresh(document)

        return document

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise

    finally:
        await file.close()


# --------------------------------------------------
# 2. GET USER DOCUMENTS
# --------------------------------------------------

@router.get(
    "/",
    response_model=list[DocumentResponse]
)
def get_documents(
    user_id: int,
    db: Session = Depends(get_db)
):

    documents = (
        db.query(Document)
        .filter(Document.user_id == user_id)
        .order_by(Document.created_at.desc())
        .all()
    )

    return documents


# --------------------------------------------------
# 3. PROCESS UPLOADED DOCUMENT
# --------------------------------------------------

@router.post("/{document_id}/process")
def process_uploaded_document(
    document_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db)
):

    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.user_id == user_id
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    document.status = "processing"
    document.error_message = None
    db.commit()

    try:

        result = process_document_file(
            document.storage_path,
            document.file_type
        )

        db.query(DocumentChunk).filter(
            DocumentChunk.document_id == document.id
        ).delete(synchronize_session=False)

        for item in result["chunks"]:

            chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=item["chunk_index"],
                page_number=item["page_number"],
                content=item["content"],
                char_count=item["char_count"]
            )

            db.add(chunk)

        document.status = "completed"
        document.error_message = None

        db.commit()

        return {
            "message": "Document processed successfully",
            "document_id": document.id,
            "status": document.status,
            "total_chunks": result["total_chunks"],
            "extracted_characters": result["extracted_characters"]
        }

    except Exception as error:

        db.rollback()

        failed_document = db.get(Document, document_id)

        if failed_document:
            failed_document.status = "failed"
            failed_document.error_message = str(error)[:2000]
            db.commit()

        raise HTTPException(
            status_code=422,
            detail=f"Document processing failed: {error}"
        ) from error


# --------------------------------------------------
# 4. INDEX DOCUMENT CHUNKS IN CHROMADB
# --------------------------------------------------

@router.post("/{document_id}/index")
def index_document(
    document_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db)
):

    # Step 1: Find document and verify ownership.

    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.user_id == user_id
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    # Step 2: Ensure document has been processed.

    if document.status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Document must be processed before indexing."
        )

    # Step 3: Retrieve actual chunks from PostgreSQL.

    database_chunks = (
        db.query(DocumentChunk)
        .filter(
            DocumentChunk.document_id == document.id
        )
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )

    if not database_chunks:
        raise HTTPException(
            status_code=409,
            detail="No processed chunks found for this document."
        )

    # Step 4: Convert SQLAlchemy objects into dictionaries.

    chunks = []

    for chunk in database_chunks:

        chunks.append({
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
            "content": chunk.content
        })

    # Step 5: Generate embeddings and save vectors.

    try:

        result = vector_store_service.index_chunks(
            chunks=chunks,
            document_id=str(document.id),
            user_id=str(document.user_id)
        )

        return {
            "message": "Document indexed successfully",
            "document_id": document.id,
            "filename": document.filename,
            "indexed_chunks": result["indexed_chunks"],
            "removed_obsolete_chunks": result[
                "removed_obsolete_chunks"
            ],
            "status": "success"
        }

    except Exception as error:

        raise HTTPException(
            status_code=502,
            detail=f"Document indexing failed: {str(error)}"
        ) from error
