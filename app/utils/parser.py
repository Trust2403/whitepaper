import os
import fitz  # PyMuPDF
import docx
from werkzeug.exceptions import BadRequest

def extract_text_from_file(filepath: str) -> str:
    """
    Extract plain text from a PDF or DOCX file.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    ext = os.path.splitext(filepath)[-1].lower()

    if ext == ".pdf":
        return extract_text_from_pdf(filepath)
    elif ext == ".docx":
        return extract_text_from_docx(filepath)
    else:
        raise BadRequest(f"Unsupported file type: {ext}")

def extract_text_from_pdf(filepath: str) -> str:
    """
    Extract text from PDF using PyMuPDF.
    """
    text = ""
    with fitz.open(filepath) as doc:
        for page in doc:
            text += page.get_text()
    return text

def extract_text_from_docx(filepath: str) -> str:
    """
    Extract text from DOCX using python-docx.
    """
    doc = docx.Document(filepath)
    text = "\n".join([para.text for para in doc.paragraphs])
    return text
