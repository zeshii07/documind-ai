
def extract_txt(file_path: str) -> list[dict]:
    """
    Extract text from a plain text file.
    """

    with open(
        file_path,
        "r",
        encoding="utf-8-sig",
        errors="replace"
    ) as file:

        text = file.read()

    if not text.strip():
        return []

    return [{
        "page_number": None,
        "text": text
    }]
