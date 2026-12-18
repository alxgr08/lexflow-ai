import os
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="lexflow-test-"))
os.environ.update(
    {
        "ENVIRONMENT": "test",
        # Set TEST_DATABASE_URL to run the suite against PostgreSQL instead of SQLite.
        "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}"),
        "STORAGE_DIR": str(_TMP / "storage"),
        "PROCESSING_MODE": "inline",
        "MAX_UPLOAD_MB": "1",
        "MAX_FILES_PER_UPLOAD": "3",
        "ADMIN_EMAIL": "admin@lexflow.test",
        "ADMIN_PASSWORD": "Admin12345",
    }
)

import pymupdf  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from app.core.database import Base, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Category, User  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def _migrate() -> None:
    """Build the schema with the real Alembic migrations, not create_all."""
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    with SessionLocal() as db:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name not in {Category.__tablename__, User.__tablename__}:
                db.execute(delete(table))
        db.execute(delete(User).where(User.role != "admin"))
        db.commit()


def make_pdf(*pages: str) -> bytes:
    """Build a text PDF in memory with one page per string."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_scanned_pdf() -> bytes:
    """A page containing only an image, as a scanner would produce."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), False)
    pix.set_rect(pix.irect, (230, 230, 230))
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 50, 400, 400), pixmap=pix)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def register(client: TestClient) -> Callable[..., dict]:
    def _register(email: str = "ana@example.com", name: str = "Ana Pérez") -> dict:
        res = client.post(
            "/api/auth/register", json={"name": name, "email": email, "password": "Secreta123"}
        )
        assert res.status_code == 201, res.text
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return _register


@pytest.fixture
def admin_headers(client: TestClient) -> dict:
    res = client.post("/api/auth/login", json={"email": "admin@lexflow.test", "password": "Admin12345"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def upload(client: TestClient) -> Callable[..., dict]:
    def _upload(headers: dict, content: bytes, filename: str = "contrato.pdf") -> dict:
        res = client.post(
            "/api/documents", headers=headers, files=[("files", (filename, content, "application/pdf"))]
        )
        assert res.status_code == 201, res.text
        return res.json()

    return _upload
