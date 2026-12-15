import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_DEV_SECRET = "skillfolio-dev-secret-change-in-production"
_warned_default_secret = False


def normalize_email(email: str) -> str:
    """Normalize an email address for case-insensitive matching."""
    return email.strip().lower()


def hash_password(password: str) -> str:
    """Hash a password using stdlib scrypt with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    b64_salt = base64.b64encode(salt).decode("ascii")
    b64_digest = base64.b64encode(digest).decode("ascii")
    return f"scrypt${b64_salt}${b64_digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash."""
    try:
        parts = stored_hash.split("$")
        if len(parts) != 3 or parts[0] != "scrypt":
            return False
        salt = base64.b64decode(parts[1].encode("ascii"))
        expected = base64.b64decode(parts[2].encode("ascii"))
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def get_jwt_secret() -> str:
    """Return the JWT signing secret, warning once if falling back to dev default."""
    global _warned_default_secret
    secret = os.getenv("JWT_SECRET", "").strip()
    if secret:
        return secret
    if not _warned_default_secret:
        logger.warning("JWT_SECRET is not set; using development fallback secret.")
        _warned_default_secret = True
    return _DEFAULT_DEV_SECRET


def get_jwt_expire_hours() -> int:
    """Return JWT expiration window in hours."""
    raw = os.getenv("JWT_EXPIRE_HOURS", "24").strip()
    try:
        hours = int(raw)
        return hours if hours > 0 else 24
    except ValueError:
        return 24


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


def create_access_token(user: dict[str, Any]) -> str:
    """Create a signed HS256 JWT for an authenticated user."""
    now = int(time.time())
    expire_hours = get_jwt_expire_hours()
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "iat": now,
        "exp": now + expire_hours * 3600,
    }
    header_b64 = _b64url_encode(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}"
    signature = hmac.new(
        get_jwt_secret().encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode an HS256 JWT, raising ValueError on any failure."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Invalid token format.")
        header_b64, payload_b64, sig_b64 = parts

        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        if header.get("alg") != "HS256":
            raise ValueError("Unsupported token algorithm.")

        signing_input = f"{header_b64}.{payload_b64}"
        expected_sig = hmac.new(
            get_jwt_secret().encode("utf-8"),
            signing_input.encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(actual_sig, expected_sig):
            raise ValueError("Invalid token signature.")

        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if not payload.get("sub") or not payload.get("role"):
            raise ValueError("Missing required claims.")
        exp = int(payload.get("exp", 0))
        if exp <= int(time.time()):
            raise ValueError("Token has expired.")

        return payload
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or expired token.") from exc

