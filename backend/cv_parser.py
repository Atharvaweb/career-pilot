import pymupdf


def extract_cv_text(file_content: bytes) -> dict:
    with pymupdf.open(
        stream=file_content,
        filetype="pdf",
    ) as document:

        if document.needs_pass:
            raise ValueError("The PDF is password protected.")

        pages = []

        for page in document:
            text = page.get_text("text", sort=True)
            pages.append(text.strip())

    full_text = "\n".join(pages).strip()

    if not full_text:
        raise ValueError("No readable text found in this PDF.")

    return {
        "total_pages": len(pages),
        "word_count": len(full_text.split()),
        "character_count": len(full_text),
        "text": full_text,
    }