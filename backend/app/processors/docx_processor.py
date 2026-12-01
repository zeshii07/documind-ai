
from docx import Document as WordDocument


def extract_docx(file_path: str) -> list[dict]:
    """
    Extract text from DOCX paragraphs and tables.
    """

    document = WordDocument(file_path)

    extracted_text = []

    # Extract paragraphs
    for paragraph in document.paragraphs:

        text = paragraph.text.strip()

        if text:
            extracted_text.append(text)

    # Extract tables
    for table in document.tables:

        for row in table.rows:

            row_text = " | ".join(
                cell.text.strip()
                for cell in row.cells
            )

            if row_text.strip():
                extracted_text.append(row_text)

    combined_text = "\n\n".join(extracted_text)

    if not combined_text.strip():
        return []

    return [{
        "page_number": None,
        "text": combined_text
    }]
