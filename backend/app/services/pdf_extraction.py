"""PDF validation and per-page text extraction with PyMuPDF."""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pymupdf

PDF_MAGIC = b"%PDF-"
# A page with fewer meaningful characters than this and at least one image
# is treated as scanned (it will need OCR to be read).
MIN_TEXT_CHARS_PER_PAGE = 25

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\ufeff]")
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_SPACES = re.compile(r"[ \t\u00a0]+")
_BLANK_LINES = re.compile(r"\n\s*\n\s*\n+")


class PdfValidationError(Exception):
    """The file is not a usable PDF (corrupt, encrypted, empty or too long)."""


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str
    needs_ocr: bool


def validate_pdf(content: bytes, max_pages: int) -> int:
    """Check that the bytes are a readable PDF and return its page count."""
    if not content.startswith(PDF_MAGIC):
        raise PdfValidationError("El archivo no es un PDF válido")
    try:
        with pymupdf.open(stream=content, filetype="pdf") as doc:
            if doc.needs_pass:
                raise PdfValidationError("El PDF está protegido con contraseña")
            pages = doc.page_count
    except PdfValidationError:
        raise
    except Exception as exc:
        raise PdfValidationError("El PDF está dañado o no se puede leer") from exc
    if pages == 0:
        raise PdfValidationError("El PDF no contiene páginas")
    if pages > max_pages:
        raise PdfValidationError(f"El PDF supera el máximo de {max_pages} páginas")
    return pages


def clean_text(raw: str) -> str:
    """Normalize unicode, drop control characters and collapse whitespace."""
    text = unicodedata.normalize("NFKC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS.sub("", text)
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = _SPACES.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = _BLANK_LINES.sub("\n\n", text)
    return text.strip()


def extract_pages(path: Path) -> list[PageText]:
    """Extract clean text page by page, flagging pages that look scanned."""
    pages: list[PageText] = []
    with pymupdf.open(path) as doc:
        for index, page in enumerate(doc, start=1):
            text = clean_text(page.get_text("text", sort=True))
            meaningful = sum(ch.isalnum() for ch in text)
            needs_ocr = meaningful < MIN_TEXT_CHARS_PER_PAGE and bool(page.get_images())
            pages.append(PageText(page_number=index, text=text, needs_ocr=needs_ocr))
    return pages


def is_scanned_document(pages: list[PageText]) -> bool:
    return bool(pages) and sum(p.needs_ocr for p in pages) * 2 >= len(pages)
