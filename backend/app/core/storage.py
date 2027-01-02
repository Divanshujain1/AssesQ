"""Safe local storage adapter with a Supabase-ready interface."""

from __future__ import annotations

import mimetypes
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.core.errors import AppError

ALLOWED_MIME_TYPES = {
    "application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain", "text/markdown", "application/json", "text/x-python", "audio/wav", "audio/webm",
}


@dataclass(frozen=True)
class StorageRef:
    bucket: str
    key: str
    size: int
    content_type: str
    backend: str = "local"

    def as_dict(self) -> dict[str, object]:
        return self.__dict__.copy()


def _safe_key(key: str) -> str:
    cleaned = key.replace("\\", "/").strip("/")
    if not cleaned or ".." in cleaned.split("/"):
        raise AppError("invalid_storage_key", "Storage key may not contain path traversal.")
    cleaned = re.sub(r"[^A-Za-z0-9._/-]", "_", cleaned)
    return cleaned


def upload_file(bucket: str, key: str, data: bytes, content_type: str | None = None) -> StorageRef:
    if not isinstance(data, (bytes, bytearray)):
        raise AppError("invalid_file", "Upload data must be bytes.")
    if len(data) > settings.max_upload_bytes:
        raise AppError("file_too_large", "Uploaded file exceeds the size limit.", 413)
    safe_bucket = _safe_key(bucket)
    safe_key = _safe_key(key)
    detected = content_type or mimetypes.guess_type(safe_key)[0] or "application/octet-stream"
    if detected not in ALLOWED_MIME_TYPES:
        raise AppError("unsupported_file_type", f"MIME type '{detected}' is not allowed.", 415)
    destination = Path(settings.storage_dir).resolve() / safe_bucket / safe_key
    root = (Path(settings.storage_dir).resolve() / safe_bucket).resolve()
    if root not in destination.parents:
        raise AppError("invalid_storage_key", "Storage key escapes its bucket.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(bytes(data))
    return StorageRef(safe_bucket, safe_key, len(data), detected)


def make_upload_key(filename: str, owner_id: str) -> str:
    name = Path(filename or "upload.bin").name
    return f"{owner_id}/{uuid.uuid4().hex}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}"
