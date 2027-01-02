"""Authentication profile routes."""

from fastapi import APIRouter, Depends
from app.auth.dependencies import get_current_user
from app.auth.schemas import User

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/me", response_model=User)
def me(user: User = Depends(get_current_user)) -> User:
    return user
