"""Owner: P3 - Supported type, magic-byte, and size checks for faculty uploads."""

from __future__ import annotations

import hashlib
import zipfile
from io import BytesIO
from pathlib import Path

from app.ingest.config import SUPPORTED_CONTENT_TYPES, SUPPORTED_EXTENSIONS, max_file_bytes
from app.ingest.errors import IngestError


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_format(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise IngestError(
            "unsupported_type",
            f"Unsupported file type {suffix or '<none>'}. AssessIQ ingest accepts PDF and DOCX.",
            details={"filename": filename, "supported": sorted(SUPPORTED_EXTENSIONS)},
        )
    if suffix == ".pdf":
        if not data.startswith(b"%PDF"):
            raise IngestError(
                "malformed_document",
                "File extension is .pdf but the content is not a PDF.",
                details={"filename": filename},
            )
        return "pdf"
    if not data.startswith(b"PK"):
        raise IngestError(
            "malformed_document",
            "File extension is .docx but the content is not a DOCX/ZIP package.",
            details={"filename": filename},
        )
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise IngestError(
            "malformed_document",
            "DOCX package is corrupt and cannot be opened.",
            details={"filename": filename},
        ) from exc
    if "word/document.xml" not in names:
        raise IngestError(
            "malformed_document",
            "DOCX package is missing word/document.xml.",
            details={"filename": filename},
        )
    return "docx"


def validate_upload(filename: str, data: bytes) -> dict[str, str | int]:
    if not filename or not str(filename).strip():
        raise IngestError("invalid_filename", "A filename is required.")
    if data is None or len(data) == 0:
        raise IngestError("empty_file", "Uploaded file is empty.", details={"filename": filename})
    limit = max_file_bytes()
    if len(data) > limit:
        raise IngestError(
            "file_too_large",
            f"File exceeds the {limit} byte ingestion limit.",
            details={"filename": filename, "size": len(data), "limit": limit},
        )
    fmt = detect_format(filename, data)
    suffix = Path(filename).suffix.lower()
    return {
        "format": fmt,
        "content_type": SUPPORTED_CONTENT_TYPES[suffix],
        "size": len(data),
        "sha256": sha256_bytes(data),
        "source": Path(filename).name,
    }
