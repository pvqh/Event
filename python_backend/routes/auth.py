from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from python_backend.database import get_db
from python_backend.models import User
from python_backend.auth_utils import hash_password, verify_password, sign_token, require_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: str
    password: str
    firstName: Optional[str] = None
    lastName: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


def _safe_user(user: User) -> dict:
    """Return a user dict safe to send to the client (no password_hash)."""
    return {
        "id": user.id,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "profileImageUrl": user.profile_image_url,
        "createdAt": user.created_at.isoformat() if user.created_at else None,
        "updatedAt": user.updated_at.isoformat() if user.updated_at else None,
    }


@router.post("/register", status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    if not data.email or "@" not in data.email:
        raise HTTPException(status_code=400, detail="Invalid email address")
    if len(data.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")

    existing = db.query(User).filter(User.email == data.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already in use")

    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        first_name=data.firstName,
        last_name=data.lastName,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {"token": sign_token(user.id), "user": _safe_user(user)}


@router.post("/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user or not user.password_hash:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {"token": sign_token(user.id), "user": _safe_user(user)}


@router.get("/user")
def get_current_user(request: Request, db: Session = Depends(get_db)):
    user_id = require_user(request)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return _safe_user(user)


@router.post("/logout")
def logout():
    # JWT is stateless — client discards the token; server just acknowledges.
    return {"message": "Logged out"}
