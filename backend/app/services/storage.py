"""Local file storage. Files are saved under server-generated names, never user input."""

import uuid
from pathlib import Path

from app.core.config import get_settings


def _root() -> Path:
    root = get_settings().storage_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_pdf(user_id: int, content: bytes) -> str:
    """Store the bytes and return the path relative to the storage root."""
    relative = Path(str(user_id)) / f"{uuid.uuid4().hex}.pdf"
    target = _root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative.as_posix()


def resolve(relative_path: str) -> Path:
    """Return the absolute path, refusing anything outside the storage root."""
    root = _root()
    target = (root / relative_path).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Ruta de almacenamiento inválida")
    return target


def delete(relative_path: str) -> None:
    resolve(relative_path).unlink(missing_ok=True)
