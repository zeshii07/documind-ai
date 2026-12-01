
import pymupdf


def extract_pdf(file_path: str) -> list[dict]:
    extracted_pages = []

    with pymupdf.open(file_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            text = page.get_text("text")

            if text.strip():
                extracted_pages.append({
                    "page_number": page_number,
                    "text": text
                })

    return extracted_pages
