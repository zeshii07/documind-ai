
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile
)
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.postgres import get_db
from app.models import Document, DocumentChunk, User
from app.schemas.document import DocumentResponse

from app.services.document_processing_service import (
    process_document_file
)
from app.services.vectore_store_service import (
    vector_store_service
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"]
)

BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage"

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


# --------------------------------------------------
# HELPER: GET DOCUMENT OWNED BY CURRENT USER
# --------------------------------------------------

def get_owned_document(
    document_id: int,
    current_user: User,
    db: Session
) -> Document:

    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.user_id == current_user.id
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return document


# --------------------------------------------------
# HELPER: INDEX DOCUMENT CHUNKS
# --------------------------------------------------

def index_document_chunks(
    document: Document,
    db: Session
) -> dict:

    database_chunks = (
        db.query(DocumentChunk)
        .filter(
            DocumentChunk.document_id == document.id
        )
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )

    if not database_chunks:
        raise ValueError(
            "No processed chunks found for this document."
        )

    chunks = [
        {
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
            "content": chunk.content
        }
        for chunk in database_chunks
    ]

    result = vector_store_service.index_chunks(
        chunks=chunks,
        document_id=str(document.id),
        user_id=str(document.user_id)
    )

    return result


# --------------------------------------------------
# 1. UPLOAD DOCUMENT
# --------------------------------------------------

@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=201
)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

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

    user_storage = STORAGE_DIR / str(current_user.id)
    user_storage.mkdir(parents=True, exist_ok=True)

    file_path = user_storage / unique_filename

    try:
        file_path.write_bytes(content)

        document = Document(
            user_id=current_user.id,
            filename=original_filename,
            storage_path=str(file_path.relative_to(BASE_DIR)),
            file_type=extension.lstrip("."),
            file_size=len(content),
            status="pending"
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        return document

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)

        logger.exception("Document upload failed")

        raise HTTPException(
            status_code=500,
            detail="Document upload failed."
        )

    finally:
        await file.close()


# --------------------------------------------------
# 2. GET CURRENT USER DOCUMENTS
# --------------------------------------------------

@router.get(
    "/",
    response_model=list[DocumentResponse]
)
def get_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    documents = (
        db.query(Document)
        .filter(
            Document.user_id == current_user.id
        )
        .order_by(Document.created_at.desc())
        .all()
    )

    return documents


# --------------------------------------------------
# 3. PROCESS AND AUTOMATICALLY INDEX DOCUMENT
# --------------------------------------------------

@router.post("/{document_id}/process")
def process_uploaded_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    document = get_owned_document(
        document_id=document_id,
        current_user=current_user,
        db=db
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

    except Exception as error:
        db.rollback()

        failed_document = db.get(
            Document,
            document_id
        )

        if failed_document:
            failed_document.status = "failed"
            failed_document.error_message = str(error)[:2000]
            db.commit()

        logger.exception("Document processing failed")

        raise HTTPException(
            status_code=422,
            detail=f"Document processing failed: {error}"
        ) from error

    try:
        indexing_result = index_document_chunks(
            document=document,
            db=db
        )

    except Exception as error:
        logger.exception(
            "Document was processed but vector indexing failed"
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Document processing succeeded, but vector indexing "
                "failed. You can retry using the /index endpoint. "
                f"Reason: {str(error)}"
            )
        ) from error

    return {
        "message": "Document processed and indexed successfully",
        "document_id": document.id,
        "filename": document.filename,
        "processing_status": "completed",
        "indexing_status": indexing_result["status"],
        "total_chunks": result["total_chunks"],
        "extracted_characters": result["extracted_characters"],
        "indexed_chunks": indexing_result["indexed_chunks"],
        "removed_obsolete_chunks": indexing_result[
            "removed_obsolete_chunks"
        ]
    }


# --------------------------------------------------
# 4. MANUAL INDEXING / RETRY ENDPOINT
# --------------------------------------------------

@router.post("/{document_id}/index")
def index_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    document = get_owned_document(
        document_id=document_id,
        current_user=current_user,
        db=db
    )

    if document.status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Document must be processed before indexing."
        )

    try:
        result = index_document_chunks(
            document=document,
            db=db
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

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    except Exception:
        logger.exception("Manual document indexing failed")

        raise HTTPException(
            status_code=502,
            detail="Document indexing failed. Please try again."
        )


# --------------------------------------------------
# 5. DELETE DOCUMENT
# --------------------------------------------------

@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Verify ownership before touching any resources.
    document = get_owned_document(
        document_id=document_id,
        current_user=current_user,
        db=db
    )

    # Validate the physical storage path.
    storage_root = STORAGE_DIR.resolve()
    stored_path = (
        BASE_DIR / document.storage_path
    ).resolve()

    if storage_root not in stored_path.parents:
        logger.error(
            "Invalid storage path for document %s",
            document.id
        )

        raise HTTPException(
            status_code=500,
            detail="Invalid document storage path."
        )

    document_id_value = document.id
    user_id_value = current_user.id
    chunk_count = len(document.chunks)

    # Step 1: Delete the document's vectors.
    try:
        vector_result = (
            vector_store_service.delete_document_vectors(
                document_id=str(document_id_value),
                user_id=str(user_id_value)
            )
        )

    except Exception:
        logger.exception(
            "Vector deletion failed for document %s",
            document_id_value
        )

        raise HTTPException(
            status_code=502,
            detail="Could not delete document vectors. Document was not deleted."
        )

    # Step 2: Delete the PostgreSQL record.
    # The ORM relationship cascade deletes associated chunks.
    try:
        db.delete(document)
        db.commit()

    except Exception:
        db.rollback()

        # Try to restore vectors if the database deletion failed.
        try:
            existing_document = get_owned_document(
                document_id=document_id_value,
                current_user=current_user,
                db=db
            )

            index_document_chunks(
                document=existing_document,
                db=db
            )

        except Exception:
            logger.exception(
                "Could not restore vectors after database deletion failure "
                "for document %s",
                document_id_value
            )

        logger.exception(
            "Database deletion failed for document %s",
            document_id_value
        )

        raise HTTPException(
            status_code=500,
            detail="Document deletion failed. Please try again."
        )

    # Step 3: Remove the physical file.
    file_deleted = False

    try:
        stored_path.unlink(missing_ok=True)
        file_deleted = True

    except OSError:
        logger.exception(
            "Database and vector deletion succeeded, but file cleanup failed "
            "for document %s",
            document_id_value
        )

    return {
        "message": "Document deleted successfully",
        "document_id": document_id_value,
        "deleted_vectors": vector_result["deleted_vectors"],
        "deleted_database_chunks": chunk_count,
        "file_deleted": file_deleted,
        "status": "success"
    }
