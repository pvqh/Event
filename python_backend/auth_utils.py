"""
JWT authentication utilities for FastAPI.

HOW IT WORKS:
  1. On login/register, sign_token() creates a JWT with the user's id in the "sub" claim.
  2. The frontend stores the token in localStorage and sends it as:
       Authorization: Bearer <token>
  3. get_optional_user() reads that header, decodes the token, and returns the user_id.
     It returns None for missing/invalid tokens (used on public routes).
  4. require_user() wraps get_optional_user() and raises 401 if no valid token.
"""

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt as _bcrypt
from jose import JWTError, jwt
from fastapi import Request, HTTPException

import secrets as _secrets

_raw_secret = os.environ.get("JWT_SECRET", "")

if not _raw_secret:
    # Generate a cryptographically random key per process.
    # This is secure (no known default value an attacker could exploit),
    # but sessions will not survive a server restart.  Set JWT_SECRET in
    # .env (or as an environment variable in production) for persistent auth.
    _raw_secret = _secrets.token_hex(32)
    print(
        "[auth] WARNING: JWT_SECRET not set — using an ephemeral random key. "
        "User sessions will NOT persist across server restarts. "
        "Set JWT_SECRET in your .env file (see .env.example)."
    )

JWT_SECRET = _raw_secret
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7


def hash_password(password: str) -> str:
    # bcrypt truncates at 72 bytes — we enforce the limit explicitly.
    encoded = password.encode("utf-8")[:72]
    return _bcrypt.hashpw(encoded, _bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    encoded = plain.encode("utf-8")[:72]
    return _bcrypt.checkpw(encoded, hashed.encode("utf-8"))


def sign_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[str]:
    """Return user_id from a valid token, or None."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None


def get_optional_user(request: Request) -> Optional[str]:
    """
    Returns the authenticated user_id if a valid Bearer token is present.
    Returns None for missing / invalid / expired tokens.
    Safe to call on public routes.
    """
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[len("Bearer "):].strip()
    return decode_token(token)


def require_user(request: Request) -> str:
    """
    Returns the authenticated user_id or raises HTTP 401.
    Use on routes that require a logged-in user.
    """
    user_id = get_optional_user(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return user_id
