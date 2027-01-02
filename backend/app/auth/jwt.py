"""JWT verification without requiring a provider SDK in offline mode."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from app.auth.schemas import User
from app.core.config import settings
from app.core.errors import AppError


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def create_dev_token(claims: dict[str, Any], expires_in: int = 3600) -> str:
    """Create a signed synthetic token for tests/local development only."""
    now = int(time.time())
    payload = {**claims, "iat": now, "exp": now + expires_in}
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    signature = _b64(hmac.new(settings.jwt_secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest())
    return f"{header}.{body}.{signature}"


def decode_token(token: str) -> User:
    try:
        header, body, signature = token.split(".")
        expected = _b64(hmac.new(settings.jwt_secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected): raise ValueError("bad signature")
        claims = json.loads(_unb64(body))
        if claims.get("exp", 0) < time.time(): raise ValueError("expired token")
        role = claims.get("role") or claims.get("user_role") or claims.get("app_metadata", {}).get("role") or claims.get("user_metadata", {}).get("role")
        institution = claims.get("institution_id") or claims.get("app_metadata", {}).get("institution_id") or claims.get("user_metadata", {}).get("institution_id")
        if not claims.get("sub") or role not in {"faculty", "student"} or not institution:
            raise ValueError("required claims missing")
        courses = claims.get("course_ids") or claims.get("course_ids", [])
        return User(id=str(claims["sub"]), role=role, institution_id=str(institution), course_ids=[str(x) for x in courses], email=claims.get("email"))
    except Exception as exc:
        raise AppError("invalid_token", "Missing, invalid, or expired authentication token.", 401) from exc


create_access_token = create_dev_token
verify_token = decode_token
