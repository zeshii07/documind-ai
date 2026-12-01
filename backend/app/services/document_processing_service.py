
from pathlib import Path

from app.processors.pdf_processor import extract_pdf
from app.processors.docx_processor import extract_docx
from app.processors.text_processor import extract_txt
from app.processors.text_cleaner import clean_text
from app.processors.chunker import chunk_text


BASE_DIR = Path(__file__).resolve().parents[2]


def extract_document(
    file_path: str,
    file_type: str
) -> list[dict]:
    """
    Select the correct processor based on document type.
    """

    file_type = file_type.lower()

    if file_type == "pdf":
        pages = extract_pdf(file_path)

    elif file_type == "docx":
        pages = extract_docx(file_path)

    elif file_type == "txt":
        pages = extract_txt(file_path)

    else:
        raise ValueError("Unsupported document format")

    cleaned_pages = []

    for page in pages:

        cleaned = clean_text(page["text"])

        if cleaned:
            cleaned_pages.append({
                "page_number": page["page_number"],
                "text": cleaned
            })

    return cleaned_pages


def process_document_file(
    storage_path: str,
    file_type: str
) -> dict:
    """
    Extract document text and generate chunks.
    """

    file_path = (BASE_DIR / storage_path).resolve()

    # Ensure the stored path remains inside backend
    if not file_path.is_relative_to(BASE_DIR.resolve()):
        raise ValueError("Invalid document storage path")

    if not file_path.is_file():
        raise FileNotFoundError("Original document file not found")

    pages = extract_document(
        str(file_path),
        file_type
    )

    if not pages:
        raise ValueError(
            "No readable text found in document. "
            "The file may be empty or scanned."
        )

    all_chunks = []
    chunk_index = 0
    extracted_characters = 0

    for page in pages:

        text = page["text"]
        extracted_characters += len(text)

        page_chunks = chunk_text(
            text,
            chunk_size=1000,
            overlap=150
        )

        for chunk in page_chunks:

            all_chunks.append({
                "chunk_index": chunk_index,
                "page_number": page["page_number"],
                "content": chunk,
                "char_count": len(chunk)
            })

            chunk_index += 1

    return {
        "chunks": all_chunks,
        "total_chunks": len(all_chunks),
        "extracted_characters": extracted_characters
    }
