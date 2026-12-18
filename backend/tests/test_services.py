import pytest

from app.services import storage
from app.services.documents import sanitize_filename
from app.services.pdf_extraction import PdfValidationError, clean_text, validate_pdf
from conftest import make_pdf


def test_clean_text_normalizes_whitespace_and_hyphenation():
    raw = "Cláu-\nsula   primera\t\x00\n\n\n\nSegundo   párrafo  "
    assert clean_text(raw) == "Cláusula primera\n\nSegundo párrafo"


def test_validate_pdf_counts_pages():
    assert validate_pdf(make_pdf("a", "b", "c"), max_pages=10) == 3


def test_validate_pdf_rejects_too_many_pages():
    with pytest.raises(PdfValidationError):
        validate_pdf(make_pdf("a", "b"), max_pages=1)


def test_validate_pdf_rejects_corrupt_file():
    with pytest.raises(PdfValidationError):
        validate_pdf(b"%PDF-1.7\nbasura sin estructura", max_pages=10)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("C:\\Windows\\system32\\x.pdf", "x.pdf"),
        ("normal.pdf", "normal.pdf"),
        ("", "documento.pdf"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_storage_refuses_path_traversal():
    with pytest.raises(ValueError):
        storage.resolve("../../outside.pdf")
